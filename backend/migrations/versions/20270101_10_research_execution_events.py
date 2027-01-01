"""Persist append-only research execution events."""

import sqlalchemy as sa
from alembic import op

revision = "20270101_10"
down_revision = "20270101_09"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_execution_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("message", sa.String(length=240), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["run_id"], ["research_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_research_execution_events_run_id_id",
        "research_execution_events",
        ["run_id", "id"],
    )


def downgrade() -> None:
    op.drop_index("ix_research_execution_events_run_id_id", table_name="research_execution_events")
    op.drop_table("research_execution_events")
