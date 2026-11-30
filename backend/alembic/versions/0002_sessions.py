"""Create classroom sessions and membership."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "0002_sessions"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code", sa.String(8), unique=True, nullable=False),
        sa.Column("teacher_token_hash", sa.String(64), unique=True, nullable=False),
        sa.Column("pack_snapshot", JSONB(), nullable=False),
        sa.Column("objective_ids", JSONB(), nullable=False),
        sa.Column("current_round_id", sa.Uuid()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("code ~ '^[A-Z0-9]{8}$'", name="ck_sessions_code"),
    )
    op.create_index("ix_sessions_expires_at", "sessions", ["expires_at"])
    op.create_table(
        "rounds",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("parent_round_id", sa.Uuid()),
        sa.Column("focus_concept_ids", JSONB(), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column("expected_size", sa.Integer()),
        sa.Column("status", sa.String(8), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("deadline_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.UniqueConstraint("id", "session_id", name="uq_rounds_id_session"),
        sa.UniqueConstraint("session_id", "number", name="uq_rounds_session_number"),
        sa.ForeignKeyConstraint(
            ["parent_round_id", "session_id"], ["rounds.id", "rounds.session_id"],
            name="fk_rounds_parent", deferrable=True, initially="DEFERRED",
        ),
        sa.CheckConstraint("number >= 1 AND version >= 1", name="ck_rounds_counters"),
        sa.CheckConstraint("kind IN ('INITIAL', 'REASSESS')", name="ck_rounds_kind"),
        sa.CheckConstraint("duration_seconds BETWEEN 30 AND 300", name="ck_rounds_duration"),
        sa.CheckConstraint("expected_size BETWEEN 1 AND 1000", name="ck_rounds_expected_size"),
        sa.CheckConstraint(
            "(status = 'LOBBY' AND started_at IS NULL AND deadline_at IS NULL AND completed_at IS NULL)"
            " OR (status = 'ACTIVE' AND started_at IS NOT NULL AND deadline_at IS NOT NULL AND deadline_at > started_at AND completed_at IS NULL)"
            " OR (status = 'COMPLETE' AND started_at IS NOT NULL AND deadline_at IS NOT NULL AND deadline_at >= started_at AND completed_at IS NOT NULL AND completed_at = deadline_at)",
            name="ck_rounds_state",
        ),
    )
    op.create_index(
        "uq_rounds_open", "rounds", ["session_id"], unique=True,
        postgresql_where=sa.text("status <> 'COMPLETE'"),
    )
    op.create_index(
        "ix_rounds_active_deadline", "rounds", ["deadline_at"],
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )
    op.create_foreign_key(
        "fk_sessions_current_round", "sessions", "rounds", ["current_round_id", "id"],
        ["id", "session_id"], deferrable=True, initially="DEFERRED",
    )
    op.create_table(
        "participants",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), unique=True, nullable=False),
        sa.Column("language", sa.String(8), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("id", "session_id", name="uq_participants_id_session"),
        sa.CheckConstraint("language IN ('en', 'hi', 'ta', 'hinglish', 'tanglish')", name="ck_participants_language"),
    )
    op.create_index("ix_participants_session_id", "participants", ["session_id"])
    op.create_table(
        "round_members",
        sa.Column("round_id", sa.Uuid(), primary_key=True),
        sa.Column("participant_id", sa.Uuid(), primary_key=True),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["round_id", "session_id"], ["rounds.id", "rounds.session_id"],
            name="fk_round_members_round", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["participant_id", "session_id"], ["participants.id", "participants.session_id"],
            name="fk_round_members_participant", ondelete="CASCADE",
        ),
    )
    op.create_index("ix_round_members_participant_id", "round_members", ["participant_id"])
    op.create_table(
        "retired_session_codes",
        sa.Column("code", sa.String(8), primary_key=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_retired_session_codes_expires_at", "retired_session_codes", ["expires_at"])


def downgrade() -> None:
    op.drop_table("retired_session_codes")
    op.drop_table("round_members")
    op.drop_table("participants")
    op.drop_constraint("fk_sessions_current_round", "sessions", type_="foreignkey")
    op.drop_table("rounds")
    op.drop_table("sessions")
