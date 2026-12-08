"""Golden-set scoring is pure pandas: exercised here without a model."""

import pandas as pd

from review_intelligence.evaluation import evaluate, load_golden, write_report

SUMMARY = pd.DataFrame([
    {"Review ID": "R1", "Overall Sentiment": "Mixed", "Rating Consistency": "Consistent", "Status": "Success"},
    {"Review ID": "R2", "Overall Sentiment": "Positive", "Rating Consistency": "Mismatch", "Status": "Success"},
    {"Review ID": "R3", "Overall Sentiment": None, "Rating Consistency": None, "Status": "Failed"},
])
ATTRIBUTES = pd.DataFrame([
    {"Review ID": "R1", "Attribute": "Staff Behaviour", "Parent Attribute": "Service", "Sentiment": "Positive"},
    {"Review ID": "R1", "Attribute": "Waiting Time", "Parent Attribute": "Service", "Sentiment": "Negative"},
    {"Review ID": "R1", "Attribute": "Pricing", "Parent Attribute": "Value", "Sentiment": "Negative"},
    {"Review ID": "R2", "Attribute": "Taste", "Parent Attribute": "Food", "Sentiment": "Positive"},
])
GOLDEN = {
    "R1": {"sentiment": "Mixed", "attributes": {"Staff Behaviour": "Positive", "Service": "Mixed", "Pricing|Charges": "Positive", "Cleanliness": "Negative"}},
    "R2": {"sentiment": "Negative|Mixed", "attributes": {"Food": "Positive"}},
    "R3": {"status": "Failed"},
    "R4": {"sentiment": "Positive"},
}


def test_metrics_and_misses() -> None:
    report = evaluate(SUMMARY, ATTRIBUTES, GOLDEN)
    m = report.metrics
    assert m["reviews_scored"] == 3 and m["sentiment_accuracy"] == 0.5  # R1 ok, R2 wrong; R3 has no expectation
    assert m["attribute_recall"] == 0.8  # 4 of 5 expected attributes found (Cleanliness missing)
    assert m["attribute_sentiment_accuracy"] == 0.75  # Pricing found but Negative, expected Positive
    assert m["status_accuracy"] == 1.0 and m["rating_consistent_rate"] == 0.5
    assert "R4: missing from the output" in report.misses
    assert "R1: Cleanliness (Negative) not found" in report.misses
    assert "R1: Pricing: Negative, expected Positive" in report.misses
    assert "R2: sentiment Positive, expected Negative|Mixed" in report.misses
    assert m["misses"] == len(report.misses) == 4


def test_parent_group_with_two_sentiments_counts_as_mixed() -> None:
    report = evaluate(SUMMARY, ATTRIBUTES, {"R1": {"attributes": {"Service": "Mixed"}}})
    assert report.metrics["attribute_recall"] == 1.0 and report.metrics["attribute_sentiment_accuracy"] == 1.0


def test_report_files(tmp_path) -> None:
    (tmp_path / "golden.yaml").write_text("R1:\n  sentiment: Mixed\nR9: ~\n", encoding="utf-8")
    golden = load_golden(tmp_path / "golden.yaml")
    assert golden["R9"] == {}
    path = write_report(evaluate(SUMMARY, ATTRIBUTES, golden), tmp_path / "out", "run.xlsx")
    text = path.read_text(encoding="utf-8")
    assert "| sentiment accuracy | 100.0% |" in text and "R9: missing from the output" not in text
    assert (tmp_path / "out" / "report.json").exists()
    assert "| R1 | Success | Mixed (Mixed) | 0 / 3 | - |" in text
