def build_research_queries(
    company_name: str, domain: str | None, objective: str, limit: int = 4
) -> list[str]:
    subject = f'"{company_name}"'
    if domain:
        subject = f"site:{domain} {subject}"
    candidates = [
        f"{subject} {objective}",
        f"{subject} company products services customers",
        f"{subject} news announcements partnerships",
        f"{subject} leadership strategy expansion",
    ]
    return candidates[: max(1, min(limit, 4))]
