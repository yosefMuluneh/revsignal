from datetime import UTC, date, datetime, timedelta
from re import IGNORECASE, compile


_RECENCY_PATTERN = compile(
    r"\b(recent|latest|current|last\s+(?:12\s+months|year)|this\s+year)\b",
    IGNORECASE,
)


def build_research_queries(
    company_name: str,
    domain: str | None,
    objective: str,
    limit: int = 4,
    today: date | None = None,
) -> list[str]:
    company = f'"{company_name}"'
    objective_query = objective.strip()
    if _RECENCY_PATTERN.search(objective_query):
        reference_date = today or datetime.now(UTC).date()
        date_floor = reference_date - timedelta(days=365)
        objective_query = f"{objective_query} after:{date_floor.isoformat()}"

    candidates = []
    if domain:
        candidates.append(f"site:{domain} {company} {objective_query}")

    # Keep a domain-independent query so a supplied website does not hide
    # coverage published by news outlets, partners, or industry sources.
    candidates.extend(
        [
            f"{company} {objective_query}",
            f'{company} ("product launch" OR "new product" OR expansion OR partnership)',
            f'{company} (news OR announcements OR customers OR markets)',
        ]
    )
    return list(dict.fromkeys(candidates))[: max(1, min(limit, 4))]
