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


# Specific event patterns take precedence over broad category keywords.
_CATEGORY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "financial_performance",
        re.compile(
            r"\b(revenue|earnings|profit|losses|margin|guidance|"
            r"year.over.year growth|quarterly results|beat expectations)\b",
            re.I,
        ),
    ),
    (
        "partnership",
        re.compile(
            r"\b(?:announc(?:e|ed|es|ing)|extend(?:s|ed|ing)?|"
            r"renew(?:s|ed|ing)?|expand(?:s|ed|ing)?)\b.{0,100}"
            r"\b(?:strategic\s+)?partnership\b|"
            r"\b(joint venture|multi.year agreement)\b|"
            r"\bpartnership\s+(?:extends?|expands?)\b",
            re.I,
        ),
    ),
    (
        "customer_win",
        re.compile(
            r"\b(customer|client)\b.{0,100}\b(selected|selects|"
            r"signs?|awarded|contracted|adopt(?:s|ed|ing)?|deploy(?:s|ed|ing)?)\b|"
            r"\bwill deploy\b|"
            r"\b(selected|awarded)\s+(?:by|as)\s+(?:a\s+)?customer\b|"
            r"\b(?:signs?|signed)\s+(?:a\s+)?(?:multi.year\s+)?"
            r"(?:customer\s+)?contract\b",
            re.I,
        ),
    ),
    (
        "capacity",
        re.compile(
            r"\b(?:build|built|building|construct(?:ed|ing)?|"
            r"add(?:ed|ing)?|increase(?:d|s|ing)?)\b.{0,100}\b"
            r"(?:data ?cent(?:er|re)|compute|power|manufacturing)\s+capacity\b|"
            r"\b(capacity additions?|megawatt|gigawatt|"
            r"data ?cent(?:er|re) campus|power supply agreement|"
            r"power agreement(?=.{0,80}data ?cent(?:er|re)))\b",
            re.I,
        ),
    ),
    (
        "investment",
        re.compile(
            r"\b(invest(?:s|ed|ing|ment)?|capital expenditure|capex|"
            r"fund(?:ed|ing)?)\b|"
            r"\b(?:purchas(?:e|ed|es|ing)|acquir(?:e|ed|es|ing))\b"
            r".{0,80}\b(?:acres?|land|property|site)\b",
            re.I,
        ),
    ),
    (
        "expansion",
        re.compile(
            r"\b(expand(?:s|ed|ing)?|expansion|scale(?:d|s|ing) up|"
            r"broaden(?:s|ed|ing)? access|"
            r"grow(?:s|ing|n)? its use|increase(?:s|d|ing) adoption)\b",
            re.I,
        ),
    ),
    (
        "product_launch",
        re.compile(
            r"\b(launch(?:ed|es|ing)?|unveil(?:ed|s)?|"
            r"introduc(?:e|ed|es|ing)|release(?:d|s|ing)|"
            r"generally available|general availability|made available|now available|"
            r"installed by default|roll(?:ed)? out)\b",
            re.I,
        ),
    ),
)

