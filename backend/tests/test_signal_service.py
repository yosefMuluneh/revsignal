from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.routes.research import to_response
from app.core.config import Settings
from app.db.base import Base
from app.db.models import SignalRecord
from app.research.article_fetcher import ArticleFetchResult
from app.research.schemas import ResearchRequest, SourceResult
from app.research.service import execute_research


class OneResultProvider:
    name = "test"

    def search(self, query: str, limit: int) -> list[SourceResult]:
        return [
            SourceResult(
                url="https://www.example.com/news/launch",
                title="Example Inc announces new product launch",
                snippet=(
                    "Example Inc announced a new product launch for enterprise customers."
                ),
                published_at="Dec 10, 2026",
            )
        ]


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        yield db
    engine.dispose()


def test_research_persists_signals_linked_to_article_evidence(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.research import service

    article = (
        "Example Inc announced a new product launch for enterprise customers. "
        "The company will expand its footprint in the region. "
        "It will add 500 megawatts of data center capacity."
    )
    monkeypatch.setattr(
        service,
        "fetch_article",
        lambda *args, **kwargs: ArticleFetchResult(
            "extracted", article, "trafilatura", datetime.now(UTC)
        ),
    )
    run = execute_research(
        db_session,
        ResearchRequest(
            company_name="Example Inc",
            domain="example.com",
            objective="recent product launches and expansion signals",
        ),
        OneResultProvider(),
        Settings(serper_api_key="test", research_max_queries=4),
    )

    signals = db_session.scalars(
        select(SignalRecord).where(SignalRecord.run_id == run.id)
    ).all()
    assert run.status == "completed"
    assert {signal.category for signal in signals} == {
        "product_launch",
        "expansion",
        "capacity",
    }
    assert all(signal.source_authority == "first_party" for signal in signals)
    assert all(signal.extraction_method == "rule_based_v1" for signal in signals)
    assert all(signal.evidence_quote for signal in signals)

    evidence_by_id = {item.id: item for item in run.evidence}
    for signal in signals:
        evidence = evidence_by_id[signal.evidence_id]
        assert evidence.evidence_type == "article_text"
        assert (
            evidence.evidence_text[signal.evidence_start : signal.evidence_end]
            == signal.evidence_quote
        )


def test_run_response_exposes_signal_provenance(db_session: Session, monkeypatch) -> None:
    from app.research import service

    article = "Example Inc announced a new product launch for enterprise customers."
    monkeypatch.setattr(
        service,
        "fetch_article",
        lambda *args, **kwargs: ArticleFetchResult(
            "extracted", article, "trafilatura", datetime.now(UTC)
        ),
    )
    run = execute_research(
        db_session,
        ResearchRequest(
            company_name="Example Inc",
            domain="example.com",
            objective="recent product launches",
        ),
        OneResultProvider(),
        Settings(serper_api_key="test", research_max_queries=4),
    )

    response = to_response(run)
    assert len(response["signals"]) == 1
    signal = response["signals"][0]
    assert signal["category"] == "product_launch"
    assert signal["source_authority"] == "first_party"
    assert signal["evidence_id"] in {item.id for item in run.evidence}
    assert signal["evidence_quote"] == signal["claim_text"]
