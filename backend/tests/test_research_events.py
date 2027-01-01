import json
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import research as research_routes
from app.db.base import Base
from app.db.models import ResearchExecutionEvent, ResearchRun
from app.db.session import get_db
from app.main import app
from app.research.events import append_research_event


def _database():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return engine, sessionmaker(engine, expire_on_commit=False)


def test_event_writer_persists_ordered_events() -> None:
    engine, factory = _database()
    with factory.begin() as db:
        run = ResearchRun(company_name="Example Inc", objective="research", status="completed")
        db.add(run)
        db.flush()
        append_research_event(db, run.id, "queued", "Research run accepted.")
        append_research_event(db, run.id, "completed", "Research run completed.")
        run_id = run.id

    with factory() as db:
        events = db.scalars(
            select(ResearchExecutionEvent)
            .where(ResearchExecutionEvent.run_id == run_id)
            .order_by(ResearchExecutionEvent.id)
        ).all()
        assert [event.event_type for event in events] == ["queued", "completed"]
        assert events[0].id < events[1].id
    engine.dispose()


def test_sse_replays_persisted_events_and_supports_last_event_id(monkeypatch) -> None:
    engine, factory = _database()
    with factory.begin() as db:
        run = ResearchRun(
            company_name="Example Inc",
            objective="research",
            status="completed",
            completed_at=datetime.now(UTC),
        )
        db.add(run)
        db.flush()
        append_research_event(db, run.id, "queued", "Research run accepted.")
        append_research_event(db, run.id, "completed", "Research run completed.")
        run_id = run.id

    def override_get_db():
        with factory() as db:
            yield db

    monkeypatch.setattr(research_routes, "SessionLocal", factory)
    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        response = client.get(f"/api/v1/research-runs/{run_id}/events")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        assert "event: queued" in response.text
        assert "event: completed" in response.text

        with factory() as db:
            first_id = db.scalar(
                select(ResearchExecutionEvent.id)
                .where(ResearchExecutionEvent.run_id == run_id)
                .order_by(ResearchExecutionEvent.id)
            )
        replay = client.get(
            f"/api/v1/research-runs/{run_id}/events",
            headers={"Last-Event-ID": str(first_id)},
        )
        assert replay.status_code == 200
        assert "event: queued" not in replay.text
        assert "event: completed" in replay.text

        invalid = client.get(
            f"/api/v1/research-runs/{run_id}/events",
            headers={"Last-Event-ID": "not-an-integer"},
        )
        assert invalid.status_code == 400
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()
