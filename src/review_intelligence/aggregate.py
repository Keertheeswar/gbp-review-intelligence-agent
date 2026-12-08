"""Cross-review aggregation: recurring positive/negative attributes, brand-wide and per location."""

from __future__ import annotations

import pandas as pd

from .analyzer import ReviewAnalysis

SENTIMENTS = ("Positive", "Negative", "Neutral", "Mixed")


def _mentions(analyses: list[ReviewAnalysis]) -> pd.DataFrame:
    rows = [
        {
            "Business Name": a.review.business_name,
            "Attribute": item.attribute.name,
            "Parent Attribute": item.attribute.parent,
            "Sentiment": item.sentiment.sentiment,
        }
        for a in analyses
        for item in a.attributes
    ]
    return pd.DataFrame(rows, columns=["Business Name", "Attribute", "Parent Attribute", "Sentiment"])


def _pivot(mentions: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    """Count mentions per sentiment for each key combination and derive a net score."""
    columns = keys + ["Mentions", *SENTIMENTS, "Net Score", "Positive Share %"]
    if mentions.empty:
        return pd.DataFrame(columns=columns)
    counts = mentions.groupby(keys)["Sentiment"].value_counts().unstack(fill_value=0)
    for sentiment in SENTIMENTS:
        counts[sentiment] = counts.get(sentiment, 0)
    counts["Mentions"] = counts[list(SENTIMENTS)].sum(axis=1)
    counts["Net Score"] = ((counts["Positive"] - counts["Negative"]) / counts["Mentions"]).round(2)
    counts["Positive Share %"] = (100 * counts["Positive"] / counts["Mentions"]).round(1)
    frame = counts.reset_index()[columns]
    return frame.sort_values(["Mentions", "Net Score"], ascending=[False, True]).reset_index(drop=True)


def recurring_attributes(analyses: list[ReviewAnalysis]) -> pd.DataFrame:
    """Attributes ranked by how often they recur across all reviews, with a positive/negative balance."""
    frame = _pivot(_mentions(analyses), ["Attribute", "Parent Attribute"])
    if not frame.empty:
        frame["Signal"] = frame["Net Score"].map(lambda s: "Strength" if s >= 0.5 else "Improvement Area" if s <= -0.5 else "Mixed")
    else:
        frame["Signal"] = []
    return frame


def attributes_by_location(analyses: list[ReviewAnalysis]) -> pd.DataFrame:
    """The same breakdown per business/location, so a brand can compare its stores."""
    return _pivot(_mentions(analyses), ["Business Name", "Attribute"])
