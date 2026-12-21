from datetime import UTC, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings
from app.db.models import EvidenceRecord, ResearchRun, ResearchRunSource, SignalRecord, Source
from app.research.article_fetcher import ArticleFetchResult, fetch_article
from app.research.normalization import canonicalize_url, extract_domain
from app.research.providers import SearchProvider, SearchProviderError
from app.research.queries import build_research_queries
from app.research.ranking import score_search_result
from app.research.schemas import ResearchRequest, SourceResult
from app.research.signal_extractor import classify_source_authority, extract_signals


def _merge_source_records(
    db: Session,
    source: Source,
    existing: Source,
    current_link: ResearchRunSource,
) -> tuple[Source, ResearchRunSource]:
    """Consolidate duplicate sources without ORM parent-delete side effects.

    The source relationships have no delete cascade. Session.delete(source) would
    therefore NULL non-null child foreign keys. Repoint dependent rows with Core DML,
    detach objects whose composite keys change, and delete the obsolete source row.
    """
    db.flush()
    run_id = current_link.run_id
    old_source_id = source.id

    # A globally deduplicated source can have links from many historical runs.
    # Reconcile every one, not only the link created by the current research run.
    old_links = db.scalars(
        select(ResearchRunSource).where(ResearchRunSource.source_id == old_source_id)
    ).all()
    snapshot_fields = (
        "query",
        "position",
        "url",
        "title",
        "snippet",
        "published_at",
        "provider",
        "retrieved_at",
        "relevance_score",
    )
    extraction_fields = (
        "article_text",
        "extraction_status",
        "extraction_method",
        "extraction_error_code",
        "fetched_at",
    )

    for old_link in old_links:
        duplicate_link = db.scalar(
            select(ResearchRunSource).where(
                ResearchRunSource.run_id == old_link.run_id,
                ResearchRunSource.source_id == existing.id,
            )
        )
        if duplicate_link is not None:
            old_is_newer = old_link.retrieved_at >= duplicate_link.retrieved_at
            if old_is_newer:
                for field in snapshot_fields:
                    setattr(duplicate_link, field, getattr(old_link, field))

            # Never discard an extracted article in favor of a newer snippet-only
            # observation. Prefer the article text when only one side has it.
            copy_extraction = bool(old_link.article_text) and (
                not duplicate_link.article_text or old_is_newer
            )
            if copy_extraction or (
                old_is_newer and not duplicate_link.article_text
            ):
                for field in extraction_fields:
                    setattr(duplicate_link, field, getattr(old_link, field))
            db.flush()
            db.execute(
                delete(ResearchRunSource.__table__).where(
                    ResearchRunSource.run_id == old_link.run_id,
                    ResearchRunSource.source_id == old_source_id,
                )
            )
        else:
            # source_id is part of this table's composite primary key. A Core
            # UPDATE avoids retaining an ORM identity keyed by the old primary key.
            db.execute(
                update(ResearchRunSource.__table__)
                .where(
                    ResearchRunSource.run_id == old_link.run_id,
                    ResearchRunSource.source_id == old_source_id,
                )
                .values(source_id=existing.id)
            )
        db.expunge(old_link)

    old_signals = db.scalars(
        select(SignalRecord).where(SignalRecord.source_id == old_source_id)
    ).all()
    duplicate_signal_ids: list[str] = []
    for signal in old_signals:
        duplicate_signal_id = db.scalar(
            select(SignalRecord.id).where(
                SignalRecord.run_id == signal.run_id,
                SignalRecord.source_id == existing.id,
                SignalRecord.dedupe_key == signal.dedupe_key,
            )
        )
        if duplicate_signal_id is not None:
            duplicate_signal_ids.append(signal.id)

    if duplicate_signal_ids:
        db.execute(
            delete(SignalRecord.__table__).where(
                SignalRecord.id.in_(duplicate_signal_ids)
            )
        )

    db.execute(
        update(EvidenceRecord.__table__)
        .where(EvidenceRecord.source_id == old_source_id)
        .values(source_id=existing.id)
    )
    signal_update = update(SignalRecord.__table__).where(
        SignalRecord.source_id == old_source_id
    )
    if duplicate_signal_ids:
        signal_update = signal_update.where(
            SignalRecord.id.not_in(duplicate_signal_ids)
        )
    db.execute(signal_update.values(source_id=existing.id))

    # Core DELETE bypasses ORM relationship synchronization and its implicit SET NULL.
    db.expunge(source)
    db.execute(delete(Source.__table__).where(Source.id == old_source_id))
    db.expire_all()

    merged_link = db.get(ResearchRunSource, (run_id, existing.id))
    if merged_link is None:
        raise RuntimeError("Canonical source merge did not preserve its run link.")
    return existing, merged_link

def _extract_run_signals(db: Session, run: ResearchRun) -> None:
    evidence_records = db.scalars(
        select(EvidenceRecord).where(EvidenceRecord.run_id == run.id)
    ).all()
    # Prefer full article evidence when a sentence also appears in a short search snippet.
    evidence_records.sort(key=lambda item: item.evidence_type != "article_text")
    seen_claims: set[tuple[str, str]] = set()

    for evidence in evidence_records:
        authority = classify_source_authority(run.domain, evidence.source.domain)
        for extracted in extract_signals(evidence.evidence_text, evidence.evidence_type):
            dedupe_identity = (evidence.source_id, extracted.dedupe_key)
            if dedupe_identity in seen_claims:
                continue
            seen_claims.add(dedupe_identity)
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
                score = score_search_result(
                    result, run.company_name, run.objective, company_domain=run.domain
                )
                if score is None:
                    continue
                canonical_url = canonicalize_url(str(result.url))
                candidate = (query, result.position or position, result, score)
                previous = candidates.get(canonical_url)
                if previous is None or score > previous[3]:
                    candidates[canonical_url] = candidate

        retrieved_at = datetime.now(UTC)
        ranked_candidates = sorted(
            candidates.items(), key=lambda item: item[1][3], reverse=True
        )
        for source_index, (canonical_url, (query, position, result, score)) in enumerate(
            ranked_candidates, start=1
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
                    # A page parser or transport failure must not fail the research run.
                    extracted = ArticleFetchResult(
                        status="failed",
                        article_text=None,
                        extraction_method=None,
                        fetched_at=datetime.now(UTC),
                        error_code="unexpected_extraction_error",
                    )
                # Trust only destinations reached by the SSRF-guarded redirect loop.
                final_url = extracted.final_url
                if final_url:
                    final_domain = extract_domain(final_url)
                    if final_domain and not (
                        final_domain.lower() == "google.com"
                        or final_domain.lower().endswith(".google.com")
                    ):
                        link.url = final_url
                        source.url = final_url
                        source.domain = final_domain
                        resolved_canonical = canonicalize_url(final_url)
                        existing = db.scalar(
                            select(Source).where(
                                Source.canonical_url == resolved_canonical,
                                Source.id != source.id,
                            )
                        )
                        if existing is None:
                            source.canonical_url = resolved_canonical
                        else:
                            source, link = _merge_source_records(
                                db, source, existing, link
                            )
                            source.url = final_url
                            source.domain = final_domain
                            source.title = result.title or source.title
                            source.snippet = result.snippet or source.snippet
                            source.published_at = result.published_at or source.published_at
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
            selectinload(ResearchRun.evidence).selectinload(EvidenceRecord.source),
            selectinload(ResearchRun.signals),
        )
    )
