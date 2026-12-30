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
    recency = ""
    if requests_recent_information(objective):
        reference_date = today or datetime.now(UTC).date()
        date_floor = reference_date - timedelta(days=365)
        recency = f" after:{date_floor.isoformat()}"

    objective_terms = objective.strip()
    queries = [
        f'{company} ("launches" OR "announces" OR "available") {objective_terms}{recency}',
        f"{company} (investment OR expansion OR capacity OR datacenter) {objective_terms}{recency}",
        f"{company} (partnership OR customer OR contract OR deployment) {objective_terms}{recency}",
    ]
    if domain:
        queries.insert(
            0,
            f'site:{domain} {company} (launch OR expansion OR investment OR partnership) '
            f'{objective_terms}{recency}',
        )
    return list(dict.fromkeys(queries))[: max(1, min(limit, 4))]
