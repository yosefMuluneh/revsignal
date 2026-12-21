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

def test_article_fetcher_preserves_validated_redirect_destination(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_client = httpx.Client

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "8.8.8.8":
            return httpx.Response(
                302,
                headers={"location": "https://1.1.1.1/publisher-article"},
                request=request,
            )
        return httpx.Response(403, request=request)

    def client_factory(**kwargs):
        return real_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(article_fetcher.httpx, "Client", client_factory)

    result = fetch_article("https://8.8.8.8/google-wrapper")

    assert result.error_code == "http_status_403"
    assert result.final_url == "https://1.1.1.1/publisher-article"
