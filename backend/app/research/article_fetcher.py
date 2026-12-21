from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urljoin, urlsplit

import httpx
import trafilatura


@dataclass(frozen=True)
class ArticleFetchResult:
    status: str
    article_text: str | None
    extraction_method: str | None
    fetched_at: datetime
    error_code: str | None = None
    final_url: str | None = None


_REDIRECT_STATUSES = {301, 302, 303, 307, 308}
_MAX_ARTICLE_TEXT_CHARS = 20_000


def _validate_public_http_url(url: str) -> None:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("unsupported_scheme")
    if not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("invalid_url")
    if parsed.port not in {None, 80, 443}:
        raise ValueError("unsupported_port")

    host = parsed.hostname.rstrip(".")
    if host.lower() in {"localhost", "localhost.localdomain"}:
        raise ValueError("non_public_host")
    try:
        literal_ip = ipaddress.ip_address(host)
        addresses = [literal_ip]
    except ValueError:
        try:
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            records = socket.getaddrinfo(host, port)
        except OSError as exc:
            raise ValueError("dns_resolution_failed") from exc
        addresses = [ipaddress.ip_address(record[4][0]) for record in records]

    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("non_public_host")


def fetch_article(
    url: str,
    timeout_seconds: float = 8.0,
    max_bytes: int = 1_500_000,
    max_redirects: int = 3,
) -> ArticleFetchResult:
    """Fetch and extract an article without following unvalidated redirects."""
    fetched_at = datetime.now(UTC)
    current_url = url
    try:
        with httpx.Client(
            timeout=httpx.Timeout(timeout_seconds),
            follow_redirects=False,
            trust_env=False,
            headers={
                "User-Agent": "RevSignalResearchBot/1.0 (+https://github.com/yosefMuluneh/revsignal)",
                "Accept": "text/html,application/xhtml+xml",
            },
        ) as client:
            for redirect_count in range(max_redirects + 1):
                _validate_public_http_url(current_url)
                with client.stream("GET", current_url) as response:
                    if response.status_code in _REDIRECT_STATUSES:
                        if redirect_count >= max_redirects:
                            return ArticleFetchResult(
                                "failed", None, None, fetched_at, "too_many_redirects",
                                final_url=current_url,
                            )
                        location = response.headers.get("location")
                        if not location:
                            return ArticleFetchResult(
                                "failed", None, None, fetched_at, "redirect_without_location",
                                final_url=current_url,
                            )
                        current_url = urljoin(current_url, location)
                        continue

                    response.raise_for_status()
                    content_type = response.headers.get("content-type", "").lower()
                    if not (
                        content_type.startswith("text/html")
                        or content_type.startswith("application/xhtml+xml")
                    ):
                        return ArticleFetchResult(
                            "unsupported_content_type", None, None, fetched_at, "not_html",
                            final_url=current_url,
                        )

                    chunks: list[bytes] = []
                    byte_count = 0
                    for chunk in response.iter_bytes():
                        byte_count += len(chunk)
                        if byte_count > max_bytes:
                            return ArticleFetchResult(
                                "too_large", None, None, fetched_at, "response_too_large",
                                final_url=current_url,
                            )
                        chunks.append(chunk)

                    encoding = response.encoding or "utf-8"
                    raw_html = b"".join(chunks).decode(encoding, errors="replace")
                    extracted = trafilatura.extract(
                        raw_html,
                        output_format="txt",
                        include_comments=False,
                        include_tables=False,
                        favor_precision=True,
                    )
                    article_text = " ".join((extracted or "").split())
                    if len(article_text) < 120:
                        return ArticleFetchResult(
                            "empty", None, None, fetched_at, "insufficient_article_text",
                            final_url=current_url,
                        )
                    return ArticleFetchResult(
                        "extracted",
                        article_text[:_MAX_ARTICLE_TEXT_CHARS],
                        "trafilatura",
                        fetched_at,
                        final_url=current_url,
                    )

    except ValueError as exc:
        return ArticleFetchResult("blocked", None, None, fetched_at, str(exc), current_url)
    except httpx.TimeoutException:
        return ArticleFetchResult("failed", None, None, fetched_at, "timeout", current_url)
    except httpx.HTTPStatusError as exc:
        return ArticleFetchResult(
            "failed", None, None, fetched_at, f"http_status_{exc.response.status_code}",
            current_url,
        )
    except httpx.ConnectError:
        return ArticleFetchResult("failed", None, None, fetched_at, "connection_error", current_url)
    except httpx.RequestError:
        return ArticleFetchResult("failed", None, None, fetched_at, "request_error", current_url)
    except UnicodeError:
        return ArticleFetchResult("failed", None, None, fetched_at, "decode_error", current_url)
    except OSError:
        return ArticleFetchResult("failed", None, None, fetched_at, "network_error", current_url)

    return ArticleFetchResult("failed", None, None, fetched_at, "fetch_failed", current_url)
