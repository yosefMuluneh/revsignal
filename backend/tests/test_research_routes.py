from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models import ResearchJobOutbox
from app.db.session import get_db
from app.main import app


@pytest.fixture
def api_client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)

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
    assert response.status_code == 202
    assert response.headers["location"].endswith(response.json()["id"])
    assert response.headers["retry-after"] == "2"
    return response.json()


def test_research_api_persists_pending_run_and_outbox_atomically(api_client: TestClient) -> None:
    run = create_run(api_client)
    assert run["status"] == "pending"
    assert run["source_count"] == run["evidence_count"] == run["signal_count"] == 0
    with next(app.dependency_overrides[get_db]()) as db:
        outbox = db.scalar(select(ResearchJobOutbox).where(ResearchJobOutbox.run_id == run["id"]))
        assert outbox is not None
        assert outbox.dispatched_at is None


def test_research_run_summary_filters_and_paginates_pending_runs(api_client: TestClient) -> None:
    first = create_run(api_client)
    second = create_run(api_client)
    page = api_client.get(
        "/api/v1/research-runs/summary",
        params={"status": "pending", "company_name": "Example Inc", "limit": 1},
    )
    assert page.status_code == 200
    payload = page.json()
    assert payload["total"] == 2 and payload["has_more"] is True
    assert len(payload["items"]) == 1
    assert payload["items"][0]["id"] in {first["id"], second["id"]}
    next_page = api_client.get(
        "/api/v1/research-runs/summary",
        params={
            "status": "pending",
            "company_name": "Example Inc",
            "limit": 1,
            "offset": 1,
        },
    )
    assert next_page.status_code == 200
    assert next_page.json()["has_more"] is False
    assert next_page.json()["items"][0]["id"] != payload["items"][0]["id"]


def test_research_run_summary_returns_empty_page_for_non_matching_company(
    api_client: TestClient,
) -> None:
    create_run(api_client)
    response = api_client.get(
        "/api/v1/research-runs/summary", params={"company_name": "Missing Company"}
    )
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total"] == 0


def test_research_run_summary_rejects_unknown_status(api_client: TestClient) -> None:
    assert (
        api_client.get("/api/v1/research-runs/summary", params={"status": "unknown"}).status_code
        == 422
    )


def test_research_run_summary_rejects_blank_company_filter(api_client: TestClient) -> None:
    assert (
        api_client.get(
            "/api/v1/research-runs/summary", params={"company_name": "  "}
        ).status_code
        == 422
    )


def test_research_api_returns_404_for_unknown_run(api_client: TestClient) -> None:
    assert api_client.get("/api/v1/research-runs/not-a-real-run").status_code == 404
