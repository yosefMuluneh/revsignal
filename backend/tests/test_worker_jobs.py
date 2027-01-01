from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models import ResearchRun
from app.workers import jobs


def test_worker_retries_keep_run_non_terminal_until_exhausted(monkeypatch) -> None:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory.begin() as db:
        run = ResearchRun(
            company_name="Example Inc",
            domain="example.com",
            objective="recent product launches",
            status="pending",
        )
        db.add(run)
        db.flush()
        run_id = run.id

    def retryable_attempt(db, requested_run_id, provider, settings, *, retryable):
        assert requested_run_id == run_id
        assert retryable is True
        current = db.get(ResearchRun, run_id)
        current.status = "retrying"
        current.error_message = "Research attempt failed; retry scheduled."
        current.completed_at = None
        current.execution_lease_expires_at = None
        db.commit()
        return SimpleNamespace(status="retrying")

    monkeypatch.setattr(jobs, "SessionLocal", factory)
    monkeypatch.setattr(
        jobs, "get_settings", lambda: SimpleNamespace(research_job_timeout_seconds=900)
    )
    monkeypatch.setattr(jobs, "SerperSearchProvider", lambda settings: object())
    monkeypatch.setattr(jobs, "execute_research_for_run", retryable_attempt)

    with pytest.raises(RuntimeError, match="queue will retry"):
        jobs.execute_research_job(run_id)
    with factory() as db:
        first_attempt = db.get(ResearchRun, run_id)
        assert first_attempt.status == "retrying"
        assert first_attempt.completed_at is None
        assert first_attempt.execution_lease_expires_at is None

    with pytest.raises(RuntimeError, match="queue will retry"):
        jobs.execute_research_job(run_id)
    with factory() as db:
        second_attempt = db.get(ResearchRun, run_id)
        assert second_attempt.status == "retrying"
        assert second_attempt.completed_at is None

    jobs.mark_research_job_failed(SimpleNamespace(args=(run_id,)), None, None, None, None)
    with factory() as db:
        terminal_run = db.scalar(select(ResearchRun).where(ResearchRun.id == run_id))
        assert terminal_run.status == "failed"
        assert terminal_run.completed_at is not None
        assert terminal_run.error_message == "Research worker exhausted its retry attempts."

    engine.dispose()


def test_worker_can_claim_a_run_after_its_execution_lease_expires(monkeypatch) -> None:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    with factory.begin() as db:
        run = ResearchRun(
            company_name="Example Inc",
            domain="example.com",
            objective="recent product launches",
            status="running",
            execution_lease_expires_at=datetime.now(UTC) - timedelta(seconds=1),
        )
        db.add(run)
        db.flush()
        run_id = run.id

    def complete_attempt(db, requested_run_id, provider, settings, *, retryable):
        assert requested_run_id == run_id
        assert retryable is True
        current = db.get(ResearchRun, run_id)
        assert current.status == "running"
        lease = current.execution_lease_expires_at
        assert lease is not None
        if lease.tzinfo is None:
            lease = lease.replace(tzinfo=UTC)
        assert lease > datetime.now(UTC)
        current.status = "completed"
        current.completed_at = datetime.now(UTC)
        current.execution_lease_expires_at = None
        db.commit()
        return SimpleNamespace(status="completed")

    monkeypatch.setattr(jobs, "SessionLocal", factory)
    monkeypatch.setattr(
        jobs, "get_settings", lambda: SimpleNamespace(research_job_timeout_seconds=900)
    )
    monkeypatch.setattr(jobs, "SerperSearchProvider", lambda settings: object())
    monkeypatch.setattr(jobs, "execute_research_for_run", complete_attempt)

    jobs.execute_research_job(run_id)

    with factory() as db:
        recovered = db.get(ResearchRun, run_id)
        assert recovered.status == "completed"
        assert recovered.execution_lease_expires_at is None
    engine.dispose()
