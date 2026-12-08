"""Pydantic schemas for the two analysis levels returned by the LLM."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

Sentiment = Literal["Positive", "Negative", "Neutral", "Mixed"]
Importance = Literal["High", "Medium", "Low"]


def _as_list(value: object) -> list[str]:
    """Accept a list, a comma/semicolon separated string or None and return a clean list of strings."""
    if value is None:
        return []
    if isinstance(value, str):
        return [part.strip() for part in value.replace(";", ",").split(",") if part.strip()]
    return [str(item).strip() for item in value if str(item).strip()]  # type: ignore[union-attr]


def _title(value: object) -> object:
    return value.strip().title() if isinstance(value, str) else value


class ReviewLevelResult(BaseModel):
    """Level 1: the overall customer experience captured in one review."""

    overall_sentiment: Sentiment
    overall_confidence: float = Field(ge=0.0, le=1.0, description="0..1 confidence in overall_sentiment")
    customer_experience: str = Field(description="One or two sentences describing the overall experience")
    key_topics: list[str] = Field(default_factory=list)
    positive_aspects: list[str] = Field(default_factory=list)
    negative_aspects: list[str] = Field(default_factory=list)
    customer_intent: str = Field(description="What the customer expected or wants to happen")
    complaint_category: str = Field(description="Main complaint category, or 'None' if there is no complaint")
    analysis: str = Field(description="Detailed explanation of the classification")

    _norm_sentiment = field_validator("overall_sentiment", mode="before")(_title)
    _norm_lists = field_validator("key_topics", "positive_aspects", "negative_aspects", mode="before")(_as_list)


class AttributeSentiment(BaseModel):
    """Level 2: one attribute that the review actually mentions, classified independently."""

    attribute: str
    parent_attribute: str = Field(default="Other", description="Attribute group from the configured taxonomy, or 'Other'")
    sentiment: Sentiment
    confidence: float = Field(ge=0.0, le=1.0)
    customer_feedback: str = Field(description="Short paraphrase of what the customer said about this attribute")
    evidence: str = Field(description="Verbatim fragment of the review supporting the classification")
    importance: Importance = "Medium"
    recommended_improvement: str = Field(default="", description="Improvement area; empty when sentiment is Positive")

    _norm_sentiment = field_validator("sentiment", mode="before")(_title)
    _norm_importance = field_validator("importance", mode="before")(_title)

    @field_validator("parent_attribute", "recommended_improvement", mode="before")
    @classmethod
    def _none_to_text(cls, value: object) -> object:
        return "" if value is None else value


class AttributeLevelResult(BaseModel):
    # Required on purpose: a reply that omits the key ({}) is rejected and retried, an explicit [] is accepted.
    attributes: list[AttributeSentiment]
