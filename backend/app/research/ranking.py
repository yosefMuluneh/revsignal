import datetime as dt  # noqa: I001
import re
from urllib.parse import urlsplit


_SIGNAL_TERMS = {
    "acquire",
    "acquisition",
    "agreement",
    "announce",
    "announced",
    "announcement",
    "availability",
    "available",
    "contract",
    "deploy",
    "deployment",
    "expand",
    "expanded",
    "expansion",
    "facility",
    "growth",
    "invest",
    "investment",
    "launch",
    "launched",
    "launching",
    "opens",
    "opening",
    "partnership",
    "partnered",
    "partners",
    "release",
    "released",
    "rollout",
    "unveil",
    "unveiled",
    "customer",
    "customers",
    "capacity",
    "datacenter",
    "data center",
}
_NOISE_TERMS = {
    "crash",
    "error",
    "fix",
    "issue",
    "login",
    "not working",
    "problem",
    "question",
    "questions",
    "support",
    "troubleshooting",
    "how to",
    "tutorial",
}
_SOCIAL_HOSTS = {
    "facebook.com",
    "instagram.com",
    "linkedin.com",
    "reddit.com",
    "tiktok.com",
    "x.com",
    "twitter.com",
    "youtube.com",
}
_LOW_VALUE_PATHS = (
    "/events/",
    "/event/",
    "/recap",
    "/recaps",
    "/tag/",
    "/category/",
    "/topics/",
    "/topic/",
    "/archive",
    "/archives",
    "/search",
)
_LOW_VALUE_TITLE_PATTERNS = (
    re.compile(
        r"\b(?:january|february|march|april|may|june|july|august|"
        r"september|october|november|december)\s+20\d{2}\s+announcements?\b",
        re.I,
    ),
    re.compile(r"\b(?:full\s+)?recap\b|\broundup\b|\bannouncements?\s+guide\b", re.I),
    re.compile(r"\bturn\s+.+\s+announcements?\s+into\b", re.I),
    re.compile(r"\bpartner\s+benefits?\s+packages?\b", re.I),
)
_CONCRETE_EVENT_PATTERNS = (
    re.compile(r"\bannounc(?:e|es|ed|ing)\b", re.I),
    re.compile(r"\blaunch(?:es|ed|ing)?\b", re.I),
    re.compile(r"\b(?:generally\s+available|made\s+available|now\s+available)\b", re.I),
    re.compile(
        r"\b(?:sign(?:s|ed|ing)?|enter(?:s|ed|ing)\s+into)\s+"
        r"(?:a\s+)?(?:multi[- ]year\s+)?(?:strategic\s+)?"
        r"(?:agreement|partnership|contract)\b",
        re.I,
    ),
    re.compile(
        r"\b(?:expand(?:s|ed|ing)?|extend(?:s|ed|ing)?)\s+"
        r"(?:its\s+|their\s+)?(?:strategic\s+)?partnership\b",
        re.I,
    ),
    re.compile(r"\b(?:will\s+build|building|opens?|opening|invest(?:s|ed|ing)\s+\$?\d)\b", re.I),
)
_LOW_VALUE_SNIPPET_PHRASES = (
    "announcements recap",
    "full recap",
    "highlights ai, agents, and platform updates",
    "new capabilities, promotions, offers, markets, or changes to existing offers",
    "benefits, designations, specializations, and incentives",
    "partner benefits packages",
)
_LOW_VALUE_SNIPPET_PHRASES = (
    "announcements recap",
    "full recap",
    "highlights ai, agents, and platform updates",
    "new capabilities, promotions, offers, markets, or changes to existing offers",
    "benefits, designations, specializations, and incentives",
)
_STOP_WORDS = {
    "about",
    "across",
    "after",
    "and",
    "company",
    "for",
    "from",
    "into",
    "latest",
    "new",
    "recent",
    "signal",
    "signals",
    "the",
    "their",
    "this",
    "with",
    "year",
    "product",
    "products",
    "launches",
    "expansion",
}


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


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def _is_company_host(host: str, company_domain: str | None) -> bool:
    if not company_domain:
        return False
    domain = company_domain.lower().strip().removeprefix("www.")
    return bool(domain) and (host == domain or host.endswith("." + domain))


