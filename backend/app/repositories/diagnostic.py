from datetime import timedelta

from sqlalchemy import exists, func, select, update

from app.models.diagnostic import Assignment, Attempt, Diagnosis
from app.models.sessions import RoundMember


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


def expire_assignments(db, round_id, now, version):
    for assignment in db.scalars(select(Assignment).where(
        Assignment.round_id == round_id, Assignment.finished_at.is_(None),
        ~exists().where(Attempt.assignment_id == Assignment.id, Attempt.queue_mode.is_not(None),
                        Attempt.state == "PROCESSING"),
    )):
        abandon_pending(db, assignment.id)
        finish_assignment(db, assignment, now, "EXPIRED", version=version)


def completed_count(db, round_id):
    return db.scalar(select(func.count()).select_from(RoundMember).where(
        RoundMember.round_id == round_id, RoundMember.completed_at.is_not(None),
    ))


def finalizing(db, round_id):
    return db.scalar(select(exists().where(
        Assignment.round_id == round_id, Assignment.status == "PROCESSING",
        Attempt.assignment_id == Assignment.id, Attempt.queue_mode.is_not(None), Attempt.state == "PROCESSING",
    )))
