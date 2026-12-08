"""Shared test fixtures: a fake LLM and the real taxonomy file."""

from __future__ import annotations

from pathlib import Path
from typing import TypeVar

import pytest
from pydantic import BaseModel

from review_intelligence.analyzer import ReviewInput
from review_intelligence.config import DEFAULT_TAXONOMY_PATH
from review_intelligence.schemas import AttributeLevelResult, AttributeSentiment, ReviewLevelResult
from review_intelligence.taxonomy import Taxonomy, load_taxonomy

T = TypeVar("T", bound=BaseModel)


class FakeLLM:
    """Returns canned objects (or raises canned exceptions) keyed by the requested schema."""

    def __init__(self, **responses: object) -> None:
        self.responses = {ReviewLevelResult: responses.get("level1"), AttributeLevelResult: responses.get("level2")}
        self.calls: list[tuple[str, str, type]] = []

    def complete_json(self, system: str, user: str, schema: type[T]) -> T:
        self.calls.append((system, user, schema))
        response = self.responses[schema]
        if isinstance(response, Exception):
            raise response
        assert isinstance(response, schema), f"no canned response for {schema.__name__}"
        return response


@pytest.fixture(scope="session")
def taxonomy() -> Taxonomy:
    return load_taxonomy(DEFAULT_TAXONOMY_PATH)


@pytest.fixture
def level1() -> ReviewLevelResult:
    return ReviewLevelResult(
        overall_sentiment="Mixed",
        overall_confidence=0.9,
        customer_experience="Friendly, quick service let down by a dirty waiting area and high prices.",
        key_topics=["staff", "service speed", "cleanliness", "pricing"],
        positive_aspects=["friendly staff", "quick service"],
        negative_aspects=["dirty waiting area", "expensive"],
        customer_intent="Expects a clean waiting area and fairer prices",
        complaint_category="Cleanliness",
        analysis="Two positives and two negatives of similar weight make the review Mixed.",
    )


@pytest.fixture
def level2() -> AttributeLevelResult:
    def attr(name: str, parent: str, sentiment: str, feedback: str, evidence: str) -> AttributeSentiment:
        return AttributeSentiment(
            attribute=name, parent_attribute=parent, sentiment=sentiment, confidence=0.9,
            customer_feedback=feedback, evidence=evidence, importance="High",
            recommended_improvement="" if sentiment == "Positive" else f"Improve {name.lower()}",
        )

    return AttributeLevelResult(
        attributes=[
            attr("staff behaviour", "Service", "Positive", "Friendly and helpful", "The staff were very friendly and helpful"),
            attr("Service Quality", "Service", "Positive", "Service was quick", "The service was quick"),
            attr("Cleanliness", "Environment", "Negative", "Waiting area not clean", "the waiting area was not clean"),
            attr("Pricing", "Value", "Negative", "Prices were expensive", "Prices are also slightly expensive"),
            attr("Cleanliness", "Environment", "Negative", "duplicate", "duplicate"),
        ]
    )


@pytest.fixture
def review() -> ReviewInput:
    return ReviewInput(
        review_id="R101",
        review_text="The staff were very friendly and helpful. The service was quick, but the waiting area was not clean. Prices are also slightly expensive.",
        brand_name="Apollo Pharmacy",
        business_name="Apollo Pharmacy - T Nagar",
        business_category="Pharmacy",
        star_rating=3,
    )


@pytest.fixture
def sample_input_path() -> Path:
    return Path(__file__).resolve().parents[1] / "samples" / "reviews_input.xlsx"
