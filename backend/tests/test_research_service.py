import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.base import Base
from app.db.models import EvidenceRecord, Source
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
                title="Example company",
                snippet="Example launched a new product.",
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


def run_research(db: Session, provider: FakeProvider):
    return execute_research(
        db,
        ResearchRequest(
            company_name="Example Inc",
            domain="example.com",
            objective="recent product launches and expansion signals",
        ),
        provider,
        Settings(serper_api_key="test", research_max_queries=4),
    )


def test_research_persists_deduplicated_sources_and_linked_evidence(db_session: Session) -> None:
    run = run_research(db_session, FakeProvider())
    sources = db_session.scalars(select(Source)).all()
    evidence = db_session.scalars(select(EvidenceRecord)).all()

    assert run.status == "completed"
    assert len(sources) == 1
    assert len(evidence) == 1
    assert evidence[0].source_id == sources[0].id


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
        title="Example launch",
        snippet="Example announced a product.",
    )
    provider = FakeProvider(results_by_call={2: [result]})

    run = run_research(db_session, provider)

    assert run.status == "completed"
    assert provider.calls == 4
    assert len(run.sources) == 1
    assert len(run.evidence) == 1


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
