import asyncio
import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from random import uniform
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.domain.errors import DomainError
from app.core.database import engine
from app.models.diagnostic import Assignment, Attempt, Diagnosis, Reflection, SchedulerEvent
from app.models.sessions import ClassroomSession, Round, RoundMember
from app.repositories.diagnostic import FINALIZATION_GRACE, abandon_pending, finalizing, finish_assignment, open_assignment
from app.schemas.diagnostic import (
    AnswerResult, AssignmentView, DiagnosticResult, NextAssignment, RecapConcept, ReflectionReceipt, StudentRecap,
)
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
MIN_REFLECTION_SECONDS = 10
RESERVED_REFLECTION_SECONDS = 25
ROOM_QUEUE_LIMIT = 128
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
            if round_.kind == "REASSESS" and round_.status == "LOBBY":
                return NextAssignment(assignment=None, state="LOBBY")
            assignment = open_assignment(db, round_id, participant.id)
            if round_.status == "COMPLETE" and (assignment is None or assignment.status != "PROCESSING"):
                return NextAssignment(assignment=None, state="COMPLETE", reason="DEADLINE")
            if round_.status != "COMPLETE":
                active(round_, now)
            if assignment is not None:
                if assignment.status == "PROCESSING":
                    attempt = pending_attempt(db, assignment)
                    if attempt is None or (attempt.queue_mode is None and attempt.lease_expires_at <= now):
                        restore_question(assignment)
                translations = next(q["text_by_language"] for q in room.pack_snapshot["questions"]
                                    if q["id"] == assignment.current_question_id)
                return NextAssignment(assignment=view(assignment, round_, participant, now, translations),
                                      state=assignment.status)
            member = db.get(RoundMember, (round_id, participant.id))
            if member.completed_at is not None:
                return NextAssignment(assignment=None, state="COMPLETE", reason="NO_QUESTIONS")
            decision, reason = self.choose(db, room, round_, participant.id, now)
            if decision is None:
                if self.can_reflect(room, round_, now):
                    return NextAssignment(assignment=None, state="REFLECTION")
                member.completed_at = now
                return NextAssignment(assignment=None, state="COMPLETE", reason=reason)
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

    def choose(self, db, room, round_, participant_id, now):
        if round_.status != "ACTIVE" or (round_.deadline_at - now).total_seconds() < MIN_ASSIGNMENT_SECONDS:
            return None, "TIME"
        pack = TopicPack.model_validate(room.pack_snapshot)
        data = read_investigation(db, round_, pack, participant_id)
        if round_.kind == "INITIAL":
            if room.assessment_mode == "OPEN" or (room.final_reflection and data.seen
                and round_.deadline_at - now < timedelta(seconds=MIN_ASSIGNMENT_SECONDS + RESERVED_REFLECTION_SECONDS)):
                return None, "REFLECTION"
            limit = max(2, min(4, round_.duration_seconds // 50)) if room.assessment_mode == "BALANCED" else 2
            return allocate(data, pack.questions, room.objective_ids, max_concepts=limit), "NO_QUESTIONS"
        prior = dict(db.execute(select(Assignment.concept_id, Assignment.question_id).where(
            Assignment.round_id == round_.parent_round_id, Assignment.participant_id == participant_id,
        )).all())
        matched = set(db.scalars(select(Assignment.concept_id)
            .join(Diagnosis, Diagnosis.assignment_id == Assignment.id)
            .where(Assignment.round_id == round_.parent_round_id, Assignment.participant_id == participant_id,
                   Diagnosis.outcome.in_(("UNDERSTOOD", "MISCONCEPTION")))))
        return allocate_reassessment(data, pack.questions, prior, matched), "NO_QUESTIONS"

    def finish_receipt(self, db, room, round_, participant, now, state="COMPLETE"):
        db.flush()
        decision, _ = self.choose(db, room, round_, participant.id, now)
        complete = decision is None and not self.can_reflect(room, round_, now)
        if complete:
            member = db.get(RoundMember, (round_.id, participant.id))
            if member.completed_at is None:
                member.completed_at = now
        if state == "FAILED":
            message = "Your response was saved, but checking failed. It did not count as a diagnosis."
        else:
            message = COMPLETE_MESSAGE if complete else "This question is complete."
        return AnswerResult(state=state, message=message, participant_complete=complete)

    @staticmethod
    def can_reflect(room, round_, now, minimum_seconds=MIN_REFLECTION_SECONDS):
        return (round_.kind == "INITIAL" and round_.status == "ACTIVE"
                and (room.final_reflection or room.assessment_mode == "OPEN")
                and round_.deadline_at - now >= timedelta(seconds=minimum_seconds))

    def reflect(self, code, round_id, token, body=None):
        with self.sessions.student_round_scope(code, round_id, token) as (db, room, round_, participant, now):
            transcript = PERSONAL_TEXT.sub("[redacted]", body.transcript) if body else None
            submission_id = body.submission_id if body else None
            prior = db.get(Reflection, (round_id, participant.id))
            if prior:
                if (prior.submission_id, prior.transcript) != (submission_id, transcript):
                    raise DomainError(409, "REFLECTION_FINISHED", "This reflection is already complete.")
                return ReflectionReceipt(saved=prior.transcript is not None)
            active(round_, now)
            member = db.get(RoundMember, (round_id, participant.id))
            decision, _ = self.choose(db, room, round_, participant.id, now)
            if (member.completed_at or not self.can_reflect(room, round_, now, 0) or decision
                    or open_assignment(db, round_id, participant.id)):
                raise DomainError(409, "REFLECTION_UNAVAILABLE", "A reflection is unavailable at this stage.")
            pack = TopicPack.model_validate(room.pack_snapshot)
            evidence = []
            if transcript:
                for concept in pack.concepts:
                    if concept.id not in round_.focus_concept_ids:
                        continue
                    question = next(q for q in pack.questions if q.concept_id == concept.id and q.kind == "INITIAL")
                    context = DiagnosticContext(concept, question, [m for m in pack.misconceptions if m.concept_id == concept.id],
                                                [], [Turn(str(submission_id), 0, "", transcript)], participant.language, 0)
                    result = rule_diagnosis(context)
                    if result.evidence:
                        quote = result.evidence[0].quote
                        start = transcript.index(quote)
                        evidence.append({"concept_id": concept.id, "outcome": result.decision, "start": start,
                                         "end": start + len(quote), "misconception_id": result.misconception_id})
            db.add(Reflection(round_id=round_id, participant_id=participant.id, submission_id=submission_id,
                              transcript=transcript, evidence=evidence, created_at=now))
            member.completed_at = now
            return ReflectionReceipt(saved=transcript is not None)

    def reserve(self, code, round_id, assignment_id, token, body, lease_seconds, queue_mode=None):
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
                if existing.state in {"COMMITTED", "FAILED"}:
                    return AnswerResult.model_validate(existing.response_json)
                if existing.queue_mode is not None:
                    return AnswerResult(state="PROCESSING", message="Your response was received and is waiting to be checked.")
            active(round_, now)
            if assignment.finished_at is not None or body.turn_index != assignment.followup_count:
                raise DomainError(409, "TURN_CLOSED", "This question or turn is already closed.")
            previous = pending_attempt(db, assignment)
            if previous and previous.queue_mode is not None:
                raise DomainError(409, "TURN_SUBMITTED", "This question already has a confirmed response.")
            if previous and previous.state == "PROCESSING" and previous.lease_expires_at > now:
                if queue_mode is not None:
                    raise DomainError(409, "TURN_SUBMITTED", "This question already has a confirmed response.")
                return AnswerResult(state="PROCESSING", message="Your response is being checked.")
            if queue_mode is not None:
                queued = db.scalar(select(func.count()).select_from(Attempt)
                                   .join(Assignment, Assignment.id == Attempt.assignment_id)
                                   .where(Assignment.round_id == round_id, Attempt.queue_mode.is_not(None),
                                          Attempt.state == "PROCESSING"))
                if queued >= ROOM_QUEUE_LIMIT:
                    raise DomainError(429, "RESPONSE_QUEUE_FULL", "Checking is busy. Keep your response and retry shortly.",
                                      {"Retry-After": "2"})
            nonce = uuid4()
            expires = min(now + timedelta(seconds=lease_seconds), round_.deadline_at)
            if existing is None:
                if previous is not None:
                    abandon_pending(db, assignment_id)
                stmt = insert(Attempt).values(
                    id=body.attempt_id, assignment_id=assignment_id, turn_index=body.turn_index,
                    question_id=assignment.current_question_id, question_text=assignment.current_question_text,
                    transcript=transcript, input_mode=body.input_mode, transcript_status=body.transcript_status,
                    state="PROCESSING", lease_nonce=nonce if queue_mode is None else None,
                    lease_expires_at=expires if queue_mode is None else now, created_at=now, queue_mode=queue_mode,
                ).on_conflict_do_nothing(index_elements=["id"]).returning(Attempt)
                existing = db.scalar(stmt)
                if existing is None:
                    raise DomainError(409, "ATTEMPT_CONFLICT", "This response identifier is already in use.")
            else:
                existing.state = "PROCESSING"
                existing.lease_nonce = nonce
                existing.lease_expires_at = expires
            assignment.status = "PROCESSING"
            if queue_mode is not None:
                return AnswerResult(state="PROCESSING", message="Your response was received and is waiting to be checked.")
            return self.context(db, room, round_, participant, assignment, existing, nonce, now)

    @staticmethod
    def context(db, room, round_, participant, assignment, existing, nonce, now):
        pack = TopicPack.model_validate(room.pack_snapshot)
        turns = list(db.scalars(select(Attempt).where(
            Attempt.assignment_id == assignment.id,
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
            return self.settle_attempt(db, room, round_, participant, assignment, attempt, reservation, output, method, now)

    def settle_attempt(self, db, room, round_, participant, assignment, attempt, reservation, output, method, now, failure=None):
        if attempt is None or assignment.finished_at is not None or (
            attempt.queue_mode is None and round_.status != "ACTIVE"
        ):
            return None
        if (attempt is None or attempt.lease_nonce != reservation.nonce or attempt.state != "PROCESSING"
                or attempt.lease_expires_at <= now):
            return AnswerResult(state="PROCESSING", message="Your response is being checked.")
        attempt.lease_nonce = None
        attempt.lease_expires_at = None
        if output is None:
            if attempt.queue_mode is not None:
                attempt.state = "FAILED"
                attempt.error_code = failure
                finish_assignment(db, assignment, now, "COMPLETE", diagnose=False)
                answer = self.finish_receipt(db, room, round_, participant, now, "FAILED")
                attempt.response_json = answer.model_dump(mode="json")
                return answer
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
            answer = self.finish_receipt(db, room, round_, participant, now)
        attempt.response_json = answer.model_dump(mode="json")
        return answer

    def skip(self, code, round_id, assignment_id, token):
        with self.sessions.student_round_scope(code, round_id, token) as (db, room, round_, participant, now):
            assignment = owned(db, round_id, participant.id, assignment_id)
            active(round_, now)
            if assignment.finished_at is None:
                previous = pending_attempt(db, assignment)
                if previous and previous.queue_mode is not None:
                    raise DomainError(409, "TURN_SUBMITTED", "Your submitted response is already being checked.")
                abandon_pending(db, assignment.id)
                finish_assignment(db, assignment, now, "SKIPPED", version=room.pack_snapshot["version"])
            return self.finish_receipt(db, room, round_, participant, now)

    def receipt(self, code, round_id, assignment_id, attempt_id, token):
        with self.sessions.student_round_scope(code, round_id, token, historical=True) as (db, _, _, participant, _):
            assignment = owned(db, round_id, participant.id, assignment_id)
            attempt = db.get(Attempt, attempt_id)
            if attempt is None or attempt.assignment_id != assignment.id:
                raise DomainError(404, "ATTEMPT_NOT_FOUND", "This response was not found.")
            if attempt.response_json is not None:
                return AnswerResult.model_validate(attempt.response_json)
            if attempt.state in {"RETRYABLE", "ABANDONED"}:
                return AnswerResult(state="FAILED", message="This response could not be checked.")
            return AnswerResult(state="PROCESSING", message="Your response is being checked.")

    def recap(self, code, round_id, token):
        with self.sessions.student_round_scope(code, round_id, token, historical=True) as (db, room, round_, participant, _):
            if round_.status != "COMPLETE":
                return StudentRecap(status="WAITING")
            if finalizing(db, round_id):
                return StudentRecap(status="FINALIZING")
            pack = TopicPack.model_validate(room.pack_snapshot)
            rows = db.execute(select(Assignment, Diagnosis).outerjoin(Diagnosis, Diagnosis.assignment_id == Assignment.id)
                              .where(Assignment.round_id == round_id, Assignment.participant_id == participant.id))
            assigned = {assignment.concept_id: (assignment, diagnosis) for assignment, diagnosis in rows}
            items = []
            for concept in pack.concepts:
                if concept.id not in round_.focus_concept_ids:
                    continue
                item = assigned.get(concept.id)
                status, explanation, example = "UNTESTED", None, None
                if item and item[0].status == "COMPLETE":
                    diagnosis = item[1]
                    if diagnosis is None or diagnosis.method == "UNAVAILABLE":
                        status = "FAILED"
                    elif diagnosis.outcome == "MISCONCEPTION":
                        status = "MISCONCEPTION"
                        misconception = next(m for m in pack.misconceptions if m.id == diagnosis.misconception_id)
                        intervention = next(i for i in pack.interventions if i.id == misconception.intervention_id)
                        explanation = intervention.explanation
                        example = intervention.analogy or intervention.demonstration
                    elif diagnosis.outcome == "UNDERSTOOD":
                        status, explanation = "UNDERSTOOD", concept.required_reasoning[0]
                    else:
                        status = "INSUFFICIENT"
                items.append(RecapConcept(concept_id=concept.id, label=concept.label, status=status,
                                          explanation=explanation, example=example))
            return StudentRecap(status="READY", concepts=items)

    def due_job(self):
        with Session(engine) as db:
            return db.execute(select(
                ClassroomSession.code, Round.id, Assignment.participant_id, Assignment.id, Attempt.id,
            ).select_from(Attempt)
              .join(Assignment, Attempt.assignment_id == Assignment.id)
              .join(Round, Round.id == Assignment.round_id)
              .join(ClassroomSession, ClassroomSession.id == Round.session_id)
              .where(Attempt.queue_mode.is_not(None), Attempt.state == "PROCESSING",
                     Attempt.lease_expires_at <= self.sessions.clock())
              .order_by(Attempt.created_at, Attempt.id).limit(1)).first()

    def claim(self, job, timeout):
        code, round_id, participant_id, assignment_id, attempt_id = job
        with self.sessions.response_job_scope(code, round_id, participant_id) as (db, room, round_, participant, now):
            attempt = db.get(Attempt, attempt_id)
            if attempt is None or attempt.state != "PROCESSING" or attempt.lease_expires_at > now:
                return None
            assignment = owned(db, round_id, participant.id, assignment_id)
            cutoff = round_.deadline_at + FINALIZATION_GRACE
            if now >= cutoff or attempt.retry_count >= 5:
                self.fail_job(db, room, round_, participant, assignment, attempt, now,
                              attempt.error_code or "FINALIZATION_LIMIT")
                return None
            attempt.lease_nonce = uuid4()
            attempt.lease_expires_at = min(now + timedelta(seconds=timeout + 5), cutoff)
            attempt.retry_count += 1
            reservation = self.context(db, room, round_, participant, assignment, attempt, attempt.lease_nonce, now)
            return reservation, attempt.queue_mode, min(timeout, (cutoff - now).total_seconds())

    def fail_job(self, db, room, round_, participant, assignment, attempt, now, code):
        attempt.state = "FAILED"
        attempt.error_code = code
        attempt.lease_nonce = None
        attempt.lease_expires_at = None
        finish_assignment(db, assignment, now, "COMPLETE", diagnose=False)
        answer = self.finish_receipt(db, room, round_, participant, now, "FAILED")
        attempt.response_json = answer.model_dump(mode="json")
        logger.info("Response analysis failed: %s", code)

    def finish_job(self, job, reservation, output, method, error):
        code, round_id, participant_id, assignment_id, attempt_id = job
        with self.sessions.response_job_scope(code, round_id, participant_id) as (db, room, round_, participant, now):
            attempt = db.get(Attempt, attempt_id)
            if attempt is None or attempt.state != "PROCESSING" or attempt.lease_nonce != reservation.nonce:
                return
            assignment = owned(db, round_id, participant.id, assignment_id)
            cutoff = round_.deadline_at + FINALIZATION_GRACE
            if now >= cutoff:
                self.fail_job(db, room, round_, participant, assignment, attempt, now, "FINALIZATION_LIMIT")
            elif error is None:
                self.settle_attempt(db, room, round_, participant, assignment, attempt, reservation, output, method, now)
            else:
                delay = max(2 ** attempt.retry_count, int((error.headers or {}).get("Retry-After", "0"))) + uniform(0, 0.5)
                retry_at = now + timedelta(seconds=delay)
                retryable = error.status in {429, 502, 503, 504} and error.code not in {"PROVIDER_AUTH", "PROVIDER_MODEL"}
                if retryable and attempt.retry_count < 5 and retry_at < cutoff:
                    attempt.error_code = error.code
                    attempt.lease_nonce = None
                    attempt.lease_expires_at = retry_at
                else:
                    self.fail_job(db, room, round_, participant, assignment, attempt, now, error.code)

    async def process_one(self, reasoner, voice):
        job = await run_in_threadpool(self.due_job)
        if job is None:
            return False
        try:
            claimed = await run_in_threadpool(self.claim, job, voice.timeout(None))
            if claimed is None:
                return True
            reservation, method, timeout = claimed
            output = None
            error = None
            try:
                if method == "RULE":
                    output = rule_diagnosis(reservation.context)
                    validate_diagnosis(output, reservation.context)
                elif reasoner is None:
                    raise DomainError(503, "REASONING_UNAVAILABLE", "Response checking is unavailable.")
                else:
                    output, method = await self.evaluate(reasoner, voice, reservation.context, timeout, durable=True)
            except DomainError as failure:
                error = failure
            except ValueError:
                error = DomainError(422, "DIAGNOSIS_INVALID", "The analysis could not be validated.")
            await run_in_threadpool(self.finish_job, job, reservation, output, method, error)
        except DomainError as failure:
            if failure.status not in {404, 410}:
                raise
        return True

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
    async def evaluate(reasoner, voice, context, timeout, *, durable=False):
        try:
            async with asyncio.timeout(timeout if durable else min(timeout, max(0.1, context.remaining_seconds))):
                with voice.budget.slot():
                    for retry in range(2):
                        voice.budget.reserve()
                        try:
                            output = await reasoner.extract(DiagnosticResult, PROMPT, context.prompt_data(), concise=True)
                            validate_diagnosis(output, context)
                            voice.reasoning_last_success_at = datetime.now(UTC)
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
                                        error.code if isinstance(error, DomainError) else type(error).__name__)
                            if needs_initial_probe(context) and (not durable or context.followups):
                                return unresolved(context), "RULE"
                            if retry or (not durable and context.remaining_seconds < MIN_FOLLOWUP_SECONDS):
                                if durable:
                                    raise DomainError(422, "DIAGNOSIS_INVALID", "The analysis could not be validated.") from error
                                return result(
                                    "INSUFFICIENT", "No valid provider classification was available."
                                ), "UNAVAILABLE"
        except TimeoutError as error:
            raise DomainError(504, "DIAGNOSIS_TIMEOUT", "Checking took too long. Retry or use basic checking.") from error
