from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


class ResearchRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=200)
    domain: str | None = Field(default=None, max_length=253)
    objective: str = Field(min_length=5, max_length=2000)


class SourceResult(BaseModel):
    url: HttpUrl
    title: str | None = None
    snippet: str | None = None
    published_at: str | None = None
    position: int | None = None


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
