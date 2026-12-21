from datetime import date

from app.research.queries import build_research_queries


def test_queries_cover_company_owned_launches_expansion_and_partnerships() -> None:
    queries = build_research_queries(
        "Microsoft",
        "microsoft.com",
        "recent product launches and expansion signals",
        today=date(2026, 12, 17),
    )
    assert len(queries) == 4
    assert "Microsoft microsoft.com" in queries[0]
    assert "official company announcements" in queries[0]
    assert any("investment expansion data center capacity" in query for query in queries)
    assert any("partnerships customers contracts deployments" in query for query in queries)
    # Avoid search operators that cause Serper to return opaque Google redirect URLs.
    assert all("site:" not in query for query in queries)
    assert all("after:" not in query for query in queries)
    assert all(" OR " not in query for query in queries)
    assert all(" since December 2025" in query for query in queries)


def test_query_limit_is_bounded() -> None:
    queries = build_research_queries(
        "Microsoft",
        "microsoft.com",
        "recent product launches",
        limit=2,
        today=date(2026, 12, 17),
    )
    assert len(queries) == 2
