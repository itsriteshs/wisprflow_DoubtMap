"""Store one private, optional reflection per round member."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008_reflections"
down_revision = "0007_generated_drafts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_sessions_assessment_mode", "sessions", type_="check")
    op.create_check_constraint("ck_sessions_assessment_mode", "sessions", "assessment_mode IN ('QUICK','BALANCED','OPEN')")
    op.add_column("sessions", sa.Column("final_reflection", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_table(
        "reflections",
        sa.Column("round_id", sa.Uuid(), primary_key=True),
        sa.Column("participant_id", sa.Uuid(), primary_key=True),
        sa.Column("submission_id", sa.Uuid(), nullable=True),
        sa.Column("transcript", sa.Text(), nullable=True),
        sa.Column("evidence", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["round_id", "participant_id"], ["round_members.round_id", "round_members.participant_id"], ondelete="CASCADE"),
    )


def downgrade() -> None:
    op.drop_table("reflections")
    op.drop_column("sessions", "final_reflection")
    op.drop_constraint("ck_sessions_assessment_mode", "sessions", type_="check")
    op.execute("UPDATE sessions SET assessment_mode = 'QUICK' WHERE assessment_mode = 'OPEN'")
    op.create_check_constraint("ck_sessions_assessment_mode", "sessions", "assessment_mode IN ('QUICK','BALANCED')")
