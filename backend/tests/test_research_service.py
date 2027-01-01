from datetime import UTC, datetime
from threading import Lock

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.base import Base
from app.db.models import (
    EvidenceRecord,
    ResearchExecutionEvent,
    ResearchRun,
    ResearchRunSource,
    SignalRecord,
    Source,
)
from app.research.article_fetcher import ArticleFetchResult
from app.research.providers import SearchProviderError
from app.research.schemas import ResearchRequest, SourceResult
from app.research.service import execute_research


class FakeProvider:
    name = "fake"

    def __init__(self, results=None, fail_calls=()):
        self.results = results
        self.fail_calls = set(fail_calls)
        self.calls = 0
        self.lock = Lock()

    def search(self, query: str, limit: int) -> list[SourceResult]:
        with self.lock:
            self.calls += 1
            call_number = self.calls
        if call_number in self.fail_calls:
            raise SearchProviderError("provider unavailable")
        return list(self.results or [])[:limit]


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session
    engine.dispose()


def request() -> ResearchRequest:
    return ResearchRequest(
        company_name="Example Inc",
        domain="example.com",
        objective="recent product launches and expansion signals",
    )


def settings(**overrides) -> Settings:
    values = {
        "serper_api_key": "test",
        "research_max_queries": 4,
        "research_article_fetch_enabled": False,
    }
    values.update(overrides)
    return Settings(**values)


def result(url="https://news.example.org/example-launch") -> SourceResult:
    return SourceResult(
        url=url,
        title="Example Inc announces a new product launch",
        snippet="Example Inc announced a new product launch for enterprise customers.",
        published_at="Dec 10, 2026",
    )


def test_research_persists_deduplicated_sources_and_source_linked_evidence(
    db_session: Session,
) -> None:
    provider = FakeProvider(
        results=[
            result(),
            result("https://news.example.org/example-launch?utm_source=serper"),
        ]
    )

    run = execute_research(db_session, request(), provider, settings())

    assert run.status == "completed"
    assert provider.calls == 4
    assert len(db_session.scalars(select(Source)).all()) == 1
    assert len(db_session.scalars(select(ResearchRunSource)).all()) == 1
    evidence = db_session.scalars(select(EvidenceRecord)).all()
    assert len(evidence) == 1
    assert evidence[0].source_id == run.sources[0].source_id
    assert evidence[0].evidence_text == run.sources[0].snippet


def test_empty_successful_search_is_no_results(db_session: Session) -> None:
    run = execute_research(db_session, request(), FakeProvider(), settings())

    assert run.status == "no_results"
    assert run.error_message is None
    assert run.sources == []
    assert run.evidence == []


def test_partial_provider_failure_preserves_successful_results(db_session: Session) -> None:
    provider = FakeProvider(results=[result()], fail_calls={2})

    run = execute_research(db_session, request(), provider, settings())

    assert run.status == "partial"
    assert "1 of 4" in run.error_message
    assert len(run.sources) == 1
    assert len(run.evidence) == 1


def test_all_provider_queries_failing_marks_run_failed(db_session: Session) -> None:
    provider = FakeProvider(fail_calls={1, 2, 3, 4})

    run = execute_research(db_session, request(), provider, settings())

    assert run.status == "failed"
    assert run.completed_at is not None
    assert run.sources == []
    assert run.evidence == []


