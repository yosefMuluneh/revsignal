from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import research as research_routes
from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.research.schemas import SourceResult


class FakeProvider:
    name = "api-test"

    def search(self, query: str, limit: int) -> list[SourceResult]:
        return [
            SourceResult(
                url="https://news.example.org/example-launch",
                title="Example Inc announces a new product launch",
                snippet=(
                    "Example Inc announced a new product launch for enterprise customers."
                ),
                published_at="Dec 10, 2026",
            )
        ]


@pytest.fixture
def api_client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    settings = Settings(research_article_fetch_enabled=False)
    monkeypatch.setattr(research_routes, "get_settings", lambda: settings)
    monkeypatch.setattr(
        research_routes, "SerperSearchProvider", lambda _: FakeProvider()
    )

    def override_get_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def test_research_api_creates_lists_and_retrieves_run(api_client: TestClient) -> None:
    response = api_client.post(
        "/api/v1/research-runs",
        json={
            "company_name": "Example Inc",
            "domain": "example.com",
            "objective": "recent product launches",
        },
    )

    assert response.status_code == 201
    run = response.json()
    assert run["status"] == "completed"
    assert len(run["sources"]) == 1
    assert len(run["evidence"]) == 1
    assert len(run["signals"]) == 1

    retrieved = api_client.get(f"/api/v1/research-runs/{run['id']}")
    assert retrieved.status_code == 200
    assert retrieved.json()["id"] == run["id"]

    listed = api_client.get("/api/v1/research-runs?limit=1&offset=0")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [run["id"]]


def test_research_api_returns_404_for_unknown_run(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/research-runs/not-a-real-run")
    assert response.status_code == 404
