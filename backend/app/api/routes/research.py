from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.db.models import ResearchRun, ResearchRunSource
from app.db.session import get_db
from app.research.providers import SerperSearchProvider
from app.research.schemas import ResearchRequest, ResearchRunResponse
from app.research.service import execute_research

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
                    link.published_at
                    if link.published_at is not None
                    else link.source.published_at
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
    }


@router.post("", response_model=ResearchRunResponse, status_code=201)
def create_research_run(request: ResearchRequest, db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    run = execute_research(db, request, SerperSearchProvider(settings), settings)
    return to_response(run)


@router.get("/{run_id}", response_model=ResearchRunResponse)
def get_research_run(run_id: str, db: Session = Depends(get_db)) -> dict:
    run = db.scalar(
        select(ResearchRun)
        .where(ResearchRun.id == run_id)
        .options(
            selectinload(ResearchRun.sources).selectinload(ResearchRunSource.source),
            selectinload(ResearchRun.evidence),
        )
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Research run not found.")
    return to_response(run)
