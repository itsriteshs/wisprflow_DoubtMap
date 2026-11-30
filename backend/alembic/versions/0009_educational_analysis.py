"""Preserve per-answer evidence, reflection jobs and final report snapshots."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0009_educational_analysis"
down_revision = "0008_reflections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("attempts", sa.Column("analysis", JSONB()))
    op.add_column("attempts", sa.Column("gemini_allowed", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.drop_constraint("ck_diagnosis_outcome", "diagnoses", type_="check")
    op.create_check_constraint("ck_diagnosis_outcome", "diagnoses",
                               "outcome IN ('UNDERSTOOD','PARTIALLY_UNDERSTOOD','MISCONCEPTION','INSUFFICIENT')")
    op.add_column("rounds", sa.Column("report_snapshot", JSONB()))
    op.add_column("rounds", sa.Column("synthesis_snapshot", JSONB()))
    op.add_column("round_members", sa.Column("recap_snapshot", JSONB()))
    op.add_column("reflections", sa.Column("analysis_state", sa.String(), server_default="READY", nullable=False))
    op.add_column("reflections", sa.Column("lease_nonce", sa.Uuid()))
    op.add_column("reflections", sa.Column("lease_expires_at", sa.DateTime(timezone=True)))
    op.add_column("reflections", sa.Column("gemini_allowed", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("reflections", sa.Column("error_code", sa.String()))
    op.create_index("ix_reflection_queue", "reflections", ["lease_expires_at"],
                    postgresql_where=sa.text("analysis_state = 'PROCESSING'"))


def downgrade() -> None:
    op.drop_index("ix_reflection_queue", table_name="reflections")
    for column in ("error_code", "gemini_allowed", "lease_expires_at", "lease_nonce", "analysis_state"):
        op.drop_column("reflections", column)
    op.drop_column("round_members", "recap_snapshot")
    op.drop_column("rounds", "report_snapshot")
    op.drop_column("rounds", "synthesis_snapshot")
    op.drop_constraint("ck_diagnosis_outcome", "diagnoses", type_="check")
    op.execute("UPDATE diagnoses SET outcome = 'INSUFFICIENT' WHERE outcome = 'PARTIALLY_UNDERSTOOD'")
    op.create_check_constraint("ck_diagnosis_outcome", "diagnoses",
                               "outcome IN ('UNDERSTOOD','MISCONCEPTION','INSUFFICIENT')")
    op.drop_column("attempts", "gemini_allowed")
    op.drop_column("attempts", "analysis")
