from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import ResearchExecutionEvent


def append_research_event(
    db: Session,
    run_id: str,
    event_type: str,
    message: str,
    payload: dict[str, Any] | None = None,
) -> ResearchExecutionEvent:
    """Add a safe, append-only lifecycle event to the caller's transaction."""
    event = ResearchExecutionEvent(
        run_id=run_id,
        event_type=event_type,
        message=message[:240],
        payload=payload or {},
        created_at=datetime.now(UTC),
    )
    db.add(event)
    return event
