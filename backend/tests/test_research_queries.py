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
    assert queries[0].startswith("site:microsoft.com")
    assert "after:2025-12-17" in queries[0]
    assert any("investment OR expansion" in query for query in queries)
    assert any("partnership OR customer" in query for query in queries)
    assert all("after:2025-12-17" in query for query in queries)


def test_query_limit_is_bounded() -> None:
    queries = build_research_queries(
        "Microsoft",
        "microsoft.com",
        "recent product launches",
        limit=2,
        today=date(2026, 12, 17),
    )
    assert len(queries) == 2
