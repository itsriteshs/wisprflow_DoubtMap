from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, Text, UniqueConstraint, false, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.foundation import Base


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        ForeignKeyConstraint(["round_id", "participant_id"],
                             ["round_members.round_id", "round_members.participant_id"], ondelete="CASCADE"),
        UniqueConstraint("round_id", "participant_id", "concept_id", name="uq_assignment_concept"),
        Index("uq_assignment_open", "round_id", "participant_id", unique=True,
              postgresql_where=text("finished_at IS NULL")),
        CheckConstraint("followup_count BETWEEN 0 AND 2", name="ck_assignment_followups"),
        CheckConstraint("status IN ('ASSIGNED','PROCESSING','FOLLOWUP','COMPLETE','SKIPPED','EXPIRED')",
                        name="ck_assignment_status"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    round_id: Mapped[UUID]
    participant_id: Mapped[UUID]
    concept_id: Mapped[str]
    question_id: Mapped[str]
    current_question_id: Mapped[str]
    current_question_text: Mapped[str] = mapped_column(Text)
    status: Mapped[str]
    followup_count: Mapped[int]
    asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    allocation_reason: Mapped[str]


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (
        Index("uq_attempt_live_turn", "assignment_id", "turn_index", unique=True,
              postgresql_where=text("state <> 'ABANDONED'")),
        CheckConstraint("turn_index BETWEEN 0 AND 2", name="ck_attempt_turn"),
        CheckConstraint("state IN ('PROCESSING','COMMITTED','RETRYABLE','ABANDONED','FAILED')", name="ck_attempt_state"),
        CheckConstraint("queue_mode IN ('LLM','RULE')", name="ck_attempt_queue_mode"),
        Index("ix_attempt_queue", "lease_expires_at", "created_at",
              postgresql_where=text("queue_mode IS NOT NULL AND state = 'PROCESSING'")),
        CheckConstraint("input_mode IN ('VOICE','TEXT') AND transcript_status IN ('CONFIRMED','EDITED')",
                        name="ck_attempt_confirmation"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    assignment_id: Mapped[UUID] = mapped_column(ForeignKey("assignments.id", ondelete="CASCADE"))
    turn_index: Mapped[int]
    question_id: Mapped[str]
    question_text: Mapped[str] = mapped_column(Text)
    transcript: Mapped[str] = mapped_column(Text)
    input_mode: Mapped[str]
    transcript_status: Mapped[str]
    state: Mapped[str]
    lease_nonce: Mapped[UUID | None]
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    response_json: Mapped[dict | None] = mapped_column(JSONB)
    analysis: Mapped[dict | None] = mapped_column(JSONB)
    gemini_allowed: Mapped[bool] = mapped_column(server_default=false())
    queue_mode: Mapped[str | None]
    error_code: Mapped[str | None]
    retry_count: Mapped[int] = mapped_column(server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Diagnosis(Base):
    __tablename__ = "diagnoses"
    __table_args__ = (
        CheckConstraint("outcome IN ('UNDERSTOOD','PARTIALLY_UNDERSTOOD','MISCONCEPTION','INSUFFICIENT')", name="ck_diagnosis_outcome"),
        CheckConstraint("(outcome = 'MISCONCEPTION') = (misconception_id IS NOT NULL)", name="ck_diagnosis_misconception"),
        CheckConstraint("method IN ('LLM','RULE','UNAVAILABLE')", name="ck_diagnosis_method"),
        CheckConstraint("strength IN ('SUPPORTED','STRONG','INSUFFICIENT')", name="ck_diagnosis_strength"),
    )
    assignment_id: Mapped[UUID] = mapped_column(ForeignKey("assignments.id", ondelete="CASCADE"), primary_key=True)
    concept_id: Mapped[str]
    outcome: Mapped[str]
    misconception_id: Mapped[str | None]
    suspected_prerequisite_ids: Mapped[list[str]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    evidence_refs: Mapped[list[dict]] = mapped_column(JSONB)
    strength: Mapped[str]
    rationale: Mapped[str] = mapped_column(Text)
    method: Mapped[str]
    rubric_version: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SchedulerEvent(Base):
    __tablename__ = "scheduler_events"
    id: Mapped[UUID] = mapped_column(primary_key=True)
    round_id: Mapped[UUID] = mapped_column(ForeignKey("rounds.id", ondelete="CASCADE"), index=True)
    assignment_id: Mapped[UUID] = mapped_column(ForeignKey("assignments.id", ondelete="CASCADE"))
    reason_code: Mapped[str]
    reason: Mapped[str]
    score_components: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Reflection(Base):
    __tablename__ = "reflections"
    __table_args__ = (
        ForeignKeyConstraint(["round_id", "participant_id"],
                             ["round_members.round_id", "round_members.participant_id"], ondelete="CASCADE"),
        Index("ix_reflection_queue", "lease_expires_at", postgresql_where=text("analysis_state = 'PROCESSING'")),
    )
    round_id: Mapped[UUID] = mapped_column(primary_key=True)
    participant_id: Mapped[UUID] = mapped_column(primary_key=True)
    submission_id: Mapped[UUID | None]
    transcript: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[list[dict]] = mapped_column(JSONB)
    analysis_state: Mapped[str] = mapped_column(server_default="READY")
    lease_nonce: Mapped[UUID | None]
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    gemini_allowed: Mapped[bool] = mapped_column(server_default=false())
    error_code: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
