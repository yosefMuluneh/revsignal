from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.db.models import EvidenceRecord, ResearchRun, ResearchRunSource, Source
from app.research.normalization import canonicalize_url, extract_domain
from app.research.providers import SearchProvider, SearchProviderError
from app.research.queries import build_research_queries
from app.research.ranking import score_search_result
from app.research.schemas import ResearchRequest, SourceResult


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
        candidates: dict[str, tuple[str, int, SourceResult, float]] = {}
        for query in queries:
            for position, result in enumerate(
                provider.search(query, settings.research_results_per_query), start=1
            ):
                score = score_search_result(\n                    result, run.company_name, run.objective, company_domain=run.domain\n                )
                if score is None:
                    continue
                canonical_url = canonicalize_url(str(result.url))
                candidate = (query, result.position or position, result, score)
                previous = candidates.get(canonical_url)
                if previous is None or score > previous[3]:
                    candidates[canonical_url] = candidate

        retrieved_at = datetime.now(UTC)
        for canonical_url, (query, position, result, score) in sorted(
            candidates.items(), key=lambda item: item[1][3], reverse=True
        ):
            original_url = str(result.url)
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

            db.add(
                ResearchRunSource(
                    run_id=run.id,
                    source_id=source.id,
                    query=query,
                    position=position,
                    url=original_url,
                    title=result.title,
                    snippet=result.snippet,
                    published_at=result.published_at,
                    provider=provider.name,
                    retrieved_at=retrieved_at,
                    relevance_score=score,
                )
            )
            if result.snippet:
                db.add(
                    EvidenceRecord(
                        run_id=run.id,
                        source_id=source.id,
                        evidence_text=result.snippet,
                        query=query,
                        evidence_type="search_snippet",
                        extraction_method="provider_snippet",
                    )
                )

        run.status = "completed" if candidates else "no_results"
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
