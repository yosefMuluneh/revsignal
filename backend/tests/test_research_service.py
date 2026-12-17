from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.base import Base
from app.db.models import EvidenceRecord, Source
from app.research.schemas import ResearchRequest, SourceResult
from app.research.service import execute_research


class FakeProvider:
    name = "fake"

    def search(self, query: str, limit: int) -> list[SourceResult]:
        return [
            SourceResult(
                url="https://www.example.com/company?utm_source=search",
                title="Example company",
                snippet="Example launched a new product.",
            )
        ]


def test_research_persists_deduplicated_sources_and_linked_evidence() -> None:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        settings = Settings(serper_api_key="test", research_max_queries=2)
        run = execute_research(
            db,
            ResearchRequest(company_name="Example Inc", objective="company growth"),
            FakeProvider(),
            settings,
        )
        sources = db.scalars(select(Source)).all()
        evidence = db.scalars(select(EvidenceRecord)).all()
        assert run.status == "completed"
        assert len(sources) == 1
        assert len(evidence) == 1
        assert evidence[0].source_id == sources[0].id
    engine.dispose()
