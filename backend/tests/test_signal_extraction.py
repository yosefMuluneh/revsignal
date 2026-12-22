from app.research.signal_extractor import classify_source_authority, extract_signals


def test_extracts_product_launch_with_exact_evidence_offsets() -> None:
    text = (
        "Microsoft made its E7 software bundle generally available May 1, 2026. "
        "Customers are evaluating the new offer."
    )

    signals = extract_signals(text, "article_text")

    assert len(signals) == 1
    signal = signals[0]
    assert signal.category == "product_launch"
    assert signal.polarity == "positive"
    assert signal.claim_text == (
        "Microsoft made its E7 software bundle generally available May 1, 2026."
    )
    assert text[signal.evidence_start : signal.evidence_end] == signal.evidence_quote
    assert signal.confidence == 0.78


def test_classifies_multiple_signal_categories_from_distinct_sentences() -> None:
    text = (
        "The companies announced a multi-year strategic partnership. "
        "The provider will expand its data center capacity in the region. "
        "The company expects revenue growth next year."
    )

    signals = extract_signals(text, "article_text")

    assert [item.category for item in signals] == [
        "partnership",
        "expansion",
        "financial_performance",
    ]


def test_negative_adoption_signal_is_not_mislabeled_as_positive() -> None:
    text = (
        "Customers are not rushing to adopt the newly launched software bundle."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "product_launch"
    assert signals[0].polarity == "negative"
    assert signals[0].confidence == 0.55


def test_ignores_sentences_without_a_supported_signal_pattern() -> None:
    text = (
        "The company operates in several countries around the world. "
        "Its products are used by many organizations."
    )

    assert extract_signals(text, "article_text") == []


def test_authority_classification_is_domain_ownership_not_quality() -> None:
    assert classify_source_authority("microsoft.com", "news.microsoft.com") == "first_party"
    assert classify_source_authority("microsoft.com", "www.microsoft.com") == "first_party"
    assert classify_source_authority("microsoft.com", "databricks.com") == "third_party"
    assert classify_source_authority(None, "databricks.com") == "unknown"


def test_snippet_and_article_evidence_use_different_confidence_levels() -> None:
    sentence = "Databricks and Microsoft announced an expanded strategic partnership."

    article = extract_signals(sentence, "article_text")
    snippet = extract_signals(sentence, "search_snippet")

    assert article[0].confidence > snippet[0].confidence
    assert article[0].dedupe_key == snippet[0].dedupe_key



def test_ignores_truncated_provider_excerpt_but_keeps_complete_sentence() -> None:
    text = (
        "Today, Microsoft is announcing one of the largest single capacity additions "
        "in our history. In Pecos, Texas, we will build a new datacenter campus, "
        "expanding ..."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "capacity"
    assert signals[0].claim_text.endswith("in our history.")
    assert text[signals[0].evidence_start : signals[0].evidence_end] == (
        signals[0].evidence_quote
    )


def test_recovers_complete_customer_adoption_claim_before_snippet_truncation() -> None:
    text = (
        "Through the partnership, Wesfarmers will expand its adoption of Microsoft's "
        "AI, data, and cloud technologies including the Microsoft Cloud, Azure OpenAI ..."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "expansion"
    assert signals[0].claim_text.endswith("AI, data, and cloud technologies")
    assert text[signals[0].evidence_start : signals[0].evidence_end] == (
        signals[0].evidence_quote
    )


def test_recovers_manulife_quantified_copilot_deployment_from_snippet() -> None:
    text = (
        "Manulife will expand deployment of Microsoft 365 Copilot to more than "
        "30,000 employees ..."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "expansion"
    assert "30,000 employees" in signals[0].claim_text


def test_recovers_product_general_availability_from_snippet() -> None:
    text = (
        "On March 9, 2026, we introduced Microsoft 365 E7 and announced general "
        "availability of Microsoft 365 E7 and Microsoft Agent 365 on May 1, ..."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "product_launch"
    assert "general availability" in signals[0].claim_text



def test_separates_search_result_headline_from_preview_fragment() -> None:
    text = (
        "Wesfarmers and Microsoft announce multi-year strategic partnership to "
        "accelerate AI-powered innovation · Leading the shift to agentic commerce, "
        "by exploring ..."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "partnership"
    assert signals[0].claim_text == (
        "Wesfarmers and Microsoft announce multi-year strategic partnership to "
        "accelerate AI-powered innovation"
    )
    assert signals[0].evidence_quote == signals[0].claim_text
    assert text[signals[0].evidence_start : signals[0].evidence_end] == (
        signals[0].evidence_quote
    )


def test_classifies_customer_adoption_expansion_over_partnership_context() -> None:
    text = (
        "Through the partnership, Wesfarmers will expand its adoption of "
        "Microsoft's AI, data, and cloud technologies."
    )

    signals = extract_signals(text, "article_text")

    assert len(signals) == 1
    assert signals[0].category == "expansion"
    assert signals[0].polarity == "positive"


def test_classifies_data_center_power_agreement_as_capacity_with_neutral_polarity() -> None:
    text = (
        "Chevron signs 20-year power agreement with Microsoft for West Texas data center."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "capacity"
    assert signals[0].polarity == "neutral"


def test_ignores_unicode_ellipsis_even_before_closing_quote() -> None:
    text = "Microsoft and Mistral expand their strategic partnership for…”"

    assert extract_signals(text, "search_snippet") == []

def test_ignores_release_notes_instructions_and_navigation_text() -> None:
    text = (
        "Try this: Open the Microsoft 365 admin center and locate your ServiceNow connector. "
        "Read more on the proven business value of the partnership on the company blog. "
        "Why: Organizations often need to update URL settings after deployment."
    )

    assert extract_signals(text, "article_text") == []


def test_ignores_generic_corporate_boilerplate_and_promotional_copy() -> None:
    text = (
        "About 3M 3M is focused on transforming industries around the world. "
        "Our multi-disciplinary team is working to solve tough customer problems."
    )

    assert extract_signals(text, "article_text") == []


def test_classifies_extended_partnership_as_partnership_not_investment() -> None:
    text = (
        "Databricks and Microsoft announced an expansion of their decade-long "
        "strategic partnership, extending into the 2030s."
    )

    signals = extract_signals(text, "article_text")

    assert len(signals) == 1
    assert signals[0].category == "partnership"
    assert signals[0].polarity == "positive"


def test_classifies_customer_infrastructure_adoption_as_customer_win() -> None:
    text = (
        "Microsoft will deploy 3M's proprietary optical technology in Azure data centers."
    )

    signals = extract_signals(text, "article_text")

    assert len(signals) == 1
    assert signals[0].category == "customer_win"


def test_does_not_treat_newly_launched_business_unit_as_product_launch() -> None:
    text = (
        "A specific example involves the newly launched Microsoft Frontier Company "
        "deploying engineers to help 3M automate customer orders."
    )

    assert extract_signals(text, "article_text") == []


def test_clarity_access_expansion_is_not_mislabeled_as_product_launch() -> None:
    text = (
        "Microsoft Clarity launched AI Visibility to select customers and is now "
        "expanding access."
    )

    signals = extract_signals(text, "article_text")

    assert len(signals) == 1
    assert signals[0].category == "expansion"



def test_classifies_limited_product_adoption_as_negative() -> None:
    text = (
        "Customer adoption of Microsoft's newly launched E7 software bundle may be "
        "limited by a proliferation of AI agents and their wallets."
    )

    signals = extract_signals(text, "article_text")

    assert len(signals) == 1
    assert signals[0].category == "product_launch"
    assert signals[0].polarity == "negative"


def test_splits_press_release_bullets_and_dateline_into_separate_claims() -> None:
    text = (
        "- Databricks and Microsoft extend strategic partnership through the 2030s "
        "to scale enterprise AI - Databricks deepens its bet on Azure, growing its "
        "use of Azure Databricks - Databricks increases its use of Microsoft Azure "
        "Cobalt to improve performance REDMOND, WA and SAN FRANCISCO, CA — "
        "July 23, 2026 — Databricks and Microsoft today announced an expansion "
        "of their decade-long strategic partnership, extending into the 2030s."
    )

    signals = extract_signals(text, "article_text")

    assert len(signals) >= 3
    assert all(
        text[item.evidence_start : item.evidence_end] == item.evidence_quote
        for item in signals
    )
    assert not any("REDMOND, WA" in item.claim_text for item in signals)


def test_ignores_vague_retrospective_investment_statement() -> None:
    text = (
        "Continued investment is evident from our recent announcements with "
        "Microsoft at Data + AI Summit in June."
    )

    assert extract_signals(text, "article_text") == []


def test_extracts_complete_advisor_assistant_launch_before_truncated_preview() -> None:
    text = (
        "Manulife launches new Advisor AI Assistant, expanding AI-enabled ..."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "product_launch"
    assert signals[0].claim_text == "Manulife launches new Advisor AI Assistant"
    assert text[signals[0].evidence_start : signals[0].evidence_end] == (
        signals[0].evidence_quote
    )


def test_recognizes_partnership_extending_company_strategy_as_partnership_signal() -> None:
    text = (
        "This partnership extends Microsoft's Sovereign Cloud approach by "
        "combining Mistral's frontier models with Microsoft's security."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "partnership"
    assert signals[0].polarity == "positive"

def test_google_redirect_domains_have_unknown_source_authority() -> None:
    assert classify_source_authority("microsoft.com", "www.google.com") == "unknown"


def test_ignores_community_post_partnership_snippet() -> None:
    text = (
        "Hi Community, Databricks and Microsoft just announced a major expansion "
        "of their strategic partnership extending through the 2030s: -"
    )

    assert extract_signals(text, "search_snippet") == []


def test_drops_truncated_duplicate_launch_sentence_from_snippet() -> None:
    text = (
        "Microsoft Advertising Launches AI Content Transparency Controls. "
        "On November 19, 2026, Microsoft Advertising announced the general "
        "availability of AI Content ..."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "product_launch"
    assert signals[0].claim_text == (
        "Microsoft Advertising Launches AI Content Transparency Controls."
    )
    assert text[signals[0].evidence_start : signals[0].evidence_end] == (
        signals[0].evidence_quote
    )

def test_ignores_copilot_release_note_navigation_expansion() -> None:
    text = (
        "Users can still expand the full research report for additional context. "
        "- Expand detailed research sections to review stakeholders and risks."
    )

    assert extract_signals(text, "article_text") == []


def test_ignores_markdown_list_navigation_instructions() -> None:
    text = (
        "* Expand detailed research sections to review stakeholders and risks. "
        "2. Expand the full report to see additional context."
    )

    assert extract_signals(text, "article_text") == []


def test_ignores_generic_release_notes_page_description() -> None:
    text = (
        "This page lists the latest features and improvements for Microsoft 365 Copilot. "
        "It includes changes that are generally available and specific to each platform."
    )

    assert extract_signals(text, "article_text") == []


def test_extracts_researcher_export_format_announcement() -> None:
    text = (
        "We are introducing new output formats in the Researcher Agent that will allow "
        "users to export and consume generated reports in their preferred formats."
    )

    signals = extract_signals(text, "article_text")

    assert len(signals) == 1
    assert signals[0].category == "product_launch"
    assert signals[0].polarity == "positive"


def test_extracts_project_manager_basic_plan_availability() -> None:
    text = (
        "Project Manager agent now provides automated status reports for basic plans. "
        "The feature is now available to basic plan users."
    )

    signals = extract_signals(text, "article_text")

    assert len(signals) == 1
    assert signals[0].category == "product_launch"
    assert signals[0].polarity == "positive"


def test_strips_release_note_web_heading_from_signal_evidence() -> None:
    text = (
        "- PMA status report for basic plans [Web] PMA status report is a new feature "
        "for plans; the feature is now available to basic plan users. "
        "- Use Sales skills in Copilot Cowork [Web] The Dynamics 365 Sales plugin "
        "is installed by default in Copilot Cowork."
    )

    signals = extract_signals(text, "article_text")

    assert len(signals) == 2
    assert all("[Web]" not in item.claim_text for item in signals)
    assert all(
        text[item.evidence_start:item.evidence_end] == item.evidence_quote
        for item in signals
    )
    assert signals[0].polarity == "positive"
    assert signals[1].polarity == "positive"


def test_recovers_mistral_partnership_claim_before_truncated_preview() -> None:
    text = (
        "This partnership extends Microsoft's Sovereign Cloud approach by combining "
        "Mistral's frontier models with Microsoft's security, compliance and cloud-to-edge ..."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "partnership"
    assert "security, compliance" in signals[0].claim_text
    assert "cloud-to-edge" not in signals[0].claim_text
    assert text[signals[0].evidence_start : signals[0].evidence_end] == (
        signals[0].evidence_quote
    )


def test_splits_semicolon_separated_search_preview_fragments() -> None:
    text = (
        "Microsoft launches agentic security platform designed to combat AI-based attacks; "
        "Microsoft on Monday announced the launch of Project Perception; The company ..."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 2
    assert signals[0].claim_text == (
        "Microsoft launches agentic security platform designed to combat AI-based attacks"
    )
    assert signals[1].claim_text == (
        "Microsoft on Monday announced the launch of Project Perception"
    )
    for signal in signals:
        assert text[signal.evidence_start : signal.evidence_end] == signal.evidence_quote


def test_classifies_azure_footprint_launch_as_expansion() -> None:
    text = (
        "The launch extends Microsoft's global Azure footprint, "
        "which now spans more than 70 regions across 33 countries."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "expansion"


def test_classifies_datacenter_land_purchase_as_investment() -> None:
    text = (
        "Microsoft announces intent to expand its datacenter footprint after "
        "purchasing approximately 3,200 acres in Wyoming for future development."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "investment"
    assert text[signals[0].evidence_start : signals[0].evidence_end] == (
        signals[0].evidence_quote
    )
