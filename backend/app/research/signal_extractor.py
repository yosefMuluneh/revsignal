from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class ExtractedSignal:
    category: str
    polarity: str
    claim_text: str
    evidence_quote: str
    evidence_start: int
    evidence_end: int
    confidence: float
    dedupe_key: str


_CATEGORY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "product_launch",
        re.compile(
            r"\b(launch(?:ed|es|ing)?|unveil(?:ed|s)?|introduc(?:e|ed|es)|"
            r"release(?:d|s)?|generally available|made available|roll(?:ed)? out)\b",
            re.I,
        ),
    ),
    (
        "expansion",
        re.compile(
            r"\b(expand(?:s|ed|ing)?|expansion|open(?:ed|s|ing)?|"
            r"enter(?:ed|s|ing)? (?:the )?(?:market|country|region)|"
            r"new facility|new site|scale(?:d|s|ing) up)\b",
            re.I,
        ),
    ),
    (
        "partnership",
        re.compile(
            r"\b(partnership|partner(?:ed|s|ing)?|collaborat(?:e|ed|es|ion)|"
            r"strategic alliance|joint venture|agreement|agreements|memorandum of understanding)\b",
            re.I,
        ),
    ),
    (
        "customer_win",
        re.compile(
            r"\b(customer|client|selected|signed|contract|deal|deployment|"
            r"deploy(?:ed|s|ing)?)\b",
            re.I,
        ),
    ),
    (
        "investment",
        re.compile(
            r"\b(invest(?:s|ed|ing|ment)?|capital expenditure|capex|fund(?:ed|ing)?)\b",
            re.I,
        ),
    ),
    (
        "capacity",
        re.compile(
            r"\b(capacity|data ?cent(?:er|re)|compute capacity|megawatt|"
            r"gigawatt|power supply|infrastructure build.?out)\b",
            re.I,
        ),
    ),
    (
        "financial_performance",
        re.compile(
            r"\b(revenue|earnings|profit|losses|margin|guidance|"
            r"year.over.year growth|quarterly results)\b",
            re.I,
        ),
    ),
)

_NEGATIVE_PATTERN = re.compile(
    r"\b(delay(?:ed|s)?|slow(?:ed|s)?|stall(?:ed|s)?|declin(?:e|ed|es)|cut(?:s)?|"
    r"halt(?:ed|s)?|cancel(?:led|ed|s)?|miss(?:ed|es)?|"
    r"weak(?:er|ness)?|not rushing|limited adoption|reduced)\b",
    re.I,
)
_POSITIVE_PATTERN = re.compile(
    r"\b(launch(?:ed|es)?|generally available|made available|unveil(?:ed|s)?|"
    r"release(?:d|s)?|expand(?:ed|s)?|growth|grew|increase(?:d|s)?|"
    r"invest(?:ed|s|ment)?|"
    r"deploy(?:ed|s)?|open(?:ed|s)?|record revenue|beat expectations)\b",
    re.I,
)
_SENTENCE_PATTERN = re.compile(r"[^.!?]+(?:[.!?]+(?=\s|$)|$)")
_TRUNCATED_END_PATTERN = re.compile(r"""(?:\.{3,}|…|\[\s*\.{3}\s*\])(?:["'”’）)\]]*)\s*$""")


def classify_source_authority(
    company_domain: str | None, source_domain: str | None
) -> str:
    """Classify domain ownership only; this is not a truthfulness or quality rating."""
    if not source_domain:
        return "unknown"

    company_host = (company_domain or "").strip().lower().removeprefix("www.")
    if "://" in company_host:
        company_host = urlsplit(company_host).hostname or ""
    company_host = company_host.split("/", maxsplit=1)[0].split(":", maxsplit=1)[0]
    source_host = source_domain.strip().lower().removeprefix("www.").rstrip(".")

    if not company_host:
        return "unknown"
    if source_host == company_host or source_host.endswith("." + company_host):
        return "first_party"
    return "third_party"


def _polarity(sentence: str) -> str:
    if _NEGATIVE_PATTERN.search(sentence):
        return "negative"
    if _POSITIVE_PATTERN.search(sentence):
        return "positive"
    return "neutral"


def extract_signals(
    evidence_text: str,
    evidence_type: str,
) -> list[ExtractedSignal]:
    """Extract sentence-level candidate signals while retaining exact evidence offsets."""
    if not evidence_text or not evidence_text.strip():
        return []

    confidence = 0.78 if evidence_type == "article_text" else 0.55
    signals: list[ExtractedSignal] = []
    for match in _SENTENCE_PATTERN.finditer(evidence_text):
        raw_sentence = match.group(0)
        leading = len(raw_sentence) - len(raw_sentence.lstrip())
        trailing_text = raw_sentence.rstrip()
        sentence = trailing_text.strip()
        # Search providers commonly append ellipses when a result excerpt is cut off.
        # Do not turn an incomplete excerpt into a complete-looking business claim.
        if _TRUNCATED_END_PATTERN.search(sentence):
            continue
        if len(sentence) < 35:
            continue

        category = next(
            (
                candidate
                for candidate, pattern in _CATEGORY_PATTERNS
                if pattern.search(sentence)
            ),
            None,
        )
        if category is None:
            continue

        start = match.start() + leading
        end = match.start() + len(trailing_text)
        normalized = " ".join(sentence.lower().split())
        dedupe_key = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        signals.append(
            ExtractedSignal(
                category=category,
                polarity=_polarity(sentence),
                claim_text=sentence,
                evidence_quote=evidence_text[start:end],
                evidence_start=start,
                evidence_end=end,
                confidence=confidence,
                dedupe_key=dedupe_key,
            )
        )
    return signals