def test_article_fetch_failure_does_not_discard_snippet_evidence(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.research import service

    monkeypatch.setattr(
        service,
        "fetch_article",
        lambda *args, **kwargs: ArticleFetchResult(
            "failed", None, None, datetime.now(UTC), "http_status_403"
        ),
    )
    run = execute_research(
        db_session,
        request(),
        FakeProvider(results=[result()]),
        settings(research_article_fetch_enabled=True),
    )

    assert run.status == "completed"
    assert run.sources[0].extraction_status == "failed"
    assert run.sources[0].extraction_error_code == "http_status_403"
    assert len(run.evidence) == 1
    assert run.evidence[0].evidence_type == "search_snippet"


def test_extracted_article_generates_evidence_linked_signals(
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
        request(),
        FakeProvider(results=[result()]),
        settings(research_article_fetch_enabled=True),
    )

    assert run.status == "completed"
    signals = db_session.scalars(select(SignalRecord).where(SignalRecord.run_id == run.id)).all()
    assert {signal.category for signal in signals} == {
        "product_launch",
        "expansion",
        "capacity",
    }
    evidence_by_id = {item.id: item for item in run.evidence}
    for signal in signals:
        evidence = evidence_by_id[signal.evidence_id]
        assert evidence.evidence_type == "article_text"
        assert evidence.evidence_text[signal.evidence_start : signal.evidence_end] == (
            signal.evidence_quote
        )
        assert signal.source_id == evidence.source_id


def test_signal_database_constraints_reject_invalid_confidence(db_session: Session) -> None:
    run = ResearchRun(
        company_name="Example Inc",
        domain="example.com",
        objective="test evidence",
        status="completed",
    )
    source = Source(
        canonical_url="https://example.com/news",
        url="https://example.com/news",
        title="Example launch",
        snippet="Example launch evidence.",
        domain="example.com",
        provider="test",
    )
    db_session.add_all([run, source])
    db_session.commit()

    evidence = EvidenceRecord(
        run_id=run.id,
        source_id=source.id,
        evidence_text="Example Inc announced a new product launch.",
        evidence_type="article_text",
        extraction_method="test",
    )
    db_session.add(evidence)
    db_session.commit()

    invalid_signal = SignalRecord(
        run_id=run.id,
        source_id=source.id,
        evidence_id=evidence.id,
        category="product_launch",
        polarity="positive",
        claim_text="Example Inc announced a new product launch.",
        evidence_quote="Example Inc announced a new product launch.",
        evidence_start=0,
        evidence_end=43,
        confidence=1.2,
        source_authority="first_party",
        extraction_method="test",
        dedupe_key="invalid-confidence",
    )
    db_session.add(invalid_signal)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_signal_cannot_reference_evidence_from_another_run_or_source(
    db_session: Session,
) -> None:
    first_run = ResearchRun(
        company_name="Example One",
        domain="one.example",
        objective="first run",
        status="completed",
    )
    second_run = ResearchRun(
        company_name="Example Two",
        domain="two.example",
        objective="second run",
        status="completed",
    )
    first_source = Source(
        canonical_url="https://one.example/news",
        url="https://one.example/news",
        domain="one.example",
        provider="test",
    )
    second_source = Source(
        canonical_url="https://two.example/news",
        url="https://two.example/news",
        domain="two.example",
        provider="test",
    )
    db_session.add_all([first_run, second_run, first_source, second_source])
    db_session.commit()

    evidence = EvidenceRecord(
        run_id=first_run.id,
        source_id=first_source.id,
        evidence_text="Example One announced a new product launch.",
        evidence_type="article_text",
        extraction_method="test",
    )
    db_session.add(evidence)
    db_session.commit()

    mismatched_signal = SignalRecord(
        run_id=second_run.id,
        source_id=second_source.id,
        evidence_id=evidence.id,
        category="product_launch",
        polarity="positive",
        claim_text="Example One announced a new product launch.",
        evidence_quote="Example One announced a new product launch.",
        evidence_start=0,
        evidence_end=43,
        confidence=0.8,
        source_authority="third_party",
        extraction_method="test",
        dedupe_key="mismatched-provenance",
    )
    db_session.add(mismatched_signal)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_retryable_all_provider_failure_keeps_run_non_terminal(db_session: Session) -> None:
    run = ResearchRun(
        company_name="Example Inc",
        domain="example.com",
        objective="recent product launches",
        status="running",
    )
    db_session.add(run)
    db_session.commit()

    from app.research.service import execute_research_for_run

    result_run = execute_research_for_run(
        db_session,
        run.id,
        FakeProvider(fail_calls={1, 2, 3, 4}),
        settings(),
        retryable=True,
    )

    assert result_run.status == "retrying"
    assert result_run.completed_at is None
    assert result_run.error_message == "Search provider attempt failed; retry scheduled."


def test_research_graph_persists_safe_step_events_with_run_results(db_session: Session) -> None:
    run = execute_research(
        db_session,
        request(),
        FakeProvider(results=[result()]),
        settings(),
    )

    events = db_session.scalars(
        select(ResearchExecutionEvent)
        .where(ResearchExecutionEvent.run_id == run.id)
        .order_by(ResearchExecutionEvent.id)
    ).all()

    assert [item.event_type for item in events] == [
        "plan_created",
        "plan_validated",
        "search_completed",
        "completed",
    ]
    assert events[0].payload == {"query_count": 4}
    assert events[2].payload["candidate_count"] == 4
    assert all("api_key" not in str(item.payload).lower() for item in events)
