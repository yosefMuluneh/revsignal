from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.db.models import EvidenceRecord, ResearchRun, ResearchRunSource, Source
from app.research.normalization import canonicalize_url, extract_domain
from app.research.providers import SearchProvider, SearchProviderError
from app.research.queries import build_research_queries
from app.research.schemas import ResearchRequest


def execute_research(
    db: Session, request: ResearchRequest, provider: SearchProvider, settings: Settings
) -> ResearchRun:
    run = ResearchRun(
        company_name=request.company_name.strip(),
        domain=request.domain,
        objective=request.objective.strip(),
        status="running",
    )
    db.add(run)
    db.commit()
    try:
        queries = build_research_queries(
            run.company_name, run.domain, run.objective, settings.research_max_queries
        )
        has_results = False
        for query in queries:
            for position, result in enumerate(
                provider.search(query, settings.research_results_per_query), start=1
            ):
                has_results = True
                original_url = str(result.url)
                canonical_url = canonicalize_url(original_url)
                source = db.scalar(select(Source).where(Source.canonical_url == canonical_url))
                if source is None:
                    source = Source(
                        canonical_url=canonical_url,
                        url=original_url,
                        title=result.title,
                        snippet=result.snippet,
                        domain=extract_domain(original_url),
                        published_at=result.published_at,
                        provider=provider.name,
                        provider_metadata={"first_seen_query": query},
                    )
                    db.add(source)
                    db.flush()
                linked = db.scalar(
                    select(ResearchRunSource).where(
                        ResearchRunSource.run_id == run.id, ResearchRunSource.source_id == source.id
                    )
                )
                if linked is None:
                    db.add(
                        ResearchRunSource(
                            run_id=run.id,
                            source_id=source.id,
                            query=query,
                            position=result.position or position,
                        )
                    )
                if result.snippet:
                    duplicate = db.scalar(
                        select(EvidenceRecord).where(
                            EvidenceRecord.run_id == run.id,
                            EvidenceRecord.source_id == source.id,
                            EvidenceRecord.evidence_text == result.snippet,
                        )
                    )
                    if duplicate is None:
                        db.add(
                            EvidenceRecord(
                                run_id=run.id,
                                source_id=source.id,
                                evidence_text=result.snippet,
                                evidence_type="search_snippet",
                                extraction_method="provider_snippet",
                            )
                        )
        run.status = "completed" if has_results else "no_results"
        run.completed_at = datetime.now(UTC)
        db.commit()
    except SearchProviderError as exc:
        db.rollback()
        run = db.get(ResearchRun, run.id)
        run.status = "failed"
        run.error_message = str(exc)
        run.completed_at = datetime.now(UTC)
        db.commit()
    except Exception:
        db.rollback()
        run = db.get(ResearchRun, run.id)
        run.status = "failed"
        run.error_message = "Research failed due to an unexpected internal error."
        run.completed_at = datetime.now(UTC)
        db.commit()
        raise
    return db.scalar(
        select(ResearchRun)
        .where(ResearchRun.id == run.id)
        .options(
            selectinload(ResearchRun.sources).selectinload(ResearchRunSource.source),
            selectinload(ResearchRun.evidence),
        )
    )
