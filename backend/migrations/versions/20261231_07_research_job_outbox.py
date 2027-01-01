"""Add transactional outbox for durable research job dispatch."""

import sqlalchemy as sa
from alembic import op

revision = "20261231_07"
down_revision = "20261217_06"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_job_outbox",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(36),
            sa.ForeignKey("research_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("dispatch_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_dispatch_error", sa.String(240)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("dispatched_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("run_id", name="uq_research_job_outbox_run_id"),
        sa.CheckConstraint("dispatch_attempts >= 0", name="ck_research_job_dispatch_attempts"),
    )
    op.create_index(
        "ix_research_job_outbox_pending",
        "research_job_outbox",
        ["dispatched_at", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_research_job_outbox_pending", table_name="research_job_outbox")
    op.drop_table("research_job_outbox")
