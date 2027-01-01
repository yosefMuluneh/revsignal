from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.db.models import (
    EvidenceRecord,
    ResearchJobOutbox,
    ResearchRun,
    ResearchRunSource,
    SignalRecord,
    Source,
)
from app.research.article_fetcher import ArticleFetchResult, fetch_article
from app.research.events import append_research_event
from app.research.normalization import canonicalize_url, extract_domain
from app.research.graph import ResearchExecutionBudget, ResearchGraphEvent, build_research_graph
from app.research.providers import SearchProvider, SearchProviderError
from app.research.ranking import score_search_result
from app.research.schemas import ResearchRequest, SourceResult
from app.research.signal_extractor import classify_source_authority, extract_signals


def _extract_run_signals(db: Session, run: ResearchRun) -> None:
    evidence_records = db.scalars(
        select(EvidenceRecord)
        .where(EvidenceRecord.run_id == run.id)
        .options(selectinload(EvidenceRecord.source))
    ).all()
    evidence_records.sort(key=lambda item: item.evidence_type != "article_text")
    seen_claims: set[tuple[str, str]] = set()
    for evidence in evidence_records:
        authority = classify_source_authority(run.domain, evidence.source.domain)
        for extracted in extract_signals(evidence.evidence_text, evidence.evidence_type):
            identity = (evidence.source_id, extracted.dedupe_key)
            if identity in seen_claims:
                continue
            seen_claims.add(identity)
            db.add(
                SignalRecord(
                    run_id=run.id,
                    source_id=evidence.source_id,
                    evidence_id=evidence.id,
                    category=extracted.category,
                    polarity=extracted.polarity,
                    claim_text=extracted.claim_text,
                    evidence_quote=extracted.evidence_quote,
                    evidence_start=extracted.evidence_start,
                    evidence_end=extracted.evidence_end,
                    confidence=extracted.confidence,
                    source_authority=authority,
                    extraction_method="rule_based_v1",
                    dedupe_key=extracted.dedupe_key,
                )
            )


def _load_run(db: Session, run_id: str) -> ResearchRun:
    run = db.scalar(
        select(ResearchRun)
        .where(ResearchRun.id == run_id)
        .options(
            selectinload(ResearchRun.sources).selectinload(ResearchRunSource.source),
            selectinload(ResearchRun.evidence).selectinload(EvidenceRecord.source),
            selectinload(ResearchRun.signals),
        )
    )
    if run is None:
        raise RuntimeError("Research run disappeared during execution.")
    return run


def create_pending_research_run(db: Session, request: ResearchRequest) -> ResearchRun:
    """Persist run and its outbox record atomically; Redis is deliberately not touched here."""
    run = ResearchRun(
        company_name=request.company_name.strip(),
        domain=request.domain,
        objective=request.objective.strip(),
        status="pending",
    )
    db.add(run)
    db.flush()
    db.add(ResearchJobOutbox(run_id=run.id))
    append_research_event(db, run.id, "queued", "Research run accepted and queued.")
    db.commit()
    db.refresh(run)
    return run