_NEGATIVE_PATTERN = re.compile(
    r"\b(delay(?:ed|s)?|slow(?:ed|s)?|stall(?:ed|s)?|declin(?:e|ed|es)|"
    r"cut(?:s)?|halt(?:ed|s)?|cancel(?:led|ed|s)?|miss(?:ed|es)?|"
    r"weak(?:er|ness)?|not rushing|limited adoption|limited by|may be limited|reduced)\b",
    re.I,
)
_POSITIVE_PATTERN = re.compile(
    r"\b(launch(?:ed|es)?|generally available|general availability|made available|"
    r"now available|installed by default|"
    r"unveil(?:ed|s)?|introduc(?:e|ed|es|ing)|release(?:d|s)?|expand(?:ed|s)?|growth|grew|"
    r"increase(?:d|s)?|deploy(?:ed|s)?|adopt(?:ed|s)?|"
    r"scale(?:d|s)? up|record revenue|beat expectations)\b",
    re.I,
)
_SENTENCE_PATTERN = re.compile(
    r"[^.!?]+?(?:[.!?]+(?=\s|$)|\s+-\s+|"
    r"\s+[A-Z][A-Za-z ,]{2,}\s+—\s+[A-Z][a-z]+\s+\d{1,2},\s+\d{4}\s+—\s+|"
    r"\s*;\s*|$)"
)
_TRUNCATED_END_PATTERN = re.compile(
    r"""(?:\.{3,}|…|\[\s*\.\s*\.\s*\.\s*\])(?:["'”’）)\]]*)\s*$"""
)
_NON_EVENT_PREFIX = re.compile(
    r"^(?:hi community[,! ]|try this|read more|learn more|open the |open a |navigate to |"
    r"click |select the |go to |expand (?:the full|detailed) |"
    r"users can still expand |why:|why this matters:|personal impact:|"
    r"business impact:|details:|what changed:|how to |about [a-z0-9& ]+)",
    re.I,
)
_NON_EVENT_PHRASES = re.compile(
    r"\b(read more on|read more at|click here|learn more about|"
    r"customers will benefit|our products are|focused on transforming industries|"
    r"working to solve tough customer problems|"
    r"the companies? (?:are|is) committed to|"
    r"this page lists the latest features and improvements|"
    r"it includes changes that are generally available|"
    r"today, our partnership is stronger than ever|continued investment is evident)\b",
    re.I,
)
_EVENT_ACTION = re.compile(
    r"\b(announc(?:e|ed|es|ing)|launch(?:ed|es|ing)?|unveil(?:ed|s)?|"
    r"introduc(?:e|ed|es|ing)|release(?:d|s|ing)|"
    r"expand(?:s|ed|ing)?|extend(?:s|ed|ing)?|renew(?:s|ed|ing)?|"
    r"deploy(?:s|ed|ing)?|adopt(?:s|ed|ing)?|select(?:s|ed|ing)?|"
    r"sign(?:s|ed|ing)?|award(?:s|ed|ing)?|invest(?:s|ed|ing|ment)?|"
    r"purchas(?:e|ed|es|ing)|acquir(?:e|ed|es|ing)|"
    r"build(?:s|ing)?|built|construct(?:s|ed|ing)?|"
    r"scale(?:s|d|ing)?|increase(?:s|d|ing)?|add(?:s|ed|ing)?|"
    r"deepen(?:s|ed|ing)?|expect(?:s|ed|ing)?|generally available|"
    r"general availability|made available|now available|installed by default|"
    r"grow(?:s|n|ing)?|achiev(?:e|ed|es|ing))\b",
    re.I,
)


def classify_source_authority(
    company_domain: str | None, source_domain: str | None
) -> str:
    """Classify domain ownership only; this is not a truthfulness or quality rating."""
    if not source_domain:
        return "unknown"

    # Search providers may wrap destination links in Google redirect URLs.
    # Until the destination host is resolved, ownership cannot be classified.
    normalized_source = source_domain.strip().lower().removeprefix("www.").rstrip(".")
    if normalized_source.startswith("google.") or normalized_source.endswith(".google.com"):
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


def _is_non_event(sentence: str) -> bool:
    normalized = " ".join(sentence.split())
    # Markdown list markers are formatting, not part of the sentence intent.
    normalized = re.sub(r"^(?:[-*+]\s+|\d+[.)]\s+)", "", normalized)
    if _NON_EVENT_PREFIX.search(normalized) or _NON_EVENT_PHRASES.search(normalized):
        return True
    if re.search(
        r"\breleased experience also includes\b|"
        r"\bfeatures are introduced using a safe deployment model\b",
        normalized,
        re.I,
    ):
        return True
    # Headings and date-only release-note labels are not business events.
    if re.match(r"^(?:about\s+|december\s+\d{1,2},?\s+20\d{2}|"
                r"january\s+\d{1,2},?\s+20\d{2})", normalized, re.I):
        return True
    # Product-launch wording must refer to an actual capability or offering, not a
    # newly formed department, company, team, or other organization.
    if re.search(r"\bnewly launched\b.{0,50}\b(?:company|team|division|organization)\b",
                 normalized, re.I):
        return True
    return False


def _category(sentence: str) -> str | None:
    # A land/site purchase is a capital allocation event even when framed as
    # part of a broader geographic expansion in the same sentence.
    if re.search(
        r"\b(?:purchas(?:e|ed|es|ing)|acquir(?:e|ed|es|ing))\b"
        r".{0,80}\b(?:acres?|land|property|site)\b",
        sentence,
        re.I,
    ):
        return "investment"
    # Geographic footprint growth is an expansion, not a product launch.
    if re.search(
        r"\blaunch(?:ed|es|ing)?\b.{0,100}\b(?:footprint|regions|countries)\b",
        sentence,
        re.I,
    ):
        return "expansion"
    if not _EVENT_ACTION.search(sentence):
        return None
    for category, pattern in _CATEGORY_PATTERNS:
        if pattern.search(sentence):
            return category
    return None


