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
                "url": link.source.url,
                "canonical_url": link.source.canonical_url,
                "title": link.source.title,
                "snippet": link.source.snippet,
                "domain": link.source.domain,
                "published_at": link.source.published_at,
                "retrieved_at": link.source.retrieved_at,
                "provider": link.source.provider,
            }
            for link in run.sources
        ],
        "evidence": [
            {
                "id": item.id,
                "evidence_text": item.evidence_text,
                "evidence_type": item.evidence_type,
                "extraction_method": item.extraction_method,
                "source_id": item.source_id,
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
