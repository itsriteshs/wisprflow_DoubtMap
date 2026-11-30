from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, String, UniqueConstraint, false, text, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.foundation import Base


class ClassroomSession(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["current_round_id", "id"], ["rounds.id", "rounds.session_id"],
            name="fk_sessions_current_round", use_alter=True, deferrable=True, initially="DEFERRED",
        ),
        CheckConstraint("simulation_threshold IN (4, 8, 16, 32)", name="ck_sessions_simulation_threshold"),
        CheckConstraint("code ~ '^[A-Z0-9]{8}$'", name="ck_sessions_code"),
        CheckConstraint("assessment_mode IN ('QUICK','BALANCED','OPEN')", name="ck_sessions_assessment_mode"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(8), unique=True)
    teacher_token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    pack_snapshot: Mapped[dict] = mapped_column(JSONB)
    objective_ids: Mapped[list[str]] = mapped_column(JSONB)
    draft_revision: Mapped[str | None]
    assessment_mode: Mapped[str] = mapped_column(server_default="QUICK")
    final_reflection: Mapped[bool] = mapped_column(server_default=false())
    current_round_id: Mapped[UUID | None]
    simulation_threshold: Mapped[int] = mapped_column(server_default="16")
    simulation_show_misconception: Mapped[bool] = mapped_column(server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class Round(Base):
    __tablename__ = "rounds"
    __table_args__ = (
        UniqueConstraint("id", "session_id", name="uq_rounds_id_session"),
        UniqueConstraint("session_id", "number", name="uq_rounds_session_number"),
        ForeignKeyConstraint(
            ["parent_round_id", "session_id"], ["rounds.id", "rounds.session_id"],
            name="fk_rounds_parent", deferrable=True, initially="DEFERRED",
        ),
        CheckConstraint("number >= 1 AND version >= 1", name="ck_rounds_counters"),
        CheckConstraint("kind IN ('INITIAL', 'REASSESS')", name="ck_rounds_kind"),
        CheckConstraint("duration_seconds BETWEEN 30 AND 300", name="ck_rounds_duration"),
        CheckConstraint("expected_size BETWEEN 1 AND 1000", name="ck_rounds_expected_size"),
        CheckConstraint(
            "(status = 'LOBBY' AND started_at IS NULL AND deadline_at IS NULL AND completed_at IS NULL)"
            " OR (status = 'ACTIVE' AND started_at IS NOT NULL AND deadline_at IS NOT NULL AND deadline_at > started_at AND completed_at IS NULL)"
            " OR (status = 'COMPLETE' AND started_at IS NOT NULL AND deadline_at IS NOT NULL AND deadline_at >= started_at AND completed_at IS NOT NULL AND completed_at = deadline_at)",
            name="ck_rounds_state",
        ),
        Index("uq_rounds_open", "session_id", unique=True, postgresql_where=text("status <> 'COMPLETE'")),
        Index("ix_rounds_active_deadline", "deadline_at", postgresql_where=text("status = 'ACTIVE'")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    session_id: Mapped[UUID] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"))
    number: Mapped[int]
    kind: Mapped[str] = mapped_column(String(12))
    parent_round_id: Mapped[UUID | None]
    operation_id: Mapped[UUID | None]
    report_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    synthesis_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    focus_concept_ids: Mapped[list[str]] = mapped_column(JSONB)
    duration_seconds: Mapped[int]
    expected_size: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(8))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int]


class Participant(Base):
    __tablename__ = "participants"
    __table_args__ = (
        UniqueConstraint("id", "session_id", name="uq_participants_id_session"),
        CheckConstraint("language IN ('en', 'hi', 'ta', 'hinglish', 'tanglish')", name="ck_participants_language"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    session_id: Mapped[UUID] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    language: Mapped[str] = mapped_column(String(8))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RoundMember(Base):
    __tablename__ = "round_members"
    __table_args__ = (
        ForeignKeyConstraint(
            ["round_id", "session_id"], ["rounds.id", "rounds.session_id"],
            name="fk_round_members_round", ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["participant_id", "session_id"], ["participants.id", "participants.session_id"],
            name="fk_round_members_participant", ondelete="CASCADE",
        ),
    )

    round_id: Mapped[UUID] = mapped_column(primary_key=True)
    participant_id: Mapped[UUID] = mapped_column(primary_key=True, index=True)
    session_id: Mapped[UUID]
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recap_snapshot: Mapped[dict | None] = mapped_column(JSONB)


class RetiredSessionCode(Base):
    __tablename__ = "retired_session_codes"

    code: Mapped[str] = mapped_column(String(8), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