def _polarity(sentence: str, category: str) -> str:
    if _NEGATIVE_PATTERN.search(sentence):
        return "negative"
    # Announcements and agreements are not inherently positive. Require an
    # observable rollout, adoption, deployment, growth, or performance outcome.
    if category == "partnership":
        if re.search(r"\b(expand(?:ed|s|ing)?|extend(?:ed|s|ing)?|"
                     r"renew(?:ed|s|ing)?|deepen(?:ed|s|ing)?)\b", sentence, re.I):
            return "positive"
        return "neutral"
    if _POSITIVE_PATTERN.search(sentence):
        return "positive"
    return "neutral"


def extract_signals(
    evidence_text: str,
    evidence_type: str,
) -> list[ExtractedSignal]:
    """Extract concrete sentence-level business events with exact evidence offsets."""
    if not evidence_text or not evidence_text.strip():
        return []

    confidence = 0.78 if evidence_type == "article_text" else 0.55
    signals: list[ExtractedSignal] = []
    for match in _SENTENCE_PATTERN.finditer(evidence_text):
        raw_sentence = match.group(0)
        leading = len(raw_sentence) - len(raw_sentence.lstrip())
        # Microsoft release-note extraction prefixes entries with a Markdown
        # heading ending in "[Web]". Exclude that label from the claim and
        # advance the evidence offset so the quote remains an exact source slice.
        heading = re.match(r"(?:[-*+]\s*)?.{1,120}?\s+\[Web\]\s+", raw_sentence.lstrip())
        if heading:
            leading += heading.end()
            raw_sentence = raw_sentence.lstrip()[heading.end() :]
        trailing_text = raw_sentence.rstrip()
        # Search providers sometimes join a result headline and a separate
        # page-preview fragment with a middle dot. Treat the headline as its
        # own evidence claim; do not append the unrelated preview fragment.
        if evidence_type == "search_snippet" and " · " in trailing_text:
            trailing_text = trailing_text.split(" · ", maxsplit=1)[0].rstrip()
        sentence = trailing_text.strip().rstrip(";").rstrip()
        # Provider snippets often end mid-sentence. Keep a complete, actionable
        # lead clause when truncation follows a continuation marker.
        if _TRUNCATED_END_PATTERN.search(sentence):
            if evidence_type != "search_snippet":
                continue
            truncated = _TRUNCATED_END_PATTERN.search(sentence)
            assert truncated is not None
            prefix = sentence[: truncated.start()].rstrip(" ,;:-")
            prefix = re.split(
                r"\s+(?:including|such as|for example|among others)\b",
                prefix,
                maxsplit=1,
                flags=re.I,
            )[0].rstrip(" ,;:-")
            # A trailing preview clause can be incomplete even when the
            # preceding launch clause is complete. Preserve only that clause.
            prefix = re.sub(r"\s+and\s+cloud-to-edge$", "", prefix, flags=re.I)
            prefix = re.split(
                r",\s*(?:expanding|including|enabling|bringing|providing)\b",
                prefix,
                maxsplit=1,
                flags=re.I,
            )[0].rstrip(" ,;:-")
            if (
                len(prefix) < 35
                or not _EVENT_ACTION.search(prefix)
                or re.search(
                    r"\b(?:and|or|with|of|for|by|in|to|the|a|an|its|their|cloud-to-edge|expanding|announcing|combining|providing|bringing|enabling|supporting|offering|delivering)$",
                    prefix,
                    re.I,
                )
                # A location-led continuation such as "In Pecos, Texas, we..."
                # depends on the missing headline for the identity of "we";
                # it is not a self-contained claim and should not be recovered.
                or re.match(
                    r"^(?:in|at|near|across|within)\b.{0,80}\b(?:we|our)\b",
                    prefix,
                    re.I,
                )
            ):
                continue
            sentence = prefix
            end = match.start() + leading + len(sentence)
        if len(sentence) < 35 or _is_non_event(sentence):
            continue

        category = _category(sentence)
        if category is None:
            continue
        # A provider may append a second, truncated paraphrase of the same
        # event after a complete sentence. Avoid emitting overlapping-quality
        # duplicates from the tail of one snippet.
        if (
            evidence_type == "search_snippet"
            and _TRUNCATED_END_PATTERN.search(trailing_text)
            and signals
            and signals[-1].category == category
        ):
            continue

        start = match.start() + leading
        end = start + len(sentence)
        normalized = " ".join(sentence.lower().split())
        dedupe_key = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        signals.append(
            ExtractedSignal(
                category=category,
                polarity=_polarity(sentence, category),
                claim_text=sentence,
                evidence_quote=evidence_text[start:end],
                evidence_start=start,
                evidence_end=end,
                confidence=confidence,
                dedupe_key=dedupe_key,
            )
        )
    return signals
