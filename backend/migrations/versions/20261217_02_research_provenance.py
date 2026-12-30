"""Store run-specific source observations and evidence query provenance."""

import sqlalchemy as sa
from alembic import op

revision = "20261217_02"
down_revision = "20261217_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("research_run_sources", sa.Column("url", sa.Text(), nullable=True))
    op.add_column("research_run_sources", sa.Column("title", sa.Text(), nullable=True))
    op.add_column("research_run_sources", sa.Column("snippet", sa.Text(), nullable=True))
    op.add_column("research_run_sources", sa.Column("published_at", sa.String(100), nullable=True))
    op.add_column("research_run_sources", sa.Column("provider", sa.String(50), nullable=True))
    op.add_column(
        "research_run_sources",
        sa.Column(
            "retrieved_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.add_column(
        "research_run_sources",
        sa.Column("relevance_score", sa.Float(), server_default="0", nullable=False),
    )
    op.add_column("evidence_records", sa.Column("query", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("evidence_records", "query")
    op.drop_column("research_run_sources", "relevance_score")
    op.drop_column("research_run_sources", "retrieved_at")
    op.drop_column("research_run_sources", "provider")
    op.drop_column("research_run_sources", "published_at")
    op.drop_column("research_run_sources", "snippet")
    op.drop_column("research_run_sources", "title")
    op.drop_column("research_run_sources", "url")
