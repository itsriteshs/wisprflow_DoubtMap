from datetime import datetime

from sqlalchemy import delete, exists, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.sessions import ClassroomSession, Participant, RetiredSessionCode, Round, RoundMember


def session_by_code(db: Session, code: str) -> ClassroomSession | None:
    return db.scalar(select(ClassroomSession).where(ClassroomSession.code == code).with_for_update())


def session_by_teacher(db: Session, token_hash: str) -> ClassroomSession | None:
    query = select(ClassroomSession).where(ClassroomSession.teacher_token_hash == token_hash)
    return db.scalar(query.with_for_update())


def insert_session(db: Session, values: dict) -> ClassroomSession | None:
    return db.scalar(insert(ClassroomSession).values(**values).on_conflict_do_nothing().returning(ClassroomSession))


def participant_by_token(db: Session, token_hash: str) -> Participant | None:
    return db.scalar(select(Participant).where(Participant.token_hash == token_hash))


def insert_participant(db: Session, values: dict) -> Participant | None:
    statement = insert(Participant).values(**values).on_conflict_do_nothing(index_elements=["token_hash"])
    return db.scalar(statement.returning(Participant))


def joined_count(db: Session, round_id) -> int:
    return db.execute(select(func.count()).select_from(RoundMember).where(RoundMember.round_id == round_id)).scalar_one()


def due_sessions(db: Session, now: datetime, limit: int) -> list[ClassroomSession]:
    due_round = exists().where(
        Round.id == ClassroomSession.current_round_id, Round.status == "ACTIVE", Round.deadline_at <= now,
    )
    query = (
        select(ClassroomSession).where(or_(ClassroomSession.expires_at <= now, due_round))
        .order_by(ClassroomSession.expires_at, ClassroomSession.id)
        .limit(limit).with_for_update(skip_locked=True)
    )
    return list(db.scalars(query))


def discard_old_codes(db: Session, now: datetime) -> None:
    db.execute(delete(RetiredSessionCode).where(RetiredSessionCode.expires_at <= now))
