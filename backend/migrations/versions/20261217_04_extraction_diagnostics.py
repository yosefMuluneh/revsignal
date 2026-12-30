"""Persist structured article extraction failure diagnostics."""

import sqlalchemy as sa
from alembic import op

revision = "20261217_04"
down_revision = "20261217_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "research_run_sources",
        sa.Column("extraction_error_code", sa.String(80), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("research_run_sources", "extraction_error_code")
