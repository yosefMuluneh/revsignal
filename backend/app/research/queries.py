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
    """Build natural-language searches without Google operators.

    Serper has reported that Google search operators such as `site:` can cause
    most results beyond the first few to be returned as opaque google.com/goto
    URLs. We use domain/company terms as ordinary text and enforce ownership,
    recency, and relevance in the ranking layer instead.
    """
    recency = ""
    if requests_recent_information(objective):
        reference_date = today or datetime.now(UTC).date()
        date_floor = reference_date - timedelta(days=365)
        recency = f" since {date_floor.strftime('%B %Y')}"

    objective_terms = " ".join(objective.strip().split())
    company = " ".join(company_name.strip().split())
    queries = [
        f"{company} product launches releases availability {objective_terms}{recency}",
        f"{company} investment expansion data center capacity {objective_terms}{recency}",
        f"{company} partnerships customers contracts deployments {objective_terms}{recency}",
    ]
    if domain:
        queries.insert(
            0,
            f"{company} {domain} official company announcements "
            f"launch expansion investment partnership {objective_terms}{recency}",
        )
    return list(dict.fromkeys(queries))[: max(1, min(limit, 4))]
