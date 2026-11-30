"""Persist validated prerequisite hints and round completion receipts."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_investigation"
down_revision = "0003_diagnostic"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("diagnoses", sa.Column("suspected_prerequisite_ids", postgresql.JSONB(),
                                        server_default=sa.text("'[]'::jsonb"), nullable=False))
    op.add_column("round_members", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("round_members", "completed_at")
    op.drop_column("diagnoses", "suspected_prerequisite_ids")
