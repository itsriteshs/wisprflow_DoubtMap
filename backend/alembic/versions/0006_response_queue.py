"""Add durable response work and technical failure receipts."""

from alembic import op
import sqlalchemy as sa

revision = "0006_response_queue"
down_revision = "0005_feedback_loop"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("attempts", sa.Column("queue_mode", sa.String(), nullable=True))
    op.add_column("attempts", sa.Column("error_code", sa.String(), nullable=True))
    op.add_column("attempts", sa.Column("retry_count", sa.Integer(), server_default="0", nullable=False))
    op.drop_constraint("ck_attempt_state", "attempts", type_="check")
    op.create_check_constraint("ck_attempt_state", "attempts",
                               "state IN ('PROCESSING','COMMITTED','RETRYABLE','ABANDONED','FAILED')")
    op.create_check_constraint("ck_attempt_queue_mode", "attempts", "queue_mode IN ('LLM','RULE')")
    op.create_index("ix_attempt_queue", "attempts", ["lease_expires_at", "created_at"],
                    postgresql_where=sa.text("queue_mode IS NOT NULL AND state = 'PROCESSING'"))


def downgrade() -> None:
    op.execute("UPDATE attempts SET state = 'ABANDONED' WHERE state = 'FAILED'")
    op.drop_index("ix_attempt_queue", table_name="attempts")
    op.drop_constraint("ck_attempt_queue_mode", "attempts", type_="check")
    op.drop_constraint("ck_attempt_state", "attempts", type_="check")
    op.create_check_constraint("ck_attempt_state", "attempts",
                               "state IN ('PROCESSING','COMMITTED','RETRYABLE','ABANDONED')")
    op.drop_column("attempts", "retry_count")
    op.drop_column("attempts", "error_code")
    op.drop_column("attempts", "queue_mode")
