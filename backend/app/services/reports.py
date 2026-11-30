from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import engine
from app.domain.errors import DomainError
from app.models.diagnostic import Assignment, Attempt, Diagnosis, Reflection
from app.models.sessions import ClassroomSession, Round, RoundMember
from app.repositories.diagnostic import finalizing
from app.schemas.dashboard import Dashboard
from app.schemas.diagnostic import RecapConcept, StudentRecap
from app.schemas.topics import TopicPack
from app.services.dashboard import dashboard_view
from app.services.evidence import SUBSTANTIVE, reconciled


def private_recaps(db, round_, pack, members):
    attempts = defaultdict(list)
    for attempt in db.scalars(select(Attempt).join(Assignment, Assignment.id == Attempt.assignment_id)
                              .where(Assignment.round_id == round_.id).order_by(Attempt.turn_index)):
        attempts[attempt.assignment_id].append(attempt)
    assignments = defaultdict(dict)
    for assignment, diagnosis in db.execute(
        select(Assignment, Diagnosis).outerjoin(Diagnosis, Diagnosis.assignment_id == Assignment.id)
        .where(Assignment.round_id == round_.id)
    ):
        assignments[assignment.participant_id][assignment.concept_id] = assignment, diagnosis
    reflections = {row.participant_id: row for row in db.scalars(select(Reflection).where(Reflection.round_id == round_.id))}
    misconceptions = {item.id: item for item in pack.misconceptions}
    interventions = {item.id: item for item in pack.interventions}
    alternates = {item.concept_id: item.text_by_language["en"] for item in pack.questions if item.kind == "REASSESS"}
    for member in members:
        concepts = []
        answered, failed = 0, 0
        person = member.participant_id
        reflection = reflections.get(person)
        reflected = {item["concept_id"]: item for item in reflection.evidence} if reflection else {}
        for concept in pack.concepts:
            if concept.id not in round_.focus_concept_ids:
                continue
            status, details = "UNTESTED", None
            explanation, example = concept.required_reasoning[0], None
            item = assignments[person].get(concept.id)
            if item:
                assignment, diagnosis = item
                turns = attempts[assignment.id]
                answered += sum(turn.state in {"COMMITTED", "FAILED"} for turn in turns)
                failed += int(any(turn.state == "FAILED" for turn in turns))
                details = reconciled(turn.analysis for turn in turns)
                if diagnosis and diagnosis.method != "UNAVAILABLE" and diagnosis.outcome in SUBSTANTIVE:
                    status = diagnosis.outcome
                    misconception = misconceptions.get(diagnosis.misconception_id)
                    if misconception:
                        intervention = interventions[misconception.intervention_id]
                        explanation = intervention.explanation
                        example = intervention.analogy or intervention.demonstration or intervention.steps[0]
                elif assignment.status in {"SKIPPED", "EXPIRED"}:
                    status = assignment.status
                    if details and any(turn.state == "COMMITTED" for turn in turns):
                        status = "INSUFFICIENT"
                elif diagnosis and diagnosis.method != "UNAVAILABLE":
                    status = "INSUFFICIENT"
                else:
                    status = "FAILED"
            if status not in SUBSTANTIVE and concept.id in reflected:
                details = reflected[concept.id]
                status = details["outcome"]
            details = details or {}
            refs = details.get("evidence", ())
            excerpt = refs[-1].get("quote") if refs else None
            example = example or next((entry.analogy or entry.demonstration for entry in pack.interventions
                                       if concept.id in entry.concept_ids and (entry.analogy or entry.demonstration)), None)
            concepts.append(RecapConcept(
                concept_id=concept.id, label=concept.label, status=status,
                explanation=explanation, example=example,
                demonstrated=details.get("demonstrated"), missing=details.get("missing"),
                excerpt=excerpt[:280] if excerpt else None, tentative=bool(details.get("tentative")),
                next_step=details.get("clarification") or alternates.get(concept.id),
            ))
        recap = StudentRecap(status="READY", concepts=concepts, answered_questions=answered,
                             reflection_answered=bool(reflection and reflection.transcript),
                             unresolved_checks=failed + int(bool(reflection and reflection.analysis_state == "FAILED")))
        member.recap_snapshot = recap.model_dump(mode="json")


def finalize_round(db, room, round_, state, provider_mode):
    if round_.report_snapshot is not None:
        report = Dashboard.model_validate(round_.report_snapshot)
        return report.model_copy(update={
            "state": report.state.model_copy(update={
                "server_now": state.server_now, "provider_mode": provider_mode,
            }),
            "synthesis_note": (round_.synthesis_snapshot or {}).get("note"),
        })
    pack = TopicPack.model_validate(room.pack_snapshot)
    report = dashboard_view(db, round_, state, pack, provider_mode)
    if round_.status == "COMPLETE" and not report.state.finalizing:
        members = list(db.scalars(select(RoundMember).where(RoundMember.round_id == round_.id)))
        private_recaps(db, round_, pack, members)
        round_.report_snapshot = report.model_dump(mode="json")
    return report


def finalize_ready(service, provider_mode):
    with Session(engine) as db:
        candidates = db.execute(
            select(ClassroomSession.code, Round.id).join(Round, Round.session_id == ClassroomSession.id)
            .where(Round.status == "COMPLETE", Round.report_snapshot.is_(None))
            .order_by(Round.completed_at).limit(12)
        ).all()
    for code, identifier in candidates:
        try:
            with service._session(code) as (db, room, now):
                round_ = db.get(Round, identifier)
                if round_ is not None and round_.session_id == room.id and round_.report_snapshot is None and not finalizing(db, identifier):
                    finalize_round(db, room, round_, service._teacher_round(db, round_, now), provider_mode)
        except DomainError as error:
            if error.status not in {404, 410}:
                raise
