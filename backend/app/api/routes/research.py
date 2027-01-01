import json
import time

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    EvidenceRecord,
    ResearchExecutionEvent,
    ResearchRun,
    ResearchRunSource,
    SignalRecord,
)
from app.db.session import SessionLocal, get_db
from app.research.schemas import (
    ResearchRequest,
    ResearchRunPageResponse,
    ResearchRunResponse,
    ResearchRunStatus,
    ResearchRunSummaryResponse,
)
from app.research.service import create_pending_research_run

router = APIRouter(prefix="/api/v1/research-runs", tags=["research"])


def to_response(run: ResearchRun) -> dict:
    ordered_links = sorted(run.sources, key=lambda link: link.relevance_score, reverse=True)
    return {
        "id": run.id,
        "company_name": run.company_name,
        "domain": run.domain,
        "objective": run.objective,
        "status": run.status,
        "error_message": run.error_message,
        "started_at": run.started_at,
        "completed_at": run.completed_at,
        "sources": [
            {
                "id": link.source.id,
                "url": link.url or link.source.url,
                "canonical_url": link.source.canonical_url,
                "title": link.title if link.title is not None else link.source.title,
                "snippet": link.snippet if link.snippet is not None else link.source.snippet,
                "domain": link.source.domain,
                "published_at": (
                    link.published_at if link.published_at is not None else link.source.published_at
                ),
                "retrieved_at": link.retrieved_at,
                "provider": link.provider or link.source.provider,
                "query": link.query,
                "position": link.position,
                "relevance_score": link.relevance_score,
                "extraction_status": link.extraction_status,
                "extraction_method": link.extraction_method,
                "extraction_error_code": link.extraction_error_code,
                "fetched_at": link.fetched_at,
            }
            for link in ordered_links
        ],
        "evidence": [
            {
                "id": item.id,
                "evidence_text": item.evidence_text,
                "evidence_type": item.evidence_type,
                "extraction_method": item.extraction_method,
                "source_id": item.source_id,
                "query": item.query,
            }
            for item in run.evidence
        ],
        "signals": [
            {
                "id": signal.id,
                "source_id": signal.source_id,
                "evidence_id": signal.evidence_id,
                "category": signal.category,
                "polarity": signal.polarity,
                "claim_text": signal.claim_text,
                "evidence_quote": signal.evidence_quote,
                "evidence_start": signal.evidence_start,
                "evidence_end": signal.evidence_end,
                "confidence": signal.confidence,
                "source_authority": signal.source_authority,
                "extraction_method": signal.extraction_method,
            }
            for signal in run.signals
        ],
    }


def _run_query():
    return select(ResearchRun).options(
        selectinload(ResearchRun.sources).selectinload(ResearchRunSource.source),
        selectinload(ResearchRun.evidence),
        selectinload(ResearchRun.signals),
    )


@router.post("", response_model=ResearchRunSummaryResponse, status_code=202)
def create_research_run(
    request: ResearchRequest, response: Response, db: Session = Depends(get_db)
) -> dict:
    run = create_pending_research_run(db, request)
    response.headers["Location"] = f"/api/v1/research-runs/{run.id}"
    response.headers["Retry-After"] = "2"
    return {
        "id": run.id,
        "company_name": run.company_name,
        "domain": run.domain,
        "objective": run.objective,
        "status": run.status,
        "error_message": run.error_message,
        "started_at": run.started_at,
        "completed_at": run.completed_at,
        "source_count": 0,
        "evidence_count": 0,
        "signal_count": 0,
    }


