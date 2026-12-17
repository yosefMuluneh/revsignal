from datetime import date

from app.research.normalization import canonicalize_url, extract_domain
from app.research.queries import build_research_queries


def test_canonicalize_url_removes_tracking_and_fragment() -> None:
    assert (
        canonicalize_url("https://www.Example.com/news/?utm_source=x&b=2#top")
        == "https://example.com/news?b=2"
    )


def test_canonicalize_url_preserves_meaningful_query() -> None:
    assert (
        canonicalize_url("https://example.com/search?q=revsignal")
        == "https://example.com/search?q=revsignal"
    )


def test_extract_domain() -> None:
    assert extract_domain("https://www.example.com/path") == "www.example.com"


def test_query_builder_uses_domain_scope_then_broadens_search() -> None:
    queries = build_research_queries(
        "Acme", "acme.com", "new market entry", limit=4, today=date(2026, 12, 17)
    )

    assert len(queries) == 4
    assert queries[0].startswith('site:acme.com "Acme"')
    assert '"Acme"' in queries[1]
    assert all("site:acme.com" not in query for query in queries[1:])


def test_recent_objective_adds_date_window_to_every_query() -> None:
    queries = build_research_queries(
        "Acme",
        "acme.com",
        "recent product launches",
        limit=4,
        today=date(2026, 12, 17),
    )

    assert len(queries) == 4
    assert all("after:2025-12-17" in query for query in queries)


def test_query_builder_respects_limit_without_domain() -> None:
    queries = build_research_queries("Acme", None, "company growth", limit=2)

    assert len(queries) == 2
    assert all("site:" not in query for query in queries)
