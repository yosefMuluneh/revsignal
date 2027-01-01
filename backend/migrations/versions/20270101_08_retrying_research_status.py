"""Add a non-terminal status for research attempts scheduled for retry."""

from alembic import op

revision = "20270101_08"
down_revision = "20261231_07"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_research_runs_status", "research_runs", type_="check")
    op.create_check_constraint(
        "ck_research_runs_status",
        "research_runs",
        "status IN ('pending', 'running', 'retrying', 'completed', 'partial', 'no_results', 'failed')",
    )


def downgrade() -> None:
    op.execute(
        "UPDATE research_runs SET status = 'failed' WHERE status = 'retrying'"
    )
    op.drop_constraint("ck_research_runs_status", "research_runs", type_="check")
    op.create_check_constraint(
        "ck_research_runs_status",
        "research_runs",
        "status IN ('pending', 'running', 'completed', 'partial', 'no_results', 'failed')",
    )
