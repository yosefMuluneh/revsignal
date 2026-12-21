from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator


class ResearchRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=200)
    domain: str | None = Field(default=None, max_length=253)
    objective: str = Field(min_length=5, max_length=2000)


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
        HttpUrl(value)
        return value


class EvidenceResponse(BaseModel):
    id: str
    evidence_text: str
    evidence_type: str
    extraction_method: str
    source_id: str
    query: str | None = None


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
    source_authority: Literal["first_party", "third_party", "unknown"]
    extraction_method: str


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


class ResearchRunResponse(BaseModel):
    id: str
    company_name: str
    domain: str | None
    objective: str
    status: Literal["pending", "running", "completed", "no_results", "failed"]
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None
    sources: list[SourceResponse] = Field(default_factory=list)
    evidence: list[EvidenceResponse] = Field(default_factory=list)
    signals: list[SignalResponse] = Field(default_factory=list)
