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



def test_social_media_results_are_excluded_even_when_they_mention_a_launch() -> None:
    social = make_result(
        "https://www.linkedin.com/posts/example_microsoft-launch",
        "Microsoft announces major product launch",
        "Microsoft launched a new enterprise product.",
    )
    assert (
        score_search_result(
            social, "Microsoft", "recent product launches", date(2026, 12, 17),
            company_domain="microsoft.com",
        )
        is None
    )


def test_official_company_sources_receive_authority_bonus() -> None:
    official = make_result(
        "https://blogs.microsoft.com/2026/11/01/azure-expansion",
        "Microsoft announces Azure expansion",
        "Microsoft will expand Azure infrastructure with new capacity.",
    )
    external = make_result(
        "https://news.example.org/microsoft-azure-expansion",
        "Microsoft announces Azure expansion",
        "Microsoft will expand Azure infrastructure with new capacity.",
    )
    official_score = score_search_result(
        official, "Microsoft", "recent expansion", date(2026, 12, 17),
        company_domain="microsoft.com",
    )
    external_score = score_search_result(
        external, "Microsoft", "recent expansion", date(2026, 12, 17),
        company_domain="microsoft.com",
    )
    assert official_score is not None
    assert external_score is not None
    assert official_score > external_score


def test_external_customer_partnership_announcement_remains_eligible() -> None:
    customer = make_result(
        "https://investors.example.org/press/microsoft-partnership",
        "Example Corp and Microsoft announce strategic partnership",
        "The agreement will deploy Microsoft's cloud infrastructure across the business.",
    )
    assert (
        score_search_result(
            customer, "Microsoft", "recent partnerships", date(2026, 12, 17),
            company_domain="microsoft.com",
        )
        is not None
    )


def test_monthly_partner_announcement_indexes_are_rejected() -> None:
    monthly_index = make_result(
        "https://learn.microsoft.com/en-us/partner-center/announcements/2026-november",
        "November 2026 announcements - Partner Center",
        "November 2026 announcements for Microsoft Partner Center including new "
        "capabilities, promotions, offers, markets, or changes to existing offers.",
    )
    assert (
        score_search_result(
            monthly_index, "Microsoft", "recent product launches and expansion signals",
            date(2026, 12, 17), company_domain="microsoft.com",
        )
        is None
    )


def test_event_roundups_and_partner_benefit_pages_are_rejected() -> None:
    ignite_roundup = make_result(
        "https://partner.microsoft.com/en-nl/blog/article/ignite-2026-benefits-blog",
        "Turn Microsoft Ignite announcements into your next growth opportunity",
        "Explore new benefits, designations, specializations, and incentives announced "
        "at Microsoft Ignite to build capability, differentiate, and grow.",
    )
    assert (
        score_search_result(
            ignite_roundup, "Microsoft", "recent product launches and expansion signals",
            date(2026, 12, 17), company_domain="microsoft.com",
        )
        is None
    )


def test_event_recap_is_penalized_and_snippet_is_required() -> None:
    recap = make_result(
        "https://developer.microsoft.com/blog/build-recap",
        "Microsoft Build 2026 recap: launches and top sessions",
        "Catch up on Microsoft's event recap and top sessions.",
    )
    no_snippet = make_result(
        "https://news.example.org/microsoft-launch",
        "Microsoft announces product launch",
        "",
    )
    recap_score = score_search_result(
        recap, "Microsoft", "recent product launches", date(2026, 12, 17),
        company_domain="microsoft.com",
    )
    assert recap_score is None
    assert (
        score_search_result(
            no_snippet, "Microsoft", "recent product launches", date(2026, 12, 17)
        )
        is None
    )

def test_external_results_must_explicitly_mention_target_company() -> None:
    unrelated = make_result(
        "https://openai.com/index/openai-launches-the-deployment-company/",
        "OpenAI launches the OpenAI Deployment Company",
        "The partnership can help customers identify and build AI systems, "
        "redesign workflows, and drive adoption across teams.",
    )
    assert (
        score_search_result(
            unrelated, "Microsoft", "recent product launches and expansion signals",
            date(2026, 12, 17), company_domain="microsoft.com",
        )
        is None
    )


