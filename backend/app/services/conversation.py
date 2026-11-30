import asyncio
import logging
import re
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from starlette.concurrency import run_in_threadpool

from app.domain.errors import DomainError
from app.models.diagnostic import Assignment, Attempt, Diagnosis, SchedulerEvent
from app.models.sessions import RoundMember
from app.repositories.diagnostic import abandon_pending, finish_assignment, open_assignment
from app.schemas.diagnostic import Answer, AnswerResult, AssignmentView, DiagnosticResult, NextAssignment
from app.schemas.topics import TopicPack
from app.services.allocation import REASONS, allocate, allocate_reassessment
from app.services.investigation import read_investigation
from app.services.diagnostic_reasoning import (
    PROMPT, DiagnosticContext, Turn, needs_initial_probe, question_text, result, rule_diagnosis,
    unresolved, validate_diagnosis,
)


logger = logging.getLogger(__name__)


MIN_ASSIGNMENT_SECONDS = 15
MIN_FOLLOWUP_SECONDS = 12
COMPLETE_MESSAGE = "Thank you for participating in the classroom understanding check."
PERSONAL_TEXT = re.compile(r"https?://\S+|\b[^\s@]+@[^\s@]+\.[^\s@]+|(?<!\w)\+?\d[\d ()-]{8,}\d(?!\w)", re.I)


@dataclass(frozen=True)
class Reservation:
    nonce: UUID
    context: DiagnosticContext


def active(round_, now):
    if round_.deadline_at is not None and round_.deadline_at <= now:
        raise DomainError(410, "ROUND_EXPIRED", "The assessment has ended.")
    if round_.status != "ACTIVE":
        raise DomainError(409, "ROUND_NOT_ACTIVE", "Wait for your teacher to start the assessment.")


def owned(db, round_id, participant_id, assignment_id):
    assignment = db.get(Assignment, assignment_id)
    if assignment is None or assignment.round_id != round_id or assignment.participant_id != participant_id:
        raise DomainError(404, "ASSIGNMENT_NOT_FOUND", "This question is unavailable in your assessment.")
    return assignment


def view(assignment, round_, participant, now, translations):
    return AssignmentView(
        assignment_id=assignment.id, concept_id=assignment.concept_id,
        question_id=assignment.current_question_id, question_text=assignment.current_question_text,
        status=assignment.status, followup_count=assignment.followup_count, turn_index=assignment.followup_count,
        deadline_at=round_.deadline_at, server_now=now, language=participant.language,
        question_language=participant.language if participant.language in translations else "en",
    )


def pending_attempt(db, assignment):
    return db.scalar(select(Attempt).where(
        Attempt.assignment_id == assignment.id, Attempt.turn_index == assignment.followup_count,
        Attempt.state.in_(("PROCESSING", "RETRYABLE")),
    ))


def restore_question(assignment):
    assignment.status = "FOLLOWUP" if assignment.followup_count else "ASSIGNED"


