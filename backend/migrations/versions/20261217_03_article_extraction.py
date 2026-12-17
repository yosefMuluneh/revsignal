"""Persist run-specific article extraction results."""

import sqlalchemy as sa
from alembic import op

revision = "20261217_03"
down_revision = "20261217_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("research_run_sources", sa.Column("article_text", sa.Text(), nullable=True))
    op.add_column(
        "research_run_sources",
        sa.Column("extraction_status", sa.String(40), nullable=True),
    )
    op.add_column(
        "research_run_sources",
        sa.Column("extraction_method", sa.String(40), nullable=True),
    )
    op.add_column(
        "research_run_sources",
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("research_run_sources", "fetched_at")
    op.drop_column("research_run_sources", "extraction_method")
    op.drop_column("research_run_sources", "extraction_status")
    op.drop_column("research_run_sources", "article_text")
