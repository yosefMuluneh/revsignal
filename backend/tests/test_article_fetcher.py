from __future__ import annotations

import socket

import pytest

from app.research.article_fetcher import _validate_public_http_url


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