class Conversation:
    def __init__(self, sessions):
        self.sessions = sessions

    def next(self, code, round_id, token):
        with self.sessions.student_round_scope(code, round_id, token, opt_in=True) as (db, room, round_, participant, now):
            if round_.status == "COMPLETE":
                return NextAssignment(assignment=None, state="COMPLETE", reason="DEADLINE")
            if round_.kind == "REASSESS" and round_.status == "LOBBY":
                return NextAssignment(assignment=None, state="LOBBY")
            active(round_, now)
            assignment = open_assignment(db, round_id, participant.id)
            if assignment is not None:
                if assignment.status == "PROCESSING":
                    attempt = pending_attempt(db, assignment)
                    if attempt is None or attempt.lease_expires_at <= now:
                        restore_question(assignment)
                translations = next(q["text_by_language"] for q in room.pack_snapshot["questions"]
                                    if q["id"] == assignment.current_question_id)
                return NextAssignment(assignment=view(assignment, round_, participant, now, translations),
                                      state=assignment.status)
            member = db.get(RoundMember, (round_id, participant.id))
            if member.completed_at is not None:
                return NextAssignment(assignment=None, state="COMPLETE", reason="NO_QUESTIONS")
            pack = TopicPack.model_validate(room.pack_snapshot)
            data = read_investigation(db, round_, pack, participant.id)
            if (round_.deadline_at - now).total_seconds() < MIN_ASSIGNMENT_SECONDS:
                if data.seen:
                    member.completed_at = now
                return NextAssignment(assignment=None, state="COMPLETE", reason="TIME")
            if round_.kind == "REASSESS":
                prior = dict(db.execute(select(Assignment.concept_id, Assignment.question_id).where(
                    Assignment.round_id == round_.parent_round_id, Assignment.participant_id == participant.id,
                )).all())
                matched = set(db.scalars(select(Assignment.concept_id)
                    .join(Diagnosis, Diagnosis.assignment_id == Assignment.id)
                    .where(Assignment.round_id == round_.parent_round_id, Assignment.participant_id == participant.id,
                           Diagnosis.outcome.in_(("UNDERSTOOD", "MISCONCEPTION")))))
                decision = allocate_reassessment(data, pack.questions, prior, matched)
            else:
                decision = allocate(data, pack.questions, room.objective_ids)
            if decision is None:
                if data.seen:
                    member.completed_at = now
                return NextAssignment(assignment=None, state="COMPLETE", reason="NO_QUESTIONS")
            question = decision.question
            assignment = Assignment(id=uuid4(), round_id=round_id, participant_id=participant.id,
                                    concept_id=question.concept_id, question_id=decision.initial.id,
                                    current_question_id=question.id, current_question_text=question_text(question, participant.language),
                                    status="ASSIGNED", followup_count=0, asked_at=now, allocation_reason=decision.reason)
            db.add(assignment)
            db.flush()
            db.add(SchedulerEvent(id=uuid4(), round_id=round_id, assignment_id=assignment.id,
                                 reason_code=decision.reason, reason=REASONS[decision.reason],
                                 score_components=decision.event(), created_at=now))
            return NextAssignment(assignment=view(assignment, round_, participant, now, question.text_by_language), state="ASSIGNED")

    def reserve(self, code, round_id, assignment_id, token, body, lease_seconds):
        with self.sessions.student_round_scope(code, round_id, token) as (db, room, round_, participant, now):
            assignment = owned(db, round_id, participant.id, assignment_id)
            existing = db.get(Attempt, body.attempt_id)
            transcript = PERSONAL_TEXT.sub("[redacted]", body.transcript)
            if existing is not None:
                if (existing.assignment_id != assignment_id or existing.turn_index != body.turn_index
                        or existing.state == "ABANDONED"
                        or (existing.transcript, existing.input_mode, existing.transcript_status)
                        != (transcript, body.input_mode, body.transcript_status)):
                    raise DomainError(409, "ATTEMPT_CONFLICT", "This response identifier is already in use.")
                if existing.state == "COMMITTED":
                    return AnswerResult.model_validate(existing.response_json)
            active(round_, now)
            if assignment.finished_at is not None or body.turn_index != assignment.followup_count:
                raise DomainError(409, "TURN_CLOSED", "This question or turn is already closed.")
            previous = pending_attempt(db, assignment)
            if previous and previous.state == "PROCESSING" and previous.lease_expires_at > now:
                return AnswerResult(state="PROCESSING", message="Your response is being checked.")
            nonce = uuid4()
            expires = min(now + timedelta(seconds=lease_seconds), round_.deadline_at)
            if existing is None:
                if previous is not None:
                    abandon_pending(db, assignment_id)
                stmt = insert(Attempt).values(
                    id=body.attempt_id, assignment_id=assignment_id, turn_index=body.turn_index,
                    question_id=assignment.current_question_id, question_text=assignment.current_question_text,
                    transcript=transcript, input_mode=body.input_mode, transcript_status=body.transcript_status,
                    state="PROCESSING", lease_nonce=nonce, lease_expires_at=expires, created_at=now,
                ).on_conflict_do_nothing(index_elements=["id"]).returning(Attempt)
                existing = db.scalar(stmt)
                if existing is None:
                    raise DomainError(409, "ATTEMPT_CONFLICT", "This response identifier is already in use.")
            else:
                existing.state = "PROCESSING"
                existing.lease_nonce = nonce
                existing.lease_expires_at = expires
            assignment.status = "PROCESSING"

            pack = TopicPack.model_validate(room.pack_snapshot)
            turns = list(db.scalars(select(Attempt).where(
                Attempt.assignment_id == assignment_id,
                (Attempt.state == "COMMITTED") | (Attempt.id == existing.id),
            ).order_by(Attempt.turn_index)))
            initial = next(q for q in pack.questions if q.id == assignment.question_id)
            current = next(q for q in pack.questions if q.id == assignment.current_question_id)
            remaining = (round_.deadline_at - now).total_seconds()
            used = {turn.question_id for turn in turns}
            followup_ids = initial.followup_ids
            if initial.kind == "REASSESS" and not followup_ids:
                followup_ids = next(q.followup_ids for q in pack.questions
                                    if q.kind == "INITIAL" and q.concept_id == initial.concept_id)
            followups = {q.id: q for q in pack.questions if q.id in followup_ids and q.id not in used}
            context = DiagnosticContext(
                concept=next(c for c in pack.concepts if c.id == assignment.concept_id),
                current_question=current,
                misconceptions=[m for m in pack.misconceptions if m.id in initial.misconception_ids],
                followups=[followups[key] for key in followup_ids if key in followups] if assignment.followup_count < 2 and remaining >= MIN_FOLLOWUP_SECONDS else [],
                turns=[Turn(str(turn.id), turn.turn_index, turn.question_text, turn.transcript) for turn in turns],
                language=participant.language, remaining_seconds=int(remaining),
            )
            return Reservation(nonce, context)

    def settle(self, code, round_id, assignment_id, token, attempt_id, reservation, output, method):
        with self.sessions.student_round_scope(code, round_id, token) as (db, room, round_, participant, now):
            assignment = owned(db, round_id, participant.id, assignment_id)
            attempt = db.get(Attempt, attempt_id)
            if round_.status != "ACTIVE" or assignment.finished_at is not None:
                return None
            if (attempt is None or attempt.lease_nonce != reservation.nonce or attempt.state != "PROCESSING"
                    or attempt.lease_expires_at <= now):
                return AnswerResult(state="PROCESSING", message="Your response is being checked.")
            attempt.lease_nonce = None
            attempt.lease_expires_at = None
            if output is None:
                attempt.state = "RETRYABLE"
                restore_question(assignment)
                return None
            attempt.state = "COMMITTED"
            time_left = (round_.deadline_at - now).total_seconds()
            if output.decision == "FOLLOWUP" and time_left >= MIN_FOLLOWUP_SECONDS:
                followup = next(q for q in reservation.context.followups if q.id == output.followup_question_id)
                assignment.followup_count += 1
                assignment.current_question_id = followup.id
                assignment.current_question_text = question_text(followup, participant.language)
                assignment.asked_at = now
                assignment.status = "FOLLOWUP"
                answer = AnswerResult(state="FOLLOWUP", assignment=view(assignment, round_, participant, now, followup.text_by_language),
                                      message="Here is a follow-up question.")
            else:
                turns = {turn.index: turn for turn in reservation.context.turns}
                outcome = "INSUFFICIENT" if output.decision == "FOLLOWUP" else output.decision
                evidence = []
                if outcome != "INSUFFICIENT":
                    for span in output.evidence:
                        turn = turns[span.turn_index]
                        start = turn.transcript.index(span.quote)
                        evidence.append({"attempt_id": turn.id, "turn_index": turn.index,
                                         "start": start, "end": start + len(span.quote), "quote": span.quote})
                finish_assignment(db, assignment, now, "COMPLETE", outcome=outcome,
                                  misconception=output.misconception_id, evidence=evidence,
                                  prerequisite_hints=output.suspected_prerequisite_ids if outcome == "MISCONCEPTION" else [],
                                  rationale=PERSONAL_TEXT.sub("[redacted]", output.rationale),
                                  method=method, version=room.pack_snapshot["version"])
                answer = AnswerResult(state="COMPLETE", message=COMPLETE_MESSAGE)
            attempt.response_json = answer.model_dump(mode="json")
            return answer

    def skip(self, code, round_id, assignment_id, token):
        with self.sessions.student_round_scope(code, round_id, token) as (db, room, round_, participant, now):
            assignment = owned(db, round_id, participant.id, assignment_id)
            active(round_, now)
            if assignment.finished_at is None:
                abandon_pending(db, assignment.id)
                finish_assignment(db, assignment, now, "SKIPPED", version=room.pack_snapshot["version"])
            return AnswerResult(state="COMPLETE", message=COMPLETE_MESSAGE)

    async def answer(self, code, round_id, assignment_id, token, body, reasoner, voice):
        timeout = voice.timeout(None)
        args = (code, round_id, assignment_id, token)
        reservation = await run_in_threadpool(self.reserve, *args, body, timeout + 5)
        if isinstance(reservation, AnswerResult):
            return reservation
        context = reservation.context
        method = "LLM" if reasoner else "RULE"
        try:
            if reasoner is None:
                output = rule_diagnosis(context)
                validate_diagnosis(output, context)
            else:
                output, method = await self.evaluate(reasoner, voice, context, timeout)
        except (DomainError, ValueError) as error:
            await run_in_threadpool(self.settle, *args, body.attempt_id, reservation, None, method)
            if isinstance(error, DomainError):
                raise
            raise DomainError(503, "DIAGNOSIS_INVALID", "Could not validate the response. Retry or use basic checking.") from error
        answer = await run_in_threadpool(self.settle, *args, body.attempt_id, reservation, output, method)
        if answer is None:
            raise DomainError(410, "TURN_CLOSED", "This question has closed.")
        return answer

    @staticmethod
    async def evaluate(reasoner, voice, context, timeout):
        try:
            async with asyncio.timeout(min(timeout, max(0.1, context.remaining_seconds))):
                with voice.budget.slot():
                    for retry in range(2):
                        voice.budget.reserve()
                        try:
                            output = await reasoner.extract(DiagnosticResult, PROMPT, context.prompt_data(), concise=True)
                            validate_diagnosis(output, context)
                            if needs_initial_probe(context) and output.decision != "FOLLOWUP":
                                return unresolved(context), "RULE"
                            curated = rule_diagnosis(context)
                            if output.decision == "FOLLOWUP" and curated.decision == "MISCONCEPTION":
                                return curated, "RULE"
                            if output.decision == "MISCONCEPTION" and output.misconception_id == curated.misconception_id:
                                hints = sorted(set(output.suspected_prerequisite_ids) | set(curated.suspected_prerequisite_ids))
                                output = output.model_copy(update={"suspected_prerequisite_ids": hints})
                            return output, "LLM"
                        except (ValueError, DomainError) as error:
                            if isinstance(error, DomainError) and error.code not in {
                                "PROVIDER_RESPONSE_INVALID", "PROVIDER_RESPONSE_TRUNCATED", "REASONING_RESPONSE_REJECTED",
                            }:
                                voice.budget.apply_provider_backoff(error)
                                raise
                            logger.info("Diagnostic response rejected: %s",
                                        error.code if isinstance(error, DomainError) else str(error))
                            if needs_initial_probe(context):
                                return unresolved(context), "RULE"
                            if retry or context.remaining_seconds < MIN_FOLLOWUP_SECONDS:
                                return result(
                                    "INSUFFICIENT", "No valid provider classification was available."
                                ), "UNAVAILABLE"
        except TimeoutError as error:
            raise DomainError(504, "DIAGNOSIS_TIMEOUT", "Checking took too long. Retry or use basic checking.") from error
