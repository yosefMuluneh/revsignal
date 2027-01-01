from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, or_, select, update

from app.core.config import get_settings
from app.db.models import ResearchRun
from app.db.session import SessionLocal
from app.research.events import append_research_event
from app.research.providers import SerperSearchProvider
from app.research.service import execute_research_for_run


def execute_research_job(run_id: str) -> None:
    """RQ entrypoint. The database status transition is the idempotency gate."""
    settings = get_settings()
    now = datetime.now(UTC)
    lease_expires_at = now + timedelta(seconds=settings.research_job_timeout_seconds + 60)
    with SessionLocal() as db:
        claimed_id = db.scalar(
            update(ResearchRun)
            .where(
                ResearchRun.id == run_id,
                or_(
                    ResearchRun.status.in_({"pending", "retrying"}),
                    and_(
                        ResearchRun.status == "running",
                        ResearchRun.execution_lease_expires_at <= now,
                    ),
                ),
            )
            .values(
                status="running",
                error_message=None,
                completed_at=None,
                execution_lease_expires_at=lease_expires_at,
            )
            .returning(ResearchRun.id)
        )
        if claimed_id is not None:
            append_research_event(db, run_id, "claimed", "Research worker claimed the run.")
        db.commit()
        if claimed_id is None:
            current = db.scalar(select(ResearchRun.status).where(ResearchRun.id == run_id))
            if current in {"running", "retrying", "completed", "partial", "no_results"}:
                return
            if current is None:
                raise RuntimeError("Queued research run no longer exists.")
            raise RuntimeError(f"Research run cannot be claimed from state: {current}")

        run = execute_research_for_run(
            db, run_id, SerperSearchProvider(settings), settings, retryable=True
        )
        if run.status == "retrying":
            raise RuntimeError("Research attempt failed; the queue will retry this run.")


def mark_research_job_failed(job, connection, exc_type, exc_value, traceback) -> None:
    """RQ terminal failure callback, called after its configured retries are exhausted."""
    del connection, exc_type, traceback, exc_value
    run_id = getattr(job, "args", (None,))[0]
    if not run_id:
        return
    with SessionLocal() as db:
        run = db.get(ResearchRun, run_id)
        if run is not None and run.status in {"pending", "running", "retrying"}:
            run.status = "failed"
            run.error_message = "Research worker exhausted its retry attempts."
            run.completed_at = datetime.now(UTC)
            run.execution_lease_expires_at = None
            append_research_event(
                db, run_id, "failed", "Research worker exhausted its retry attempts."
            )
            db.commit()
