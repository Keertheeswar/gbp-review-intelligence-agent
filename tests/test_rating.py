from dataclasses import replace

from conftest import FakeLLM

from review_intelligence.analyzer import ReviewAnalyzer
from review_intelligence.rating import rating_consistency, sentiment_from_rating


def test_sentiment_from_rating_bands() -> None:
    assert sentiment_from_rating(None) == ""
    assert sentiment_from_rating(1) == sentiment_from_rating(2) == "Negative"
    assert sentiment_from_rating(3) == sentiment_from_rating(3.5) == "Neutral"
    assert sentiment_from_rating(4) == sentiment_from_rating(5) == "Positive"


def test_rating_consistency_flags_contradictions_only() -> None:
    assert rating_consistency(1, "Positive") == "Mismatch"  # sarcasm or mis-tapped stars
    assert rating_consistency(5, "Negative") == "Mismatch"
    assert rating_consistency(5, "Positive") == "Consistent"
    assert rating_consistency(1, "Mixed") == "Consistent"
    assert rating_consistency(3, "Negative") == "Consistent"  # 3 stars is ambiguous, never flagged
    assert rating_consistency(None, "Positive") == "N/A"
    assert rating_consistency(4, "") == "N/A"


def test_rating_only_review_gets_partial_sentiment_without_llm(taxonomy, level1, level2, review) -> None:
    llm = FakeLLM(level1=level1, level2=level2)
    result = ReviewAnalyzer(llm, taxonomy).analyze(replace(review, review_text="", star_rating=5))
    assert result.status == "Partial" and llm.calls == []
    assert result.review_level.overall_sentiment == "Positive"
    assert result.review_level.overall_confidence == 0.5
    assert result.attributes == [] and "star rating only" in result.error
    assert result.rating_consistency == "Consistent"


def test_empty_review_without_rating_fails(taxonomy, level1, level2, review) -> None:
    result = ReviewAnalyzer(FakeLLM(level1=level1, level2=level2), taxonomy).analyze(replace(review, review_text="", star_rating=None))
    assert result.status == "Failed" and result.review_level is None


def test_analysis_reports_rating_mismatch(taxonomy, level1, level2, review) -> None:
    result = ReviewAnalyzer(FakeLLM(level1=level1, level2=level2), taxonomy).analyze(replace(review, star_rating=5))
    assert result.review_level.overall_sentiment == "Mixed"
    assert result.rating_sentiment == "Positive" and result.rating_consistency == "Consistent"
    positive = level1.model_copy(update={"overall_sentiment": "Positive"})
    result = ReviewAnalyzer(FakeLLM(level1=positive, level2=level2), taxonomy).analyze(replace(review, star_rating=1))
    assert result.rating_consistency == "Mismatch"
