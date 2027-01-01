import time
from typing import Protocol

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.research.schemas import SourceResult


class SearchProviderError(Exception):
    """A bounded search-provider request failed."""


class SearchProvider(Protocol):
    """Search adapter contract; implementations must support concurrent search calls."""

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

        headers = {
            "X-API-KEY": self.settings.serper_api_key,
            "Content-Type": "application/json",
        }
        payload = {"q": query, "num": max(1, min(limit, 20))}
        last_error: Exception | None = None

        # A fresh client avoids inheriting arbitrary proxy configuration from the
        # process environment. The destination is a fixed HTTPS provider endpoint.
        with httpx.Client(
            timeout=httpx.Timeout(self.settings.research_provider_timeout_seconds),
            trust_env=False,
            follow_redirects=False,
        ) as client:
            for attempt in range(self.settings.research_provider_max_retries + 1):
                try:
                    response = client.post(self.endpoint, headers=headers, json=payload)
                    response.raise_for_status()
                    body = response.json()
                    if not isinstance(body, dict):
                        raise ValueError("invalid_provider_response")
                    organic = body.get("organic", [])
                    if not isinstance(organic, list):
                        raise ValueError("invalid_provider_results")
                    results: list[SourceResult] = []
                    for item in organic[:limit]:
                        if not isinstance(item, dict):
                            continue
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
                        except (KeyError, ValidationError, TypeError, ValueError):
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
