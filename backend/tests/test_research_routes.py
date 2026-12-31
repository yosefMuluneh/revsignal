from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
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
                snippet=("Example Inc announced a new product launch for enterprise customers."),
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
    monkeypatch.setattr(research_routes, "SerperSearchProvider", lambda _: FakeProvider())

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


def create_run(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/research-runs",
        json={
            "company_name": "Example Inc",
            "domain": "example.com",
            "objective": "recent product launches",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_research_api_creates_lists_and_retrieves_run(api_client: TestClient) -> None:
    run = create_run(api_client)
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


def test_research_run_summary_filters_and_paginates_without_detail_payload(
    api_client: TestClient,
) -> None:
    first = create_run(api_client)
    second = create_run(api_client)

    page = api_client.get(
        "/api/v1/research-runs/summary",
        params={"status": "completed", "company_name": "Example Inc", "limit": 1},
    )
    assert page.status_code == 200
    payload = page.json()
    assert payload["total"] == 2
    assert payload["limit"] == 1
    assert payload["offset"] == 0
    assert payload["has_more"] is True
    assert len(payload["items"]) == 1
    assert payload["items"][0]["id"] in {first["id"], second["id"]}
    assert payload["items"][0]["source_count"] == 1
    assert payload["items"][0]["evidence_count"] == 1
    assert payload["items"][0]["signal_count"] == 1
    assert "sources" not in payload["items"][0]
    assert "evidence" not in payload["items"][0]
    assert "signals" not in payload["items"][0]

    next_page = api_client.get(
        "/api/v1/research-runs/summary",
        params={"status": "completed", "company_name": "Example Inc", "limit": 1, "offset": 1},
    )
    assert next_page.status_code == 200
    assert next_page.json()["total"] == 2
    assert next_page.json()["has_more"] is False
    assert next_page.json()["items"][0]["id"] != payload["items"][0]["id"]


def test_research_run_summary_returns_empty_page_for_non_matching_company(
    api_client: TestClient,
) -> None:
    create_run(api_client)
    response = api_client.get(
        "/api/v1/research-runs/summary",
        params={"company_name": "Missing Company"},
    )
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0
    assert response.json()["has_more"] is False


def test_research_run_summary_rejects_unknown_status(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/research-runs/summary", params={"status": "unknown"})
    assert response.status_code == 422


def test_research_run_summary_rejects_blank_company_filter(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/research-runs/summary", params={"company_name": "  "})
    assert response.status_code == 422


def test_research_api_returns_404_for_unknown_run(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/research-runs/not-a-real-run")
    assert response.status_code == 404
