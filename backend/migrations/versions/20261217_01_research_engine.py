"""Add research runs, sources, run-source links, and evidence records."""

import sqlalchemy as sa
from alembic import op

revision = "20261217_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "research_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("company_name", sa.String(200), nullable=False),
        sa.Column("domain", sa.String(253)),
        sa.Column("objective", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("error_message", sa.Text()),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "sources",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("canonical_url", sa.Text(), nullable=False, unique=True),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("title", sa.Text()),
        sa.Column("snippet", sa.Text()),
        sa.Column("domain", sa.String(253)),
        sa.Column("published_at", sa.String(100)),
        sa.Column(
            "retrieved_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("provider_metadata", sa.JSON(), nullable=False),
    )
    op.create_table(
        "research_run_sources",
        sa.Column(
            "run_id",
            sa.String(36),
            sa.ForeignKey("research_runs.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "source_id",
            sa.String(36),
            sa.ForeignKey("sources.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("position", sa.Integer()),
        sa.UniqueConstraint("run_id", "source_id", name="uq_run_source"),
    )
    op.create_table(
        "evidence_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "run_id",
            sa.String(36),
            sa.ForeignKey("research_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_id",
            sa.String(36),
            sa.ForeignKey("sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("evidence_text", sa.Text(), nullable=False),
        sa.Column("evidence_type", sa.String(40), nullable=False),
        sa.Column("extraction_method", sa.String(40), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_evidence_records_run_id", "evidence_records", ["run_id"])
    op.create_index("ix_evidence_records_source_id", "evidence_records", ["source_id"])


def downgrade() -> None:
    op.drop_index("ix_evidence_records_source_id", table_name="evidence_records")
    op.drop_index("ix_evidence_records_run_id", table_name="evidence_records")
    op.drop_table("evidence_records")
    op.drop_table("research_run_sources")
    op.drop_table("sources")
    op.drop_table("research_runs")
