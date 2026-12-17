import time
from typing import Protocol

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.research.schemas import SourceResult


class SearchProviderError(Exception):
    pass


class SearchProvider(Protocol):
    name: str

    def search(self, query: str, limit: int) -> list[SourceResult]: ...


class SerperSearchProvider:
    name = "serper"
    endpoint = "https://google.serper.dev/search"

    def __init__(self, settings: Settings):
        self.settings = settings

    def search(self, query: str, limit: int) -> list[SourceResult]:
        if not self.settings.serper_api_key:
            raise SearchProviderError(
                "Search provider is not configured (SERPER_API_KEY is missing)."
            )
        headers = {"X-API-KEY": self.settings.serper_api_key, "Content-Type": "application/json"}
        payload = {"q": query, "num": limit}
        last_error: Exception | None = None
        for attempt in range(self.settings.research_provider_max_retries + 1):
            try:
                response = httpx.post(
                    self.endpoint,
                    headers=headers,
                    json=payload,
                    timeout=self.settings.research_provider_timeout_seconds,
                )
                response.raise_for_status()
                organic = response.json().get("organic", [])
                results = []
                for item in organic[:limit]:
                    try:
                        results.append(
                            SourceResult(
                                url=item["link"],
                                title=item.get("title"),
                                snippet=item.get("snippet"),
                                published_at=item.get("date"),
                                position=item.get("position"),
                            )
                        )
                    except (KeyError, ValidationError, TypeError):
                        continue
                return results
            except (httpx.HTTPError, ValueError) as exc:
                last_error = exc
                if (
                    isinstance(exc, httpx.HTTPStatusError)
                    and exc.response.status_code < 500
                    and exc.response.status_code != 429
                ):
                    break
                if attempt < self.settings.research_provider_max_retries:
                    time.sleep(min(0.5 * (2**attempt), 2.0))
        raise SearchProviderError(
            f"Search provider request failed after retries: {type(last_error).__name__}."
        )
