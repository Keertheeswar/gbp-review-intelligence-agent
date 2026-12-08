from dataclasses import replace

from conftest import FakeLLM

from review_intelligence.analyzer import ReviewAnalyzer
from review_intelligence.llm import LLMError
from review_intelligence.schemas import AttributeLevelResult, AttributeSentiment


def test_successful_two_level_analysis(taxonomy, level1, level2, review) -> None:
    llm = FakeLLM(level1=level1, level2=level2)
    result = ReviewAnalyzer(llm, taxonomy).analyze(review)

    assert result.status == "Success" and result.error == ""
    assert result.review_level.overall_sentiment == "Mixed"
    assert result.category_display == "Hospital / Healthcare"
    assert [a.attribute.name for a in result.attributes] == ["Staff Behaviour", "Service Quality", "Cleanliness", "Pricing"]
    assert [a.sentiment.sentiment for a in result.attributes] == ["Positive", "Positive", "Negative", "Negative"]
    # "staff behaviour" was mapped back to the configured attribute (canonical name, parent, id)
    staff = result.attributes[0].attribute
    assert staff.parent == "Service" and staff.id == "staff_behaviour"
    # "Service Quality" and "Pricing" are not configured for healthcare -> kept with the model's own group
    assert result.attributes[1].attribute.parent == "Service"
    assert len(llm.calls) == 2


def test_second_prompt_lists_configured_and_custom_attributes(taxonomy, level1, level2, review) -> None:
    llm = FakeLLM(level1=level1, level2=level2)
    ReviewAnalyzer(llm, taxonomy).analyze(replace(review, custom_attributes=("Parking",)))
    _, user_prompt, _ = llm.calls[1]
    assert "- Doctor Expertise (group: Clinical)" in user_prompt
    assert "- Medicine Availability (group: Brand Specific)" in user_prompt  # brand config
    assert "- Parking (group: Custom)" in user_prompt  # per-review custom attribute
    assert level1.customer_experience in user_prompt  # level-1 context feeds level 2


def test_empty_review_without_rating_fails_without_calling_llm(taxonomy, level1, level2, review) -> None:
    llm = FakeLLM(level1=level1, level2=level2)
    result = ReviewAnalyzer(llm, taxonomy).analyze(replace(review, review_text="   ", star_rating=None))
    assert result.status == "Failed" and "empty" in result.error
    assert llm.calls == []


def test_review_level_failure_marks_failed(taxonomy, level2, review) -> None:
    llm = FakeLLM(level1=LLMError("model unavailable"), level2=level2)
    result = ReviewAnalyzer(llm, taxonomy).analyze(review)
    assert result.status == "Failed"
    assert "Review-level analysis failed: model unavailable" in result.error
    assert result.review_level is None and result.attributes == []


def test_attribute_level_failure_marks_partial(taxonomy, level1, review) -> None:
    llm = FakeLLM(level1=level1, level2=LLMError("timeout"))
    result = ReviewAnalyzer(llm, taxonomy).analyze(review)
    assert result.status == "Partial"
    assert result.review_level is not None and result.attributes == []
    assert "Attribute-level analysis failed" in result.error


def test_unmentioned_attributes_are_not_invented(taxonomy, level1, review) -> None:
    llm = FakeLLM(level1=level1, level2=AttributeLevelResult(attributes=[]))
    result = ReviewAnalyzer(llm, taxonomy).analyze(review)
    assert result.status == "Success" and result.attributes == []


def test_new_attribute_from_model_gets_other_parent(taxonomy, level1, review) -> None:
    new_attr = AttributeSentiment(
        attribute="parking space", parent_attribute="", sentiment="negative", confidence=0.7,
        customer_feedback="No parking", evidence="no parking at all", importance="low",
    )
    llm = FakeLLM(level1=level1, level2=AttributeLevelResult(attributes=[new_attr]))
    result = ReviewAnalyzer(llm, taxonomy).analyze(review)
    attribute, sentiment = result.attributes[0].attribute, result.attributes[0].sentiment
    assert attribute.name == "Parking Space" and attribute.parent == "Other" and attribute.id == "parking_space"
    assert sentiment.sentiment == "Negative" and sentiment.importance == "Low"  # case normalised by the schema


def test_analyze_many_preserves_order_and_isolates_failures(taxonomy, level1, level2, review) -> None:
    reviews = [review, replace(review, review_id="R102", review_text="", star_rating=None), replace(review, review_id="R103")]
    seen: list[str] = []
    results = ReviewAnalyzer(FakeLLM(level1=level1, level2=level2), taxonomy).analyze_many(
        reviews, workers=3, on_progress=lambda done, total, r: seen.append(r.review.review_id)
    )
    assert [r.review.review_id for r in results] == ["R101", "R102", "R103"]
    assert [r.status for r in results] == ["Success", "Failed", "Success"]
    assert sorted(seen) == ["R101", "R102", "R103"]


def test_attribute_list_must_be_present() -> None:
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        AttributeLevelResult.model_validate_json("{}")  # omitted key is rejected (and retried by the client)
    assert AttributeLevelResult.model_validate_json('{"attributes": []}').attributes == []