def execute_research_for_run(
    db: Session,
    run_id: str,
    provider: SearchProvider,
    settings: Settings,
    *,
    retryable: bool = False,
) -> ResearchRun:
    run = db.get(ResearchRun, run_id)
    if run is None:
        raise RuntimeError("Research run does not exist.")
    if run.status != "running":
        raise RuntimeError(f"Research run must be claimed before execution (status={run.status}).")

    graph_events: list[ResearchGraphEvent] = []
    try:
        budget = ResearchExecutionBudget(
            max_queries=settings.research_max_queries,
            results_per_query=settings.research_results_per_query,
            max_parallel_queries=settings.research_max_parallel_queries,
            max_total_candidates=settings.research_max_total_candidates,
        )
        graph_result = build_research_graph(provider, budget).invoke(
            {
                "company_name": run.company_name,
                "domain": run.domain,
                "objective": run.objective,
                "budget": budget,
            },
            config={"recursion_limit": 8},
        )
        queries = graph_result["queries"]
        successful_queries = graph_result["successful_queries"]
        failed_queries = graph_result["failed_queries"]
        graph_events = graph_result.get("execution_events", [])

        candidates: dict[str, tuple[str, int, SourceResult, float]] = {}
        for item in graph_result["candidates"]:
            query = item["query"]
            position = item["position"]
            result = item["result"]
            score = score_search_result(
                result, run.company_name, run.objective, company_domain=run.domain
            )
            if score is None:
                continue
            try:
                canonical_url = canonicalize_url(str(result.url))
            except ValueError:
                continue
            if not canonical_url or not extract_domain(canonical_url):
                continue
            candidate = (query, position, result, score)
            previous = candidates.get(canonical_url)
            if previous is None or score > previous[3]:
                candidates[canonical_url] = candidate

        if successful_queries == 0:
            raise SearchProviderError("All configured search queries failed.")

        retrieved_at = datetime.now(UTC)
        ranked = sorted(candidates.items(), key=lambda item: item[1][3], reverse=True)
        for source_index, (canonical_url, (query, position, result, score)) in enumerate(
            ranked, start=1
        ):
            original_url = str(result.url)
            source = db.scalar(select(Source).where(Source.canonical_url == canonical_url))
            if source is None:
                candidate_source = Source(
                    canonical_url=canonical_url,
                    url=original_url,
                    title=result.title,
                    snippet=result.snippet,
                    domain=extract_domain(original_url),
                    published_at=result.published_at,
                    provider=provider.name,
                    provider_metadata={},
                )
                try:
                    with db.begin_nested():
                        db.add(candidate_source)
                        db.flush()
                    source = candidate_source
                except IntegrityError:
                    source = db.scalar(select(Source).where(Source.canonical_url == canonical_url))
                    if source is None:
                        raise

            link = ResearchRunSource(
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
            db.add(link)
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

            if (
                settings.research_article_fetch_enabled
                and source_index <= settings.research_article_max_sources
            ):
                try:
                    extracted = fetch_article(
                        original_url,
                        timeout_seconds=settings.research_article_fetch_timeout_seconds,
                        max_bytes=settings.research_article_max_response_bytes,
                        max_redirects=settings.research_article_max_redirects,
                    )
                except Exception:
                    extracted = ArticleFetchResult(
                        status="failed",
                        article_text=None,
                        extraction_method=None,
                        fetched_at=datetime.now(UTC),
                        error_code="unexpected_extraction_error",
                    )
                link.extraction_status = extracted.status
                link.extraction_method = extracted.extraction_method
                link.extraction_error_code = extracted.error_code
                link.fetched_at = extracted.fetched_at
                link.article_text = extracted.article_text
                if extracted.article_text:
                    db.add(
                        EvidenceRecord(
                            run_id=run.id,
                            source_id=source.id,
                            evidence_text=extracted.article_text,
                            query=query,
                            evidence_type="article_text",
                            extraction_method=extracted.extraction_method or "unknown",
                        )
                    )
            elif settings.research_article_fetch_enabled:
                link.extraction_status = "skipped_limit"

        db.flush()
        _extract_run_signals(db, run)
        run.status = (
            "partial"
            if failed_queries and candidates
            else "retrying"
            if failed_queries and not candidates and retryable
            else "failed"
            if failed_queries and not candidates
            else "completed"
            if candidates
            else "no_results"
        )
        if failed_queries:
            run.error_message = (
                f"{failed_queries} of {len(queries)} search queries failed; "
                "results may be incomplete."
            )
        run.completed_at = None if run.status == "retrying" else datetime.now(UTC)
        run.execution_lease_expires_at = None
        for graph_event in graph_events:
            append_research_event(
                db,
                run.id,
                graph_event["event_type"],
                graph_event["message"],
                graph_event["payload"],
            )
        append_research_event(
            db,
            run.id,
            run.status,
            f"Research run {run.status.replace('_', ' ')}.",
            {
                "source_count": len(run.sources),
                "evidence_count": len(run.evidence),
                "signal_count": len(run.signals),
            },
        )
        db.commit()
    except SearchProviderError as exc:
        db.rollback()
        run = db.get(ResearchRun, run_id)
        run.status = "retrying" if retryable else "failed"
        run.error_message = (
            "Search provider attempt failed; retry scheduled." if retryable else str(exc)[:240]
        )
        run.completed_at = None if retryable else datetime.now(UTC)
        run.execution_lease_expires_at = None
        for graph_event in graph_events:
            append_research_event(
                db,
                run.id,
                graph_event["event_type"],
                graph_event["message"],
                graph_event["payload"],
            )
        append_research_event(
            db, run.id, run.status, run.error_message or "Research attempt failed."
        )
        db.commit()
    except Exception:
        db.rollback()
        run = db.get(ResearchRun, run_id)
        run.status = "retrying" if retryable else "failed"
        run.error_message = (
            "Research attempt failed; retry scheduled."
            if retryable
            else ("Research failed due to an unexpected internal error.")
        )
        run.completed_at = None if retryable else datetime.now(UTC)
        run.execution_lease_expires_at = None
        for graph_event in graph_events:
            append_research_event(
                db,
                run.id,
                graph_event["event_type"],
                graph_event["message"],
                graph_event["payload"],
            )
        append_research_event(
            db, run.id, "graph_failed", run.error_message or "Research graph failed."
        )
        append_research_event(
            db, run.id, run.status, run.error_message or "Research attempt failed."
        )
        db.commit()
        raise
    return _load_run(db, run_id)


def execute_research(
    db: Session, request: ResearchRequest, provider: SearchProvider, settings: Settings
) -> ResearchRun:
    """Synchronous service retained for deterministic service-level tests and internal callers."""
    run = ResearchRun(
        company_name=request.company_name.strip(),
        domain=request.domain,
        objective=request.objective.strip(),
        status="running",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return execute_research_for_run(db, run.id, provider, settings)
