"""Excel input parsing and multi-sheet output writing."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import IO

import pandas as pd

from .aggregate import attributes_by_location, recurring_attributes
from .analyzer import ReviewAnalysis, ReviewInput

# Input column names are matched case-insensitively after trimming whitespace.
INPUT_COLUMNS = {
    "review id": "review_id",
    "review text": "review_text",
    "brand name": "brand_name",
    "business name": "business_name",
    "business category": "business_category",
    "business description": "business_description",
    "star rating": "star_rating",
    "language": "language",
    "custom attributes": "custom_attributes",
}
REQUIRED_COLUMNS = ("review id", "review text")

SUMMARY_SHEET = "Review Summary"
ATTRIBUTE_SHEET = "Attribute Sentiment"
RECURRING_SHEET = "Recurring Attributes"
LOCATION_SHEET = "Attributes by Location"


def read_reviews(source: str | Path | IO[bytes]) -> list[ReviewInput]:
    """Read the input Excel (first sheet) into ReviewInput rows, validating required columns."""
    frame = _load_sheet(source)

    reviews: list[ReviewInput] = []
    for row in frame.to_dict(orient="records"):
        reviews.append(
            ReviewInput(
                review_id=str(row.get("review_id", "")).strip(),
                review_text=str(row.get("review_text", "")).strip(),
                brand_name=str(row.get("brand_name", "")).strip(),
                business_name=str(row.get("business_name", "")).strip(),
                business_category=str(row.get("business_category", "")).strip(),
                business_description=str(row.get("business_description", "")).strip(),
                star_rating=_to_rating(row.get("star_rating", "")),
                language=str(row.get("language", "")).strip(),
                custom_attributes=tuple(p.strip() for p in str(row.get("custom_attributes", "")).split(",") if p.strip()),
            )
        )
    return reviews


def _load_sheet(source: str | Path | IO[bytes]) -> pd.DataFrame:
    """Read the first sheet, normalise headers, drop blank rows and validate the Review ID column."""
    raw = pd.read_excel(source, dtype=str, keep_default_na=False, header=None)
    headers = [str(c).strip().lower() for c in raw.iloc[0]] if len(raw) else []
    duplicate_headers = sorted(c for c, n in Counter(headers).items() if n > 1 and c)  # pandas would silently rename the second one
    if duplicate_headers:
        raise ValueError(f"duplicate column header(s): {', '.join(duplicate_headers)}")
    frame = raw.iloc[1:].set_axis(headers, axis=1).replace("", pd.NA).dropna(how="all")  # blank rows left by hand-editing are ignored
    missing = [c for c in REQUIRED_COLUMNS if c not in frame.columns]
    if missing:
        raise ValueError(f"input file is missing required column(s): {', '.join(missing)}")
    frame = frame.rename(columns=INPUT_COLUMNS).fillna("")
    ids = [str(v).strip() for v in frame["review_id"]]
    for position, review_id in enumerate(ids):
        if not review_id:
            raise ValueError(f"row {int(frame.index[position]) + 1} has an empty Review ID")  # index 1 is the first data row: Excel row 2
    duplicate_ids = sorted(i for i, n in Counter(ids).items() if n > 1)
    if duplicate_ids:
        raise ValueError(f"duplicate Review ID(s): {', '.join(duplicate_ids)}")
    return frame


def _to_rating(value: object) -> float | None:
    try:
        return float(str(value).strip()) if str(value).strip() else None
    except ValueError:
        return None


def summary_frame(analyses: list[ReviewAnalysis]) -> pd.DataFrame:
    rows = []
    for a in analyses:
        level = a.review_level
        rows.append(
            {
                "Review ID": a.review.review_id,
                "Brand Name": a.review.brand_name,
                "Business Name": a.review.business_name,
                "Business Category": a.review.business_category,
                "Star Rating": a.review.star_rating,
                "Review Text": a.review.review_text,
                "Overall Sentiment": level.overall_sentiment if level else "",
                "Overall Sentiment Score": round(level.overall_confidence, 2) if level else None,
                "Rating Sentiment": a.rating_sentiment,
                "Rating Consistency": a.rating_consistency,
                "Customer Experience": level.customer_experience if level else "",
                "Key Topics": "; ".join(level.key_topics) if level else "",
                "Positive Aspects": "; ".join(level.positive_aspects) if level else "",
                "Negative Aspects": "; ".join(level.negative_aspects) if level else "",
                "Customer Intent": level.customer_intent if level else "",
                "Complaint Category": level.complaint_category if level else "",
                "AI Analysis": level.analysis if level else "",
                "Attributes Found": len(a.attributes),
                "Processing Date": a.processed_at.strftime("%Y-%m-%d %H:%M:%S"),
                "Status": a.status,
                "Error Details": a.error,
            }
        )
    return pd.DataFrame(rows)


def attribute_frame(analyses: list[ReviewAnalysis]) -> pd.DataFrame:
    rows = []
    for a in analyses:
        for item in a.attributes:
            s = item.sentiment
            rows.append(
                {
                    "Review ID": a.review.review_id,
                    "Business Name": a.review.business_name,
                    "Attribute ID": item.attribute.id,
                    "Attribute": item.attribute.name,
                    "Parent Attribute": item.attribute.parent,
                    "Attribute Category": item.attribute.category,
                    "Sentiment": s.sentiment,
                    "Sentiment Confidence": round(s.confidence, 2),
                    "Customer Feedback": s.customer_feedback,
                    "Evidence / Review Text": s.evidence,
                    "Attribute Importance": s.importance,
                    "Recommended Improvement Area": s.recommended_improvement,
                }
            )
    columns = [
        "Review ID", "Business Name", "Attribute ID", "Attribute", "Parent Attribute", "Attribute Category",
        "Sentiment", "Sentiment Confidence", "Customer Feedback", "Evidence / Review Text",
        "Attribute Importance", "Recommended Improvement Area",
    ]
    return pd.DataFrame(rows, columns=columns)


def build_sheets(analyses: list[ReviewAnalysis]) -> dict[str, pd.DataFrame]:
    """All output sheets, keyed by sheet name, in the order they are written."""
    return {
        SUMMARY_SHEET: summary_frame(analyses),
        ATTRIBUTE_SHEET: attribute_frame(analyses),
        RECURRING_SHEET: recurring_attributes(analyses),
        LOCATION_SHEET: attributes_by_location(analyses),
    }


def write_results(analyses: list[ReviewAnalysis], target: str | Path | IO[bytes]) -> None:
    """Write the four output sheets to an .xlsx file or binary buffer."""
    with pd.ExcelWriter(target, engine="openpyxl") as writer:
        for name, frame in build_sheets(analyses).items():
            frame.to_excel(writer, sheet_name=name, index=False)
            _autosize(writer.sheets[name], frame)


def _autosize(sheet, frame: pd.DataFrame, max_width: int = 60) -> None:  # noqa: ANN001 - openpyxl worksheet
    """Set readable column widths and make sure no cell is interpreted as a formula."""
    from openpyxl.utils import get_column_letter

    for index, column in enumerate(frame.columns, start=1):
        longest = max([len(str(column))] + [len(str(v)) for v in frame[column].head(200)])
        sheet.column_dimensions[get_column_letter(index)].width = min(max_width, longest + 2)
    for row in sheet.iter_rows():
        for cell in row:
            if cell.data_type == "f":  # review text or model output beginning with '=' must stay text, never a formula
                cell.data_type = "s"