def _is_low_value_page(title: str, snippet: str, path: str) -> bool:
    normalized_title = " ".join(title.lower().split())
    normalized_snippet = " ".join(snippet.lower().split())
    if any(part in path for part in _LOW_VALUE_PATHS):
        return True
    monthly_announcement_path = re.search(
        r"/20\d{2}-(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)",
        path,
    )
    if "/announcements/" in path and monthly_announcement_path:
        return True
    if any(pattern.search(normalized_title) for pattern in _LOW_VALUE_TITLE_PATTERNS):
        return True
    return any(phrase in normalized_snippet for phrase in _LOW_VALUE_SNIPPET_PHRASES)


def score_search_result(
    result,
    company_name: str,
    objective: str,
    today: dt.date | None = None,
    company_domain: str | None = None,
) -> float | None:
    reference_date = today or dt.date.today()
    title = result.title or ""
    snippet = result.snippet or ""
    if not title.strip() or not snippet.strip():
        return None

    url = str(result.url)
    host = _host(url)
    path = urlsplit(url).path.lower()
    combined = f"{title} {snippet}".lower()
    title_tokens = _tokens(title)
    snippet_tokens = _tokens(snippet)
    content_tokens = title_tokens | snippet_tokens
    company_tokens = _tokens(company_name)
    objective_tokens = _tokens(objective) - _STOP_WORDS
    signal_tokens = _tokens(" ".join(_SIGNAL_TERMS))
    noise_tokens = _tokens(" ".join(_NOISE_TERMS))

    if any(term in combined for term in _NOISE_TERMS):
        return None
    if host in _SOCIAL_HOSTS or any(host.endswith("." + social) for social in _SOCIAL_HOSTS):
        return None
    if any(part in path for part in ("/answers/", "/questions/", "/support/")):
        return None
    if "/news/live/" in path or "/live-blog/" in path:
        return None
    # Homepage/search landing pages are unstable containers, not article evidence.
    normalized_path = path.rstrip("/")
    if normalized_path in {"", "/home", "/index", "/index.html"}:
        return None
    if normalized_path.rsplit("/", maxsplit=1)[-1] in {"home", "index", "index.html"}:
        return None
    if _is_low_value_page(title, snippet, path):
        return None

    if _requests_recent_information(objective):
        published_date = parse_published_date(result.published_at, reference_date)
        if published_date and published_date < reference_date - dt.timedelta(days=365):
            return None

    title_signal_count = len(signal_tokens & title_tokens)
    snippet_signal_count = len(signal_tokens & snippet_tokens)
    if title_signal_count + snippet_signal_count == 0:
        return None

    score = 0.0
    score += 3.0 * len(objective_tokens & title_tokens)
    score += 1.0 * len(objective_tokens & snippet_tokens)
    score += 3.0 * title_signal_count
    score += 1.5 * snippet_signal_count

    company_mentioned = bool(company_tokens & content_tokens)
    company_owned = _is_company_host(host, company_domain)
    # A third-party page must explicitly mention the target company in its
    # title or snippet; topical overlap alone is not account-level evidence.
    if not company_mentioned and not company_owned:
        return None
    # Third-party commentary must describe a concrete event, not merely discuss
    # the company's broad strategy or market position.
    if not company_owned and not any(
        pattern.search(combined) for pattern in _CONCRETE_EVENT_PATTERNS
    ):
        return None
    if company_mentioned:
        score += 2.0

    if _is_company_host(host, company_domain):
        score += 2.5
    elif any(
        host == trusted or host.endswith("." + trusted)
        for trusted in (
            "aboutamazon.com",
            "abc.xyz",
            "blog.google",
            "apple.com",
            "newsroom.ibm.com",
            "ibm.com",
        )
    ):
        score += 1.5

    if not result.published_at:
        score -= 1.0
    if noise_tokens & content_tokens:
        score -= 3.0

    return score if score >= 5.0 else None
