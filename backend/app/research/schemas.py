from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, HttpUrl, field_validator


class ResearchRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=200)
    domain: str | None = Field(default=None, max_length=253)
    objective: str = Field(min_length=5, max_length=2000)

    @field_validator("company_name", "objective")
    @classmethod
    def trim_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value must not be blank.")
        return value

    @field_validator("domain")
    @classmethod
    def normalize_domain(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        candidate = value.strip().lower().rstrip(".")
        if "://" in candidate:
            candidate = urlsplit(candidate).hostname or ""
        candidate = candidate.split("/", 1)[0].split(":", 1)[0]
        if (
            not candidate
            or len(candidate) > 253
            or any(
                not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
                for label in candidate.split(".")
            )
        ):
            raise ValueError("Enter a valid company domain.")
        invalid_label = any(
            not all(ch.isalnum() or ch == "-" for ch in label) for label in candidate.split(".")
        )
        if invalid_label:
            raise ValueError("Enter a valid company domain.")
        return candidate


class SourceResult(BaseModel):
    # Keep the provider's original URL string; canonicalization is stored separately.
    url: str
    title: str | None = None
    snippet: str | None = None
    published_at: str | None = None
    position: int | None = None

    @field_validator("url")
    @classmethod
    def validate_http_url(cls, value: str) -> str:
        parsed = HttpUrl(value)
        parts = urlsplit(str(parsed))
        if parts.username or parts.password:
            raise ValueError("Source URL must not contain credentials.")
        if not parts.hostname:
            raise ValueError("Source URL must contain a host.")
        return str(parsed)


class EvidenceResponse(BaseModel):
    id: str
    evidence_text: str
    evidence_type: str
    extraction_method: str
    source_id: str
    query: str | None = None


class SourceResponse(BaseModel):
    id: str
    url: str
    canonical_url: str
    title: str | None
    snippet: str | None
    domain: str | None
    published_at: str | None
    retrieved_at: datetime
    provider: str
    query: str
    position: int | None
    relevance_score: float
    extraction_status: str | None = None
    extraction_method: str | None = None
    extraction_error_code: str | None = None
    fetched_at: datetime | None = None


class SignalResponse(BaseModel):
    id: str
    source_id: str
    evidence_id: str
    category: str
    polarity: str
    claim_text: str
    evidence_quote: str
    evidence_start: int
    evidence_end: int
    confidence: float
    source_authority: str
    extraction_method: str


ResearchRunStatus = Literal[
    "pending", "running", "retrying", "completed", "partial", "no_results", "failed"
]


class ResearchRunSummaryResponse(BaseModel):
    id: str
    company_name: str
    domain: str | None
    objective: str
    status: ResearchRunStatus
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None
    source_count: int
    evidence_count: int
    signal_count: int


class ResearchRunPageResponse(BaseModel):
    items: list[ResearchRunSummaryResponse]
    total: int
    limit: int
    offset: int
    has_more: bool


class ResearchRunResponse(BaseModel):
    id: str
    company_name: str
    domain: str | None
    objective: str
    status: ResearchRunStatus
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None
    sources: list[SourceResponse] = Field(default_factory=list)
    evidence: list[EvidenceResponse] = Field(default_factory=list)
    signals: list[SignalResponse] = Field(default_factory=list)
