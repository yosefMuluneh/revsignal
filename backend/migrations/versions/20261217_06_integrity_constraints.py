"""Add database checks for research lifecycle and signal integrity."""

from alembic import op

revision = "20261217_06"
down_revision = "20261217_05"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_check_constraint(
        "ck_research_runs_status",
        "research_runs",
        "status IN ('pending', 'running', 'completed', 'partial', 'no_results', 'failed')",
    )
    op.create_check_constraint(
        "ck_run_source_relevance_nonnegative",
        "research_run_sources",
        "relevance_score >= 0",
    )
    op.create_check_constraint(
        "ck_signal_records_category",
        "signal_records",
        "category IN ('financial_performance', 'partnership', 'customer_win', "
        "'capacity', 'investment', 'expansion', 'product_launch')",
    )
    op.create_check_constraint(
        "ck_signal_records_polarity",
        "signal_records",
        "polarity IN ('positive', 'negative', 'neutral')",
    )
    op.create_check_constraint(
        "ck_signal_records_source_authority",
        "signal_records",
        "source_authority IN ('first_party', 'third_party', 'unknown')",
    )
    op.create_check_constraint(
        "ck_signal_records_confidence",
        "signal_records",
        "confidence >= 0 AND confidence <= 1",
    )
    op.create_check_constraint(
        "ck_signal_records_evidence_offsets",
        "signal_records",
        "evidence_start >= 0 AND evidence_end > evidence_start",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_signal_records_evidence_offsets", "signal_records", type_="check"
    )
    op.drop_constraint(
        "ck_signal_records_confidence", "signal_records", type_="check"
    )
    op.drop_constraint(
        "ck_signal_records_source_authority", "signal_records", type_="check"
    )
    op.drop_constraint("ck_signal_records_polarity", "signal_records", type_="check")
    op.drop_constraint("ck_signal_records_category", "signal_records", type_="check")
    op.drop_constraint(
        "ck_run_source_relevance_nonnegative", "research_run_sources", type_="check"
    )
    op.drop_constraint("ck_research_runs_status", "research_runs", type_="check")
