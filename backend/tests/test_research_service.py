import os
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.routes.research import to_response
from app.core.config import Settings
from app.db.base import Base
from app.db.models import EvidenceRecord, ResearchRunSource, Source
from app.research.article_fetcher import ArticleFetchResult
from app.research.providers import SearchProviderError
from app.research.schemas import ResearchRequest, SourceResult
from app.research.service import execute_research


class FakeProvider:
    name = "fake"

    def __init__(
        self,
        results_by_call: dict[int, list[SourceResult]] | None = None,
        fail_on_call: int | None = None,
    ) -> None:
        self.results_by_call = results_by_call
        self.fail_on_call = fail_on_call
        self.calls = 0

    def search(self, query: str, limit: int) -> list[SourceResult]:
        self.calls += 1
        if self.fail_on_call == self.calls:
            raise SearchProviderError("Fake provider request failed.")
        if self.results_by_call is not None:
            return self.results_by_call.get(self.calls, [])[:limit]
        return [
            SourceResult(
                url="https://www.example.com/company?utm_source=search",
                title="Example company announces product launch",
                snippet="Example launched a new product.",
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


@pytest.fixture
def postgres_db_session():
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured.")
    engine = create_engine(database_url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        yield db
    Base.metadata.drop_all(engine)
    engine.dispose()


def run_research(db: Session, provider: FakeProvider):
    return execute_research(
        db,
        ResearchRequest(
            company_name="Example Inc",
            domain="example.com",
            objective="recent product launches and expansion signals",
        ),
        provider,
        Settings(
            serper_api_key="test",
            research_max_queries=4,
            research_article_fetch_enabled=False,
        ),
    )


def test_research_persists_deduplicated_sources_and_linked_evidence(db_session: Session) -> None:
    run = run_research(db_session, FakeProvider())
    sources = db_session.scalars(select(Source)).all()
    evidence = db_session.scalars(select(EvidenceRecord)).all()
    links = db_session.scalars(select(ResearchRunSource)).all()

    assert run.status == "completed"
    assert len(sources) == 1
    assert len(links) == 1
    assert len(evidence) == 1
    assert evidence[0].source_id == sources[0].id
    assert evidence[0].evidence_text == links[0].snippet
    assert evidence[0].query == links[0].query
    assert links[0].retrieved_at is not None
    assert links[0].relevance_score > 0


def test_research_marks_empty_search_as_no_results(db_session: Session) -> None:
    provider = FakeProvider(results_by_call={})

    run = run_research(db_session, provider)

    assert run.status == "no_results"
    assert run.error_message is None
    assert provider.calls == 4
    assert db_session.scalars(select(Source)).all() == []
    assert db_session.scalars(select(EvidenceRecord)).all() == []


def test_research_completes_when_some_queries_return_results(db_session: Session) -> None:
    result = SourceResult(
        url="https://news.example.org/acme-launch",
        title="Example Inc announces product launch",
        snippet="Example Inc announced a new product.",
        published_at="Dec 10, 2026",
    )
    provider = FakeProvider(results_by_call={2: [result]})

    run = run_research(db_session, provider)

    assert run.status == "completed"
    assert provider.calls == 4
    assert len(run.sources) == 1
    assert len(run.evidence) == 1


def test_irrelevant_only_results_produce_no_results(db_session: Session) -> None:
    irrelevant = SourceResult(
        url="https://learn.microsoft.com/en-us/answers/questions/123",
        title="Teams app not working",
        snippet="A user reports a support error.",
        published_at="Dec 10, 2026",
    )
    run = run_research(db_session, FakeProvider(results_by_call={1: [irrelevant]}))

    assert run.status == "no_results"
    assert run.sources == []
    assert run.evidence == []


def test_best_duplicate_observation_is_used_for_source_and_evidence(db_session: Session) -> None:
    generic = SourceResult(
        url="https://news.example.org/acme",
        title="Example Inc",
        snippet="Read about Example Inc.",
        published_at="Dec 10, 2026",
    )
    announcement = SourceResult(
        url="https://news.example.org/acme?utm_source=search",
        title="Example Inc announces product launch",
        snippet="Example Inc announced a new product launch.",
        published_at="Dec 10, 2026",
    )
    provider = FakeProvider(results_by_call={1: [generic], 2: [announcement]})

    run = run_research(db_session, provider)

    assert len(run.sources) == 1
    assert len(run.evidence) == 1
    link = run.sources[0]
    evidence = run.evidence[0]
    assert link.title == announcement.title
    assert link.snippet == announcement.snippet
    assert evidence.evidence_text == link.snippet
    assert evidence.query == link.query


def test_reused_global_source_has_fresh_run_specific_metadata(db_session: Session) -> None:
    first = run_research(db_session, FakeProvider())
    global_source = db_session.scalar(select(Source))
    original_global_retrieved_at = global_source.retrieved_at

    changed_result = SourceResult(
        url="https://www.example.com/company",
        title="Example Inc announces major expansion",
        snippet="Example Inc announced a major market expansion.",
        published_at="Dec 15, 2026",
    )
    second = run_research(db_session, FakeProvider(results_by_call={1: [changed_result]}))
    second_link = second.sources[0]

    assert len(db_session.scalars(select(Source)).all()) == 1
    assert second_link.source_id == global_source.id
    assert second_link.title == changed_result.title
    assert second_link.snippet == changed_result.snippet
    assert second_link.retrieved_at >= first.sources[0].retrieved_at
    assert global_source.retrieved_at == original_global_retrieved_at


def test_run_response_uses_run_specific_source_snapshot(db_session: Session) -> None:
    run = run_research(db_session, FakeProvider())
    response = to_response(run)

    assert response["sources"][0]["snippet"] == run.sources[0].snippet
    assert response["sources"][0]["retrieved_at"] == run.sources[0].retrieved_at
    assert response["sources"][0]["query"] == run.sources[0].query
    assert response["sources"][0]["url"] == run.sources[0].url
    assert response["evidence"][0]["evidence_text"] == response["sources"][0]["snippet"]


def test_article_extraction_is_saved_as_separate_evidence(db_session: Session, monkeypatch) -> None:
    from app.research import service

    article = "The company announced a major expansion. " * 12
    fetched_at = datetime.now(UTC)
    monkeypatch.setattr(
        service,
        "fetch_article",
        lambda *args, **kwargs: ArticleFetchResult(
            "extracted", article, "trafilatura", fetched_at
        ),
    )
    request = ResearchRequest(
        company_name="Example Inc",
        domain="example.com",
        objective="recent product launches and expansion signals",
    )
    run = execute_research(
        db_session,
        request,
        FakeProvider(),
        Settings(serper_api_key="test", research_max_queries=4),
    )

    assert run.status == "completed"
    assert len(run.evidence) == 2
    article_evidence = next(item for item in run.evidence if item.evidence_type == "article_text")
    assert article_evidence.evidence_text == article
    assert article_evidence.extraction_method == "trafilatura"
    assert run.sources[0].article_text == article
    assert run.sources[0].extraction_status == "extracted"
    assert run.sources[0].extraction_error_code is None
    assert run.sources[0].fetched_at == fetched_at
    response = to_response(run)
    assert response["sources"][0]["extraction_status"] == "extracted"
    assert response["sources"][0]["extraction_error_code"] is None


def test_article_fetch_failure_does_not_fail_research_run(
    db_session: Session, monkeypatch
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
        ResearchRequest(
            company_name="Example Inc",
            domain="example.com",
            objective="recent product launches and expansion signals",
        ),
        FakeProvider(),
        Settings(serper_api_key="test", research_max_queries=4),
    )

    assert run.status == "completed"
    assert run.sources[0].extraction_status == "failed"
    assert run.sources[0].extraction_error_code == "http_status_403"
    assert len(run.evidence) == 1
    assert run.evidence[0].evidence_type == "search_snippet"
    response = to_response(run)
    assert response["sources"][0]["extraction_error_code"] == "http_status_403"


def test_provider_failure_marks_run_failed_and_rolls_back_partial_data(
    db_session: Session,
) -> None:
    provider = FakeProvider(fail_on_call=2)

    run = run_research(db_session, provider)

    assert run.status == "failed"
    assert run.error_message == "Fake provider request failed."
    assert run.completed_at is not None
    assert db_session.scalars(select(Source)).all() == []
    assert db_session.scalars(select(EvidenceRecord)).all() == []


def test_resolved_duplicate_source_is_merged_without_losing_run_evidence(
    db_session: Session, monkeypatch
) -> None:
    from app.research import service

    original_merge = service._merge_source_records

    def merge_with_loaded_relationships(db, source, existing, current_link):
        # Reproduce the loaded parent-side collections that made the ORM schedule
        # NOT NULL foreign keys for NULL during Session.delete(source).
        _ = source.evidence
        _ = source.runs
        _ = source.signals
        _ = existing.evidence
        _ = existing.runs
        _ = existing.signals
        return original_merge(db, source, existing, current_link)

    monkeypatch.setattr(service, "_merge_source_records", merge_with_loaded_relationships)

    canonical = Source(
        canonical_url="https://news.example.org/canonical-article",
        url="https://news.example.org/canonical-article",
        title="Existing canonical source",
        snippet="Existing source snippet.",
        domain="news.example.org",
        published_at="Dec 10, 2026",
        provider="fake",
        provider_metadata={},
    )
    db_session.add(canonical)
    db_session.commit()

    article = "Example Inc announced a major product launch. " * 4
    fetched_at = datetime.now(UTC)
    monkeypatch.setattr(
        service,
        "fetch_article",
        lambda *args, **kwargs: ArticleFetchResult(
            "extracted",
            article,
            "trafilatura",
            fetched_at,
            final_url="https://news.example.org/canonical-article",
        ),
    )
    run = execute_research(
        db_session,
        ResearchRequest(
            company_name="Example Inc",
            domain="example.com",
            objective="recent product launches and expansion signals",
        ),
        FakeProvider(),
        Settings(serper_api_key="test", research_max_queries=4),
    )

    sources = db_session.scalars(select(Source)).all()
    links = db_session.scalars(select(ResearchRunSource)).all()
    evidence = db_session.scalars(select(EvidenceRecord)).all()

    assert run.status == "completed"
    assert len(sources) == 1
    assert sources[0].id == canonical.id
    assert sources[0].canonical_url == "https://news.example.org/canonical-article"
    assert sources[0].domain == "news.example.org"
    assert len(links) == 1
    assert links[0].source_id == canonical.id
    assert links[0].url == "https://news.example.org/canonical-article"
    assert len(evidence) == 2
    assert all(item.source_id == canonical.id for item in evidence)
    assert any(item.evidence_type == "article_text" for item in evidence)



def test_postgres_source_merge_preserves_non_null_foreign_keys(
    postgres_db_session: Session, monkeypatch
) -> None:
    from app.research import service

    original_merge = service._merge_source_records

    def merge_with_loaded_relationships(db, source, existing, current_link):
        _ = source.evidence
        _ = source.runs
        _ = source.signals
        _ = existing.evidence
        _ = existing.runs
        _ = existing.signals
        return original_merge(db, source, existing, current_link)

    monkeypatch.setattr(service, "_merge_source_records", merge_with_loaded_relationships)
    canonical = Source(
        canonical_url="https://news.example.org/canonical-article",
        url="https://news.example.org/canonical-article",
        title="Canonical article",
        snippet="Canonical snippet.",
        domain="news.example.org",
        published_at="Dec 10, 2026",
        provider="fake",
        provider_metadata={},
    )
    postgres_db_session.add(canonical)
    postgres_db_session.commit()

    request = ResearchRequest(
        company_name="Example Inc",
        domain="example.com",
        objective="recent product launches and expansion signals",
    )
    previous_run = execute_research(
        postgres_db_session,
        request,
        FakeProvider(),
        Settings(
            serper_api_key="test",
            research_max_queries=4,
            research_article_fetch_enabled=False,
        ),
    )
    assert previous_run.status == "completed"

    article = "Example Inc announced a major product launch. " * 4
    monkeypatch.setattr(
        service,
        "fetch_article",
        lambda *args, **kwargs: ArticleFetchResult(
            "extracted",
            article,
            "trafilatura",
            datetime.now(UTC),
            final_url="https://news.example.org/canonical-article",
        ),
    )
    run = execute_research(
        postgres_db_session,
        request,
        FakeProvider(),
        Settings(serper_api_key="test", research_max_queries=4),
    )

    assert run.status == "completed"
    sources = postgres_db_session.scalars(select(Source)).all()
    links = postgres_db_session.scalars(select(ResearchRunSource)).all()
    evidence = postgres_db_session.scalars(select(EvidenceRecord)).all()
    assert len(sources) == 1
    assert len(links) == 2
    assert all(link.source_id == canonical.id for link in links)
    assert len(evidence) == 3
    assert all(item.source_id == canonical.id for item in evidence)
