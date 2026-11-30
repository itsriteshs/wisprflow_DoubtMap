from datetime import timedelta

from sqlalchemy import exists, func, select, update

from app.models.diagnostic import Assignment, Attempt, Diagnosis, Reflection
from app.models.sessions import RoundMember
from app.services.evidence import SUBSTANTIVE, reconciled


FINALIZATION_GRACE = timedelta(seconds=45)


def open_assignment(db, round_id, participant_id):
    return db.scalar(select(Assignment).where(
        Assignment.round_id == round_id, Assignment.participant_id == participant_id,
        Assignment.finished_at.is_(None),
    ))


def finish_assignment(db, assignment, now, status, *, outcome="INSUFFICIENT", misconception=None,
                      evidence=None, prerequisite_hints=None, rationale="No classification was recorded.",
                      method="UNAVAILABLE", version=1, diagnose=True):
    assignment.status = status
    assignment.finished_at = now
    if not diagnose:
        return
    db.add(Diagnosis(assignment_id=assignment.id, concept_id=assignment.concept_id,
                     outcome=outcome, misconception_id=misconception, evidence_refs=evidence or [],
                     strength="INSUFFICIENT" if outcome == "INSUFFICIENT" else "SUPPORTED",
                     rationale=rationale, method=method, rubric_version=version, created_at=now,
                     suspected_prerequisite_ids=prerequisite_hints or []))


def abandon_pending(db, assignment_id):
    db.execute(update(Attempt).where(
        Attempt.assignment_id == assignment_id, Attempt.state.in_(("PROCESSING", "RETRYABLE")),
    ).values(state="ABANDONED", lease_nonce=None, lease_expires_at=None, transcript=""))


def latest_analysis(db, assignment_id):
    return reconciled(db.scalars(select(Attempt.analysis).where(
        Attempt.assignment_id == assignment_id, Attempt.analysis.is_not(None),
    ).order_by(Attempt.turn_index)))


def finish_with_evidence(db, assignment, now, status, version, *, failed=False):
    db.flush()
    evidence = latest_analysis(db, assignment.id)
    if evidence is None or (failed and evidence["outcome"] not in SUBSTANTIVE):
        finish_assignment(db, assignment, now, status, version=version, diagnose=not failed)
        return
    outcome = evidence["outcome"]
    finish_assignment(db, assignment, now, status,
                      outcome=outcome if outcome in SUBSTANTIVE else "INSUFFICIENT",
                      misconception=evidence["misconception_id"], evidence=evidence["evidence"],
                      prerequisite_hints=evidence["prerequisite_ids"], rationale=evidence["rationale"],
                      method="RULE" if evidence["provider"] == "RULE" else "LLM", version=version)


def expire_assignments(db, round_id, now, version):
    for assignment in db.scalars(select(Assignment).where(
        Assignment.round_id == round_id, Assignment.finished_at.is_(None),
        ~exists().where(Attempt.assignment_id == Assignment.id, Attempt.queue_mode.is_not(None),
                        Attempt.state == "PROCESSING"),
    )):
        abandon_pending(db, assignment.id)
        finish_with_evidence(db, assignment, now, "EXPIRED", version)


def completed_count(db, round_id):
    return db.scalar(select(func.count()).select_from(RoundMember).where(
        RoundMember.round_id == round_id, RoundMember.completed_at.is_not(None),
    ))


def finalizing(db, round_id):
    return db.scalar(select(exists().where(
        Assignment.round_id == round_id, Assignment.status == "PROCESSING",
        Attempt.assignment_id == Assignment.id, Attempt.queue_mode.is_not(None), Attempt.state == "PROCESSING",
    ) | exists().where(Reflection.round_id == round_id, Reflection.analysis_state == "PROCESSING")))
