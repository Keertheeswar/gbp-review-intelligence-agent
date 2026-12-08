from pathlib import Path

import pandas as pd
import pytest
from conftest import FakeLLM

from review_intelligence.aggregate import attributes_by_location, recurring_attributes
from review_intelligence.analyzer import ReviewAnalyzer
from review_intelligence.excel_io import (
    ATTRIBUTE_SHEET,
    LOCATION_SHEET,
    RECURRING_SHEET,
    SUMMARY_SHEET,
    read_reviews,
    write_results,
)


def _write_input(path: Path, rows: list[dict]) -> Path:
    pd.DataFrame(rows).to_excel(path, index=False)
    return path


def test_read_reviews_is_tolerant_to_header_case_and_blank_cells(tmp_path: Path) -> None:
    path = _write_input(tmp_path / "in.xlsx", [
        {"REVIEW ID ": "R1", "review text": "Good", "Star Rating": 5, "Custom Attributes": "Parking, Wifi"},
        {"REVIEW ID ": "R2", "review text": "Bad", "Star Rating": "n/a", "Custom Attributes": None},
    ])
    reviews = read_reviews(path)
    assert reviews[0].review_id == "R1" and reviews[0].star_rating == 5.0
    assert reviews[0].custom_attributes == ("Parking", "Wifi")
    assert reviews[1].star_rating is None and reviews[1].custom_attributes == ()
    assert reviews[1].brand_name == ""  # optional column absent -> empty string


def test_read_reviews_requires_mandatory_columns(tmp_path: Path) -> None:
    path = _write_input(tmp_path / "bad.xlsx", [{"Review ID": "R1", "Comment": "x"}])
    with pytest.raises(ValueError, match="review text"):
        read_reviews(path)


def test_sample_input_file_is_valid(sample_input_path: Path) -> None:
    reviews = read_reviews(sample_input_path)
    assert len(reviews) >= 10
    assert any(not r.review_text for r in reviews), "sample should include an empty review to show error handling"


def test_write_results_produces_four_sheets(tmp_path: Path, taxonomy, level1, level2, review) -> None:
    analyses = ReviewAnalyzer(FakeLLM(level1=level1, level2=level2), taxonomy).analyze_many([review])
    out = tmp_path / "out.xlsx"
    write_results(analyses, out)

    sheets = pd.read_excel(out, sheet_name=None)
    assert list(sheets) == [SUMMARY_SHEET, ATTRIBUTE_SHEET, RECURRING_SHEET, LOCATION_SHEET]

    summary = sheets[SUMMARY_SHEET]
    assert summary.loc[0, "Overall Sentiment"] == "Mixed" and summary.loc[0, "Status"] == "Success"
    assert summary.loc[0, "Positive Aspects"] == "friendly staff; quick service"
    for column in ("Customer Intent", "Complaint Category", "AI Analysis", "Processing Date", "Error Details"):
        assert column in summary.columns

    attributes = sheets[ATTRIBUTE_SHEET]
    assert len(attributes) == 4  # one row per attribute, duplicate dropped
    assert set(attributes["Review ID"]) == {"R101"}
    assert list(attributes["Sentiment"]) == ["Positive", "Positive", "Negative", "Negative"]
    assert attributes.loc[2, "Recommended Improvement Area"] == "Improve cleanliness"
    assert attributes.loc[0, "Attribute ID"] == "staff_behaviour"


def test_recurring_attributes_count_sentiments(taxonomy, level1, level2, review) -> None:
    from dataclasses import replace

    analyzer = ReviewAnalyzer(FakeLLM(level1=level1, level2=level2), taxonomy)
    analyses = analyzer.analyze_many([review, replace(review, review_id="R102", business_name="Apollo Pharmacy - Adyar")])

    recurring = recurring_attributes(analyses).set_index("Attribute")
    assert recurring.loc["Cleanliness", "Mentions"] == 2
    assert recurring.loc["Cleanliness", "Negative"] == 2 and recurring.loc["Cleanliness", "Net Score"] == -1.0
    assert recurring.loc["Cleanliness", "Signal"] == "Improvement Area"
    assert recurring.loc["Staff Behaviour", "Signal"] == "Strength"

    by_location = attributes_by_location(analyses)
    assert set(by_location["Business Name"]) == {"Apollo Pharmacy - T Nagar", "Apollo Pharmacy - Adyar"}
    assert len(by_location) == 8


def test_aggregates_handle_no_attributes() -> None:
    assert recurring_attributes([]).empty and list(attributes_by_location([]).columns)[:2] == ["Business Name", "Attribute"]
