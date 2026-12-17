from datetime import UTC, date, datetime, timedelta


def requests_recent_information(objective: str) -> bool:
    normalized = " ".join(objective.lower().split())
    recency_phrases = (
        "recent",
        "latest",
        "current",
        "last year",
        "last 12 months",
        "this year",
    )
    return any(phrase in normalized for phrase in recency_phrases)


def build_research_queries(
    company_name: str,
    domain: str | None,
    objective: str,
    limit: int = 4,
    today: date | None = None,
) -> list[str]:
    company = f'"{company_name}"'
    objective_query = objective.strip()
    if requests_recent_information(objective_query):
        reference_date = today or datetime.now(UTC).date()
        date_floor = reference_date - timedelta(days=365)
        objective_query = f"{objective_query} after:{date_floor.isoformat()}"

    candidates = []
    if domain:
        candidates.append(f"site:{domain} {company} {objective_query}")

    # Every query carries the date constraint. Otherwise broad query variants
    # can reintroduce stale results after the first query was date constrained.
    candidates.extend(
        [
            f"{company} {objective_query}",
            f'{company} ("product launch" OR "new product" OR expansion OR partnership) {objective_query}',
            f'{company} (news OR announcements OR customers OR markets) {objective_query}',
        ]
    )
    return list(dict.fromkeys(candidates))[: max(1, min(limit, 4))]