@router.get("/summary", response_model=ResearchRunPageResponse)
def list_research_run_summaries(
    status: ResearchRunStatus | None = None,
    company_name: str | None = Query(default=None, min_length=2, max_length=200),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict:
    filters = []
    if status is not None:
        filters.append(ResearchRun.status == status)
    if company_name is not None:
        normalized_company_name = company_name.strip()
        if not normalized_company_name:
            raise HTTPException(status_code=422, detail="Company name filter must not be blank.")
        filters.append(ResearchRun.company_name.ilike(normalized_company_name))
    source_count = (
        select(func.count(ResearchRunSource.source_id))
        .where(ResearchRunSource.run_id == ResearchRun.id)
        .correlate(ResearchRun)
        .scalar_subquery()
    )
    evidence_count = (
        select(func.count(EvidenceRecord.id))
        .where(EvidenceRecord.run_id == ResearchRun.id)
        .correlate(ResearchRun)
        .scalar_subquery()
    )
    signal_count = (
        select(func.count(SignalRecord.id))
        .where(SignalRecord.run_id == ResearchRun.id)
        .correlate(ResearchRun)
        .scalar_subquery()
    )
    statement = (
        select(ResearchRun, source_count, evidence_count, signal_count)
        .where(*filters)
        .order_by(ResearchRun.started_at.desc(), ResearchRun.id.desc())
        .limit(limit)
        .offset(offset)
    )
    total = db.scalar(select(func.count(ResearchRun.id)).where(*filters)) or 0
    rows = db.execute(statement).all()
    items = [
        {
            "id": run.id,
            "company_name": run.company_name,
            "domain": run.domain,
            "objective": run.objective,
            "status": run.status,
            "error_message": run.error_message,
            "started_at": run.started_at,
            "completed_at": run.completed_at,
            "source_count": sources,
            "evidence_count": evidence,
            "signal_count": signals,
        }
        for run, sources, evidence, signals in rows
    ]
    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + len(items) < total,
    }


@router.get("", response_model=list[ResearchRunResponse])
def list_research_runs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[dict]:
    runs = db.scalars(
        _run_query()
        .order_by(ResearchRun.started_at.desc(), ResearchRun.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [to_response(run) for run in runs]


@router.get("/{run_id}", response_model=ResearchRunResponse)
def get_research_run(run_id: str, db: Session = Depends(get_db)) -> dict:
    run = db.scalar(_run_query().where(ResearchRun.id == run_id))
    if run is None:
        raise HTTPException(status_code=404, detail="Research run not found.")
    return to_response(run)


@router.get("/{run_id}/events")
def stream_research_run_events(
    run_id: str,
    after_id: int = Query(default=0, ge=0),
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
) -> StreamingResponse:
    """Replay persisted lifecycle events, then stream newly committed events."""
    # Validate with a short-lived session; do not pin a DB connection for the
    # lifetime of the streaming response.
    with SessionLocal() as db:
        if db.get(ResearchRun, run_id) is None:
            raise HTTPException(status_code=404, detail="Research run not found.")
    cursor = after_id
    if last_event_id is not None:
        try:
            parsed_last_event_id = int(last_event_id)
            if parsed_last_event_id < 0:
                raise ValueError
            cursor = max(cursor, parsed_last_event_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=400, detail="Last-Event-ID must be an integer."
            ) from exc
        if cursor < 0:
            raise HTTPException(status_code=400, detail="Last-Event-ID must be non-negative.")

    def event_stream():
        nonlocal cursor
        last_heartbeat = time.monotonic()
        terminal_statuses = {"completed", "partial", "no_results", "failed"}
        while True:
            with SessionLocal() as stream_db:
                run = stream_db.get(ResearchRun, run_id)
                if run is None:
                    return
                status = run.status
                events = stream_db.scalars(
                    select(ResearchExecutionEvent)
                    .where(
                        ResearchExecutionEvent.run_id == run_id,
                        ResearchExecutionEvent.id > cursor,
                    )
                    .order_by(ResearchExecutionEvent.id)
                    .limit(100)
                ).all()
                serialized = [
                    {
                        "id": event.id,
                        "type": event.event_type,
                        "message": event.message,
                        "payload": event.payload,
                        "created_at": event.created_at.isoformat(),
                    }
                    for event in events
                ]
            if serialized:
                for event in serialized:
                    cursor = event["id"]
                    yield (
                        f"id: {cursor}\n"
                        f"event: {event['type']}\n"
                        f"data: {json.dumps(event, separators=(',', ':'))}\n\n"
                    )
                last_heartbeat = time.monotonic()
            elif status in terminal_statuses:
                return
            elif time.monotonic() - last_heartbeat >= 15:
                yield ": keep-alive\n\n"
                last_heartbeat = time.monotonic()
            time.sleep(1)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
