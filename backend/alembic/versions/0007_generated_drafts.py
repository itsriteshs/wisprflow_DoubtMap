"""Store private teacher-approved topic proposals."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007_generated_drafts"
down_revision = "0006_response_queue"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sessions", sa.Column("draft_revision", sa.String(), nullable=True))
    op.add_column("sessions", sa.Column("assessment_mode", sa.String(), server_default="QUICK", nullable=False))
    op.create_check_constraint("ck_sessions_assessment_mode", "sessions", "assessment_mode IN ('QUICK','BALANCED')")
    op.create_table(
        "generated_drafts",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("owner_hash", sa.String(), nullable=False),
        sa.Column("revision", sa.String(), nullable=False),
        sa.Column("content", JSONB(), nullable=False),
        sa.Column("provider", sa.String(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_generated_drafts_owner_hash", "generated_drafts", ["owner_hash"])
    op.create_index("ix_generated_drafts_expires_at", "generated_drafts", ["expires_at"])


def downgrade() -> None:
    op.drop_table("generated_drafts")
    op.drop_constraint("ck_sessions_assessment_mode", "sessions", type_="check")
    op.drop_column("sessions", "assessment_mode")
    op.drop_column("sessions", "draft_revision")
