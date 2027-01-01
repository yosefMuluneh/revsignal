from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class ResearchRun(Base):
    __tablename__ = "research_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'running', 'retrying', 'completed', "
            "'partial', 'no_results', 'failed')",
            name="ck_research_runs_status",
        ),
        Index("ix_research_runs_execution_lease", "status", "execution_lease_expires_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    company_name: Mapped[str] = mapped_column(String(200), nullable=False)
    domain: Mapped[str | None] = mapped_column(String(253))
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    execution_lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    sources: Mapped[list[ResearchRunSource]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    evidence: Mapped[list[EvidenceRecord]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    signals: Mapped[list[SignalRecord]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    outbox_job: Mapped[ResearchJobOutbox | None] = relationship(
        back_populates="run", cascade="all, delete-orphan", uselist=False
    )


class ResearchJobOutbox(Base):
    __tablename__ = "research_job_outbox"
    __table_args__ = (
        CheckConstraint("dispatch_attempts >= 0", name="ck_research_job_dispatch_attempts"),
        Index("ix_research_job_outbox_pending", "dispatched_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    dispatch_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dispatch_generation: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    last_dispatch_error: Mapped[str | None] = mapped_column(String(240))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    run: Mapped[ResearchRun] = relationship(back_populates="outbox_job")


class ResearchExecutionEvent(Base):
    __tablename__ = "research_execution_events"
    __table_args__ = (
        Index("ix_research_execution_events_run_id_id", "run_id", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    message: Mapped[str] = mapped_column(String(240), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    canonical_url: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(Text)
    snippet: Mapped[str | None] = mapped_column(Text)
    domain: Mapped[str | None] = mapped_column(String(253))
    published_at: Mapped[str | None] = mapped_column(String(100))
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    provider_metadata: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    runs: Mapped[list[ResearchRunSource]] = relationship(back_populates="source")
    evidence: Mapped[list[EvidenceRecord]] = relationship(back_populates="source")
    signals: Mapped[list[SignalRecord]] = relationship(back_populates="source")


class ResearchRunSource(Base):
    __tablename__ = "research_run_sources"
    __table_args__ = (
        CheckConstraint("relevance_score >= 0", name="ck_run_source_relevance_nonnegative"),
    )

    run_id: Mapped[str] = mapped_column(
        ForeignKey("research_runs.id", ondelete="CASCADE"), primary_key=True
    )
    source_id: Mapped[str] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), primary_key=True
    )
    query: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int | None] = mapped_column(Integer)
    url: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    snippet: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[str | None] = mapped_column(String(100))
    provider: Mapped[str | None] = mapped_column(String(50))
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    relevance_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    article_text: Mapped[str | None] = mapped_column(Text)
    extraction_status: Mapped[str | None] = mapped_column(String(40))
    extraction_method: Mapped[str | None] = mapped_column(String(40))
    extraction_error_code: Mapped[str | None] = mapped_column(String(80))
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    run: Mapped[ResearchRun] = relationship(back_populates="sources")
    source: Mapped[Source] = relationship(back_populates="runs")


class EvidenceRecord(Base):
    __tablename__ = "evidence_records"
    __table_args__ = (
        UniqueConstraint("id", "run_id", "source_id", name="uq_evidence_identity"),
        Index("ix_evidence_records_run_id", "run_id"),
        Index("ix_evidence_records_source_id", "source_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[str] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), nullable=False
    )
    evidence_text: Mapped[str] = mapped_column(Text, nullable=False)
    query: Mapped[str | None] = mapped_column(Text)
    evidence_type: Mapped[str] = mapped_column(String(40), nullable=False, default="search_snippet")
    extraction_method: Mapped[str] = mapped_column(
        String(40), nullable=False, default="provider_snippet"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    run: Mapped[ResearchRun] = relationship(back_populates="evidence")
    source: Mapped[Source] = relationship(back_populates="evidence")


class SignalRecord(Base):
    __tablename__ = "signal_records"
    __table_args__ = (
        UniqueConstraint("run_id", "source_id", "dedupe_key", name="uq_signal_run_source_dedupe"),
        ForeignKeyConstraint(
            ["evidence_id", "run_id", "source_id"],
            ["evidence_records.id", "evidence_records.run_id", "evidence_records.source_id"],
            ondelete="CASCADE",
            name="fk_signal_evidence_same_run_source",
        ),
        CheckConstraint(
            "category IN ('financial_performance', 'partnership', 'customer_win', "
            "'capacity', 'investment', 'expansion', 'product_launch')",
            name="ck_signal_records_category",
        ),
        CheckConstraint(
            "polarity IN ('positive', 'negative', 'neutral')", name="ck_signal_records_polarity"
        ),
        CheckConstraint(
            "source_authority IN ('first_party', 'third_party', 'unknown')",
            name="ck_signal_records_source_authority",
        ),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_signal_records_confidence"),
        CheckConstraint(
            "evidence_start >= 0 AND evidence_end > evidence_start",
            name="ck_signal_records_evidence_offsets",
        ),
        Index("ix_signal_records_run_id", "run_id"),
        Index("ix_signal_records_source_id", "source_id"),
        Index("ix_signal_records_evidence_id", "evidence_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[str] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), nullable=False
    )
    evidence_id: Mapped[str] = mapped_column(String(36), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    polarity: Mapped[str] = mapped_column(String(20), nullable=False)
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_quote: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_start: Mapped[int] = mapped_column(Integer, nullable=False)
    evidence_end: Mapped[int] = mapped_column(Integer, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    source_authority: Mapped[str] = mapped_column(String(20), nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(40), nullable=False)
    dedupe_key: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    run: Mapped[ResearchRun] = relationship(back_populates="signals")
    source: Mapped[Source] = relationship(back_populates="signals")
    evidence: Mapped[EvidenceRecord] = relationship(overlaps="run,signals,source")
