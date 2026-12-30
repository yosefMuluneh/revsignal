import os
import uuid

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import EvidenceRecord, ResearchRunSource, Source
from app.research.schemas import ResearchRequest, SourceResult
from app.research.service import execute_research

pytestmark = pytest.mark.skipif(
    not os.environ.get("DATABASE_URL"),
    reason="PostgreSQL integration test requires DATABASE_URL",
)


class PostgresProvider:
    name = "postgres-integration"

    def __init__(self, url: str):
        self.url = url

    def search(self, query: str, limit: int) -> list[SourceResult]:
        return [
            SourceResult(
                url=self.url,
                title="Example Inc announces a product launch",
                snippet="Example Inc announced a new product launch for customers.",
                published_at="Dec 10, 2026",
            )
        ]


def test_research_persistence_round_trip_on_postgresql() -> None:
    settings = Settings(research_article_fetch_enabled=False, research_max_queries=2)
    unique_url = f"https://news.example.org/integration/{uuid.uuid4()}/launch"
    engine = create_engine(settings.database_url, pool_pre_ping=True)

    try:
        with engine.connect() as connection:
            outer_transaction = connection.begin()
            session = Session(
                bind=connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            )
            try:
                run = execute_research(
                    session,
                    ResearchRequest(
                        company_name="Example Inc",
                        domain="example.com",
                        objective="recent product launches",
                    ),
                    PostgresProvider(unique_url),
                    settings,
                )
                assert run.status == "completed"
                assert len(run.sources) == 1
                assert len(run.evidence) == 1
                assert run.evidence[0].source_id == run.sources[0].source_id
                assert (
                    session.scalar(select(Source).where(Source.canonical_url == unique_url))
                    is not None
                )
                assert (
                    session.scalar(
                        select(ResearchRunSource).where(ResearchRunSource.run_id == run.id)
                    )
                    is not None
                )
                assert (
                    session.scalar(select(EvidenceRecord).where(EvidenceRecord.run_id == run.id))
                    is not None
                )
            finally:
                session.close()
                outer_transaction.rollback()
    finally:
        engine.dispose()
