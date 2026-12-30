from __future__ import annotations

import socket

import httpx
import pytest

from app.research import article_fetcher
from app.research.article_fetcher import _validate_public_http_url, fetch_article


def test_article_fetcher_rejects_private_ip_literals() -> None:
    with pytest.raises(ValueError, match="non_public_host"):
        _validate_public_http_url("http://127.0.0.1/internal")


def test_article_fetcher_rejects_non_http_schemes() -> None:
    with pytest.raises(ValueError, match="unsupported_scheme"):
        _validate_public_http_url("file:///etc/passwd")


def test_article_fetcher_rejects_hosts_resolving_to_private_addresses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.8", 443))
        ],
    )
    with pytest.raises(ValueError, match="non_public_host"):
        _validate_public_http_url("https://internal.example/article")


def test_article_fetcher_reports_http_status_code(monkeypatch: pytest.MonkeyPatch) -> None:
    real_client = httpx.Client

    def client_factory(**kwargs):
        return real_client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(403, request=request)
            ),
            **kwargs,
        )

    monkeypatch.setattr(article_fetcher.httpx, "Client", client_factory)

    result = fetch_article("https://8.8.8.8/article")

    assert result.status == "failed"
    assert result.error_code == "http_status_403"


def test_article_fetcher_reports_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    real_client = httpx.Client

    def client_factory(**kwargs):
        def timeout_handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timed out", request=request)

        return real_client(transport=httpx.MockTransport(timeout_handler), **kwargs)

    monkeypatch.setattr(article_fetcher.httpx, "Client", client_factory)

    result = fetch_article("https://8.8.8.8/article")

    assert result.status == "failed"
    assert result.error_code == "timeout"

def test_article_fetcher_revalidates_redirect_destination(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_client = httpx.Client

    def client_factory(**kwargs):
        return real_client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    302,
                    headers={"location": "http://127.0.0.1/internal"},
                    request=request,
                )
            ),
            **kwargs,
        )

    monkeypatch.setattr(article_fetcher.httpx, "Client", client_factory)

    result = fetch_article("https://8.8.8.8/article")

    assert result.status == "blocked"
    assert result.error_code == "non_public_host"


def test_article_fetcher_enforces_response_size_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_client = httpx.Client

    def client_factory(**kwargs):
        return real_client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    200,
                    headers={"content-type": "text/html"},
                    content=b"x" * 2048,
                    request=request,
                )
            ),
            **kwargs,
        )

    monkeypatch.setattr(article_fetcher.httpx, "Client", client_factory)

    result = fetch_article("https://8.8.8.8/article", max_bytes=1024)

    assert result.status == "too_large"
    assert result.error_code == "response_too_large"

def test_article_fetcher_rejects_scheme_mismatched_ports() -> None:
    with pytest.raises(ValueError, match="unsupported_port"):
        _validate_public_http_url("https://8.8.8.8:80/article")

    with pytest.raises(ValueError, match="unsupported_port"):
        _validate_public_http_url("http://8.8.8.8:443/article")
