"""Persist teacher simulation settings and reassessment operation identity."""

from alembic import op
import sqlalchemy as sa

revision = "0005_feedback_loop"
down_revision = "0004_investigation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sessions", sa.Column("simulation_threshold", sa.Integer(), server_default="16", nullable=False))
    op.add_column("sessions", sa.Column("simulation_show_misconception", sa.Boolean(), server_default=sa.true(), nullable=False))
    op.create_check_constraint("ck_sessions_simulation_threshold", "sessions", "simulation_threshold IN (4, 8, 16, 32)")
    op.add_column("rounds", sa.Column("operation_id", sa.Uuid(), nullable=True))


def downgrade() -> None:
    op.drop_column("rounds", "operation_id")
    op.drop_constraint("ck_sessions_simulation_threshold", "sessions", type_="check")
    op.drop_column("sessions", "simulation_show_misconception")
    op.drop_column("sessions", "simulation_threshold")
