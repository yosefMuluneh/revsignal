"""Persist classified claims extracted from research evidence."""

import sqlalchemy as sa
from alembic import op

revision = "20261217_05"
down_revision = "20261217_04"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "signal_records",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("source_id", sa.String(length=36), nullable=False),
        sa.Column("evidence_id", sa.String(length=36), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("polarity", sa.String(length=20), nullable=False),
        sa.Column("claim_text", sa.Text(), nullable=False),
        sa.Column("evidence_quote", sa.Text(), nullable=False),
        sa.Column("evidence_start", sa.Integer(), nullable=False),
        sa.Column("evidence_end", sa.Integer(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("source_authority", sa.String(length=20), nullable=False),
        sa.Column("extraction_method", sa.String(length=40), nullable=False),
        sa.Column("dedupe_key", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["run_id"], ["research_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["evidence_id", "run_id", "source_id"],
            ["evidence_records.id", "evidence_records.run_id", "evidence_records.source_id"],
            ondelete="CASCADE",
            name="fk_signal_evidence_same_run_source",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "run_id", "source_id", "dedupe_key", name="uq_signal_run_source_dedupe"
        ),
    )
    op.create_index("ix_signal_records_run_id", "signal_records", ["run_id"])
    op.create_index("ix_signal_records_source_id", "signal_records", ["source_id"])
    op.create_index("ix_signal_records_evidence_id", "signal_records", ["evidence_id"])


def downgrade() -> None:
    op.drop_index("ix_signal_records_evidence_id", table_name="signal_records")
    op.drop_index("ix_signal_records_source_id", table_name="signal_records")
    op.drop_index("ix_signal_records_run_id", table_name="signal_records")
    op.drop_table("signal_records")
