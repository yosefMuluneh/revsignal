import logging
import time
from datetime import UTC, datetime

from redis.exceptions import RedisError
from rq.exceptions import NoSuchJobError
from rq.job import Job
from sqlalchemy import or_, select

from app.core.config import get_settings
from app.db.models import ResearchJobOutbox, ResearchRun
from app.db.session import SessionLocal
from app.research.events import append_research_event
from app.workers.jobs import execute_research_job, mark_research_job_failed
from app.workers.queue import get_redis_connection, get_research_queue, research_retry_policy

logger = logging.getLogger(__name__)


def dispatch_pending_jobs(batch_size: int = 50) -> int:
    """Publish committed jobs and recover runs whose bounded worker lease expired."""
    dispatched = 0
    connection = get_redis_connection()
    queue = get_research_queue(connection)
    try:
        with SessionLocal.begin() as db:
            now = datetime.now(UTC)
            stale_runs = db.scalars(
                select(ResearchRun)
                .join(ResearchJobOutbox, ResearchJobOutbox.run_id == ResearchRun.id)
                .where(
                    ResearchRun.status == "running",
                    or_(
                        ResearchRun.execution_lease_expires_at.is_(None),
                        ResearchRun.execution_lease_expires_at <= now,
                    ),
                )
                .order_by(ResearchRun.started_at, ResearchRun.id)
                .limit(batch_size)
                .with_for_update(skip_locked=True)
            ).all()
            for stale_run in stale_runs:
                outbox = db.scalar(
                    select(ResearchJobOutbox)
                    .where(ResearchJobOutbox.run_id == stale_run.id)
                    .with_for_update()
                )
                if outbox is None:
                    continue
                stale_run.status = "retrying"
                stale_run.execution_lease_expires_at = None
                outbox.dispatched_at = None
                outbox.dispatch_generation += 1
                outbox.last_dispatch_error = "Previous worker lease expired; recovery scheduled."
                append_research_event(
                    db,
                    stale_run.id,
                    "recovered",
                    "Expired worker lease recovered; retry scheduled.",
                    {"dispatch_generation": outbox.dispatch_generation},
                )
                logger.warning(
                    "Recovered expired research lease for run %s (generation %s)",
                    stale_run.id,
                    outbox.dispatch_generation,
                )

            rows = db.scalars(
                select(ResearchJobOutbox)
                .where(ResearchJobOutbox.dispatched_at.is_(None))
                .order_by(ResearchJobOutbox.created_at, ResearchJobOutbox.id)
                .limit(batch_size)
                .with_for_update(skip_locked=True)
            ).all()
            for row in rows:
                job_id = f"research-{row.run_id}-{row.dispatch_generation}"
                try:
                    try:
                        Job.fetch(job_id, connection=connection)
                    except NoSuchJobError:
                        queue.enqueue(
                            execute_research_job,
                            row.run_id,
                            job_id=job_id,
                            retry=research_retry_policy(),
                            on_failure=mark_research_job_failed,
                            result_ttl=86400,
                            failure_ttl=86400,
                        )
                    row.dispatched_at = datetime.now(UTC)
                    row.last_dispatch_error = None
                    append_research_event(
                        db,
                        row.run_id,
                        "dispatched",
                        "Research job dispatched to the worker queue.",
                        {"dispatch_generation": row.dispatch_generation},
                    )
                    dispatched += 1
                except RedisError as exc:
                    row.dispatch_attempts += 1
                    row.last_dispatch_error = f"Redis dispatch failed ({type(exc).__name__})."
                    logger.warning("Could not dispatch research run %s", row.run_id)
    finally:
        connection.close()
    return dispatched


def run_dispatcher_forever(poll_interval_seconds: float = 2.0) -> None:
    while True:
        try:
            dispatch_pending_jobs()
        except Exception:
            logger.exception("Research outbox dispatch cycle failed")
        time.sleep(poll_interval_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=get_settings().log_level)
    run_dispatcher_forever()
