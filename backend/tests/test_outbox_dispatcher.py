from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from rq.exceptions import NoSuchJobError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models import ResearchJobOutbox, ResearchRun
from app.workers import dispatcher


def _database():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory.begin() as db:
        run = ResearchRun(company_name="Example Inc", objective="research", status="pending")
        db.add(run)
        db.flush()
        db.add(ResearchJobOutbox(run_id=run.id))
        run_id = run.id
    return engine, factory, run_id


def test_dispatcher_enqueues_stable_job_and_marks_outbox_dispatched(monkeypatch) -> None:
    engine, factory, run_id = _database()
    jobs = {}

    class FakeConnection:
        def close(self):
            pass

    class FakeQueue:
        def enqueue(self, func, queued_run_id, **kwargs):
            jobs[kwargs["job_id"]] = (func, queued_run_id, kwargs)

    def fetch_existing_job(job_id, connection):
        if job_id not in jobs:
            raise NoSuchJobError(job_id)
        return jobs[job_id]

    monkeypatch.setattr(dispatcher, "SessionLocal", factory)
    monkeypatch.setattr(dispatcher, "get_redis_connection", FakeConnection)
    monkeypatch.setattr(dispatcher, "get_research_queue", lambda _: FakeQueue())
    monkeypatch.setattr(dispatcher, "Job", SimpleNamespace(fetch=fetch_existing_job))

    assert dispatcher.dispatch_pending_jobs() == 1
    assert f"research-{run_id}-0" in jobs
    with factory() as db:
        row = db.scalar(select(ResearchJobOutbox).where(ResearchJobOutbox.run_id == run_id))
        assert row.dispatched_at is not None
        assert row.dispatch_attempts == 0
    engine.dispose()


def test_dispatcher_leaves_outbox_pending_when_redis_is_unavailable(monkeypatch) -> None:
    from redis.exceptions import ConnectionError

    engine, factory, run_id = _database()

    class FakeConnection:
        def close(self):
            pass

    class FakeQueue:
        def enqueue(self, *args, **kwargs):
            raise ConnectionError("offline")

    def missing_job(*args, **kwargs):
        raise NoSuchJobError("missing")

    monkeypatch.setattr(dispatcher, "SessionLocal", factory)
    monkeypatch.setattr(dispatcher, "get_redis_connection", FakeConnection)
    monkeypatch.setattr(dispatcher, "get_research_queue", lambda _: FakeQueue())
    monkeypatch.setattr(dispatcher, "Job", SimpleNamespace(fetch=missing_job))

    assert dispatcher.dispatch_pending_jobs() == 0
    with factory() as db:
        row = db.scalar(select(ResearchJobOutbox).where(ResearchJobOutbox.run_id == run_id))
        assert row.dispatched_at is None
        assert row.dispatch_attempts == 1
        assert "Redis dispatch failed" in row.last_dispatch_error
    engine.dispose()



def test_dispatcher_recovers_expired_worker_lease_with_new_job_generation(monkeypatch) -> None:
    engine, factory, run_id = _database()
    jobs = {}

    class FakeConnection:
        def close(self):
            pass

    class FakeQueue:
        def enqueue(self, func, queued_run_id, **kwargs):
            jobs[kwargs["job_id"]] = (func, queued_run_id, kwargs)

    def fetch_existing_job(job_id, connection):
        if job_id not in jobs:
            raise NoSuchJobError(job_id)
        return jobs[job_id]

    with factory.begin() as db:
        run = db.get(ResearchRun, run_id)
        run.status = "running"
        run.execution_lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
        outbox = db.scalar(
            select(ResearchJobOutbox).where(ResearchJobOutbox.run_id == run_id)
        )
        outbox.dispatched_at = datetime.now(UTC)

    monkeypatch.setattr(dispatcher, "SessionLocal", factory)
    monkeypatch.setattr(dispatcher, "get_redis_connection", FakeConnection)
    monkeypatch.setattr(dispatcher, "get_research_queue", lambda _: FakeQueue())
    monkeypatch.setattr(dispatcher, "Job", SimpleNamespace(fetch=fetch_existing_job))

    assert dispatcher.dispatch_pending_jobs() == 1
    assert f"research-{run_id}-1" in jobs
    with factory() as db:
        run = db.get(ResearchRun, run_id)
        outbox = db.scalar(
            select(ResearchJobOutbox).where(ResearchJobOutbox.run_id == run_id)
        )
        assert run.status == "retrying"
        assert run.execution_lease_expires_at is None
        assert outbox.dispatch_generation == 1
        assert outbox.dispatched_at is not None
    engine.dispose()
