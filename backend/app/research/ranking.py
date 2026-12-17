import datetime as dt  # noqa: I001


_STOP_WORDS = {
    "about", "across", "after", "and", "company", "for", "from", "into",
    "latest", "new", "recent", "signal", "signals", "the", "their", "this",
    "with", "year",
}
_SIGNAL_TERMS = {
    "acquire", "acquisition", "agreement", "announce", "announced", "announcement",
    "availability", "available", "build", "contract", "deploy", "deployment",
    "expand", "expanded", "expansion", "facility", "growth", "invest", "investment",
    "launch", "launched", "launching", "market", "opens", "opening", "partnership",
    "partnered", "partners", "release", "released", "rollout", "unveil", "unveiled",
}
_NOISE_TERMS = {
    "crash", "error", "fix", "issue", "login", "not working", "problem",
    "question", "questions", "support", "troubleshooting",
}
_LOW_VALUE_HOSTS = {"facebook.com", "x.com", "twitter.com", "reddit.com"}


def _requests_recent_information(objective: str) -> bool:
    normalized = " ".join(objective.lower().split())
    return any(
        phrase in normalized
        for phrase in ("recent", "latest", "current", "last year", "last 12 months", "this year")
    )


def parse_published_date(value: str | None, today: dt.date) -> dt.date | None:
    if not value:
        return None
    normalized = value.strip()
    parts = normalized.lower().split()
    if len(parts) == 3 and parts[0].isdigit() and parts[2] == "ago":
        amount = int(parts[0])
        unit = parts[1].rstrip("s")
        if unit in {"day", "week", "month"}:
            days = amount * {"day": 1, "week": 7, "month": 30}[unit]
            return today - dt.timedelta(days=days)

    try:
        return dt.datetime.fromisoformat(normalized.replace("Z", "+00:00")).date()
    except ValueError:
        pass

    for date_format in ("%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%d %B %Y"):
        try:
            return dt.datetime.strptime(normalized, date_format).date()
        except ValueError:
            continue
    return None


def _tokens(value: str) -> set[str]:
    tokens = set()
    current = []
    for character in value.lower():
        if character.isalnum():
            current.append(character)
        elif current:
            tokens.add("".join(current))
            current = []
    if current:
        tokens.add("".join(current))

    normalized = set(tokens)
    for token in tokens:
        if len(token) > 4 and token.endswith("s"):
            normalized.add(token[:-1])
        if len(token) > 5 and token.endswith("ing"):
            normalized.add(token[:-3])
    return normalized


def score_search_result(
    result,
    company_name: str,
    objective: str,
    today: dt.date | None = None,
) -> float | None:
    reference_date = today or dt.date.today()
    title = result.title or ""
    snippet = result.snippet or ""
    result_url = str(result.url)
    host_and_path = result_url.split("://", 1)[-1]
    host = host_and_path.split("/", 1)[0].split(":", 1)[0].lower().removeprefix("www.")
    path = "/" + host_and_path.split("/", 1)[1] if "/" in host_and_path else ""
    combined = f"{title} {snippet}".lower()
    title_tokens = _tokens(title)
    snippet_tokens = _tokens(snippet)
    company_tokens = _tokens(company_name)
    objective_tokens = _tokens(objective) - _STOP_WORDS
    signal_tokens = _tokens(" ".join(_SIGNAL_TERMS))
    noise_tokens = _tokens(" ".join(_NOISE_TERMS))

    if any(term in combined for term in _NOISE_TERMS):
        return None
    if host in {"support.microsoft.com", "answers.microsoft.com"}:
        return None
    if any(part in path.lower() for part in ("/answers/", "/questions/", "/support/")):
        return None

    if _requests_recent_information(objective):
        published_date = parse_published_date(result.published_at, reference_date)
        if published_date and published_date < reference_date - dt.timedelta(days=365):
            return None

    content_tokens = title_tokens | snippet_tokens
    score = 0.0
    score += 3.0 * len(objective_tokens & title_tokens)
    score += 1.0 * len(objective_tokens & snippet_tokens)
    score += 2.5 * len(signal_tokens & title_tokens)
    score += 1.0 * len(signal_tokens & snippet_tokens)
    if company_tokens & content_tokens:
        score += 2.0
    if host in _LOW_VALUE_HOSTS:
        score -= 2.0
    if not path.strip("/") and not (signal_tokens & content_tokens):
        score -= 5.0
    if not result.published_at:
        score -= 0.5
    if noise_tokens & content_tokens:
        score -= 3.0
    return score if score >= 1.0 else None
