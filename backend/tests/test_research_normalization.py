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


def test_query_builder_respects_domain_and_limit() -> None:
    queries = build_research_queries("Acme", "acme.com", "new market entry", limit=2)
    assert len(queries) == 2
    assert all("site:acme.com" in query for query in queries)
    assert '"Acme"' in queries[0]
