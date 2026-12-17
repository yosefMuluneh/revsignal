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


def test_ignores_search_snippet_that_is_only_a_truncated_claim() -> None:
    text = (
        "Through the partnership, Wesfarmers will expand its adoption of Microsoft's "
        "AI, data, and cloud technologies including the Microsoft Cloud, Azure OpenAI ..."
    )

    assert extract_signals(text, "search_snippet") == []



def test_classifies_customer_adoption_expansion_over_partnership_context() -> None:
    text = (
        "Through the partnership, Wesfarmers will expand its adoption of "
        "Microsoft's AI, data, and cloud technologies."
    )

    signals = extract_signals(text, "article_text")

    assert len(signals) == 1
    assert signals[0].category == "expansion"
    assert signals[0].polarity == "positive"


def test_classifies_power_agreement_as_partnership_with_neutral_polarity() -> None:
    text = (
        "Chevron signs 20-year power agreement with Microsoft for West Texas data center."
    )

    signals = extract_signals(text, "search_snippet")

    assert len(signals) == 1
    assert signals[0].category == "partnership"
    assert signals[0].polarity == "neutral"


def test_ignores_unicode_ellipsis_even_before_closing_quote() -> None:
    text = "Microsoft and Mistral expand their strategic partnership for enterprises…”"

    assert extract_signals(text, "search_snippet") == []
