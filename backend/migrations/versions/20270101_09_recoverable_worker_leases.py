"""Add recoverable execution leases and outbox dispatch generations."""

from alembic import op
import sqlalchemy as sa

revision = "20270101_09"
down_revision = "20270101_08"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "research_runs",
        sa.Column("execution_lease_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "research_job_outbox",
        sa.Column(
            "dispatch_generation",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    # Give already-running jobs a full bounded execution window before recovery.
    op.execute(
        "UPDATE research_runs "
        "SET execution_lease_expires_at = now() + interval '16 minutes' "
        "WHERE status = 'running'"
    )
    op.create_index(
        "ix_research_runs_execution_lease",
        "research_runs",
        ["status", "execution_lease_expires_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_research_runs_execution_lease", table_name="research_runs")
    op.drop_column("research_job_outbox", "dispatch_generation")
    op.drop_column("research_runs", "execution_lease_expires_at")