def test_live_event_coverage_is_excluded_as_a_roundup() -> None:
    live_blog = make_result(
        "https://www.tomsguide.com/news/live/microsoft-build-2026",
        "Biggest Microsoft Build 2026 announcements — agentic AI",
        "All the big news from Microsoft's AI-focused event. Microsoft IQ is now available.",
    )
    assert (
        score_search_result(
            live_blog, "Microsoft", "recent product launches and expansion signals",
            date(2026, 12, 17), company_domain="microsoft.com",
        )
        is None
    )



def test_generic_partner_benefits_pages_are_rejected() -> None:
    benefits = make_result(
        "https://partner.microsoft.com/ar-sa/partnership/partner-benefits-packages-benefits",
        "Partner benefits packages",
        "New partner benefits announced at Microsoft Ignite. We've added more "
        "discounted AI licenses across all partner benefits packages at no additional cost.",
        "Nov 20, 2026",
    )
    assert (
        score_search_result(
            benefits, "Microsoft", "recent product launches and expansion signals",
            date(2026, 12, 17), company_domain="microsoft.com",
        )
        is None
    )


def test_external_strategy_commentary_without_a_concrete_event_is_rejected() -> None:
    commentary = make_result(
        "https://enkiai.com/ai-infrastructure/pax-silica-ai-supply-chain/",
        "Nvidia Semiconductors 2026, 35-Nation Alliance with Microsoft",
        "Microsoft's Diversification and Infrastructure Investment. Microsoft is "
        "securing its position by providing the Azure cloud infrastructure for AI.",
        "Oct 22, 2026",
    )
    assert (
        score_search_result(
            commentary, "Microsoft", "recent product launches and expansion signals",
            date(2026, 12, 17), company_domain="microsoft.com",
        )
        is None
    )


def test_company_blog_homepage_is_not_accepted_as_an_article_source() -> None:
    homepage = make_result(
        "https://news.microsoft.com/signal/home/",
        "Microsoft Signal Blog",
        "Microsoft and Databricks are expanding their decade-long partnership into the 2030s.",
        "Aug 13, 2026",
    )
    assert (
        score_search_result(
            homepage, "Microsoft", "recent product launches and expansion signals",
            date(2026, 12, 17), company_domain="microsoft.com",
        )
        is None
    )


def test_external_product_availability_signal_remains_eligible() -> None:
    availability = make_result(
        "https://www.channeldive.com/news/microsoft-e7-push/820407/",
        "Partners pick up on mixed customer signals amid Microsoft's E7 push",
        "Microsoft made its E7 software bundle generally available May 1, 2026. "
        "Clients are intrigued by the product but not rushing to it.",
        "May 15, 2026",
    )
    assert (
        score_search_result(
            availability, "Microsoft", "recent product launches and expansion signals",
            date(2026, 12, 17), company_domain="microsoft.com",
        )
        is not None
    )


def test_excludes_generic_partner_benefit_updates() -> None:
    result = make_result(
        "https://partner.microsoft.com/en-us/blog/article",
        "Expanded partner benefits are now available: What's new",
        "Expanded February 2026 updates to Microsoft AI Cloud Partner Program benefits.",
    )

    assert score_search_result(
        result,
        "Microsoft",
        "recent product launches and expansion signals",
        today=date(2026, 12, 21),
        company_domain="microsoft.com",
    ) is None


def test_excludes_community_reposts_from_source_candidates() -> None:
    result = make_result(
        "https://community.databricks.com/t5/community-articles/example/td-p/123",
        "Databricks & Microsoft Expand Partnership to 2030s",
        "Hi Community, Databricks and Microsoft just announced a major expansion "
        "of their strategic partnership.",
        "Jul 23, 2026",
    )

    assert score_search_result(
        result,
        "Microsoft",
        "recent product launches and expansion signals",
        today=date(2026, 12, 21),
        company_domain="microsoft.com",
    ) is None


def test_rejects_generic_partner_benefits_landing_page() -> None:
    result = make_result(
        "https://partner.microsoft.com/en-us/partnership/benefits",
        "Partner benefits packages",
        "New partner benefits announced at Microsoft Ignite.",
    )

    assert (
        score_search_result(
            result,
            "Microsoft",
            "recent product launches and expansion signals",
            date(2026, 12, 21),
            company_domain="microsoft.com",
        )
        is None
    )
