from datetime import date

from app.research.ranking import parse_published_date, score_search_result
from app.research.schemas import SourceResult


def make_result(
    url: str,
    title: str,
    snippet: str,
    published_at: str | None = "Dec 10, 2026",
) -> SourceResult:
    return SourceResult(
        url=url,
        title=title,
        snippet=snippet,
        published_at=published_at,
    )


def test_parse_published_date_supports_absolute_and_relative_dates() -> None:
    today = date(2026, 12, 17)

    assert parse_published_date("Nov 17, 2026", today) == date(2026, 11, 17)
    assert parse_published_date("2 weeks ago", today) == date(2026, 12, 3)
    assert parse_published_date(None, today) is None


def test_relevance_ranking_prefers_launches_and_partnerships() -> None:
    objective = "recent product launches and expansion signals"
    relevant = make_result(
        "https://news.example.com/microsoft-launch",
        "Microsoft announces new AI product launch",
        "Microsoft expands availability of its new product.",
    )
    generic = make_result(
        "https://www.microsoft.com/en-us",
        "Microsoft - AI, Cloud, Productivity, Computing",
        "Explore Microsoft products and services.",
    )

    relevant_score = score_search_result(relevant, "Microsoft", objective, date(2026, 12, 17))
    generic_score = score_search_result(generic, "Microsoft", objective, date(2026, 12, 17))

    assert relevant_score is not None
    assert generic_score is None or relevant_score > generic_score


def test_relevance_filter_rejects_support_questions() -> None:
    support_result = make_result(
        "https://learn.microsoft.com/en-us/answers/questions/123",
        "Teams app not working",
        "Question about an error and troubleshooting.",
    )

    assert (
        score_search_result(
            support_result,
            "Microsoft",
            "recent product launches and expansion signals",
            date(2026, 12, 17),
        )
        is None
    )


def test_recent_objective_rejects_known_stale_publication_dates() -> None:
    stale = make_result(
        "https://news.example.com/old-launch",
        "Microsoft launched a new product",
        "Microsoft announced a product launch.",
        "Feb 19, 2025",
    )

    assert (
        score_search_result(
            stale,
            "Microsoft",
            "recent product launches",
            date(2026, 12, 17),
        )
        is None
    )


def test_unknown_publication_date_is_retained_with_lower_confidence() -> None:
    dated = make_result(
        "https://news.example.com/launch",
        "Microsoft announces product launch",
        "Microsoft expands its new product.",
        "Dec 10, 2026",
    )
    undated = make_result(
        "https://news.example.com/undated-launch",
        "Microsoft announces product launch",
        "Microsoft expands its new product.",
        None,
    )

    dated_score = score_search_result(
        dated, "Microsoft", "recent product launches", date(2026, 12, 17)
    )
    undated_score = score_search_result(
        undated, "Microsoft", "recent product launches", date(2026, 12, 17)
    )

    assert dated_score is not None
    assert undated_score is not None
    assert dated_score > undated_score
