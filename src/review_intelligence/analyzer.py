"""Two-level review analysis: review-level understanding, then attribute-level sentiment."""

from __future__ import annotations

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from typing import Literal

from .llm import JsonLLM
from .prompts import SYSTEM_ROLE, attribute_level_prompt, review_level_prompt
from .rating import rating_consistency, sentiment_from_rating
from .schemas import AttributeLevelResult, AttributeSentiment, ReviewLevelResult
from .taxonomy import OTHER_PARENT, Attribute, Taxonomy

log = logging.getLogger(__name__)

Status = Literal["Success", "Partial", "Failed"]


@dataclass(frozen=True)
class ReviewInput:
    """One row of the input Excel."""

    review_id: str
    review_text: str
    brand_name: str = ""
    business_name: str = ""
    business_category: str = ""
    business_description: str = ""
    star_rating: float | None = None
    language: str = ""
    custom_attributes: tuple[str, ...] = ()


@dataclass(frozen=True)
class AttributeResult:
    """An attribute sentiment, reconciled with the configured taxonomy."""

    attribute: Attribute
    sentiment: AttributeSentiment


@dataclass
class ReviewAnalysis:
    """Everything produced for one review, including failure information."""

    review: ReviewInput
    category_display: str
    review_level: ReviewLevelResult | None = None
    attributes: list[AttributeResult] = field(default_factory=list)
    status: Status = "Failed"
    error: str = ""
    processed_at: datetime = field(default_factory=datetime.now)

    @property
    def rating_sentiment(self) -> str:
        """Sentiment implied by the star rating alone (supporting context)."""
        return sentiment_from_rating(self.review.star_rating)

    @property
    def rating_consistency(self) -> str:
        """Consistent / Mismatch / N/A between the text-based sentiment and the stars."""
        return rating_consistency(self.review.star_rating, self.review_level.overall_sentiment if self.review_level else "")


class ReviewAnalyzer:
    """Runs the two-level analysis for one or many reviews, isolating failures per review."""

    def __init__(self, llm: JsonLLM, taxonomy: Taxonomy) -> None:
        self.llm = llm
        self.taxonomy = taxonomy

    def analyze(self, review: ReviewInput) -> ReviewAnalysis:
        category = self.taxonomy.category_for(review.business_category)
        result = ReviewAnalysis(review=review, category_display=category.display_name)
        if not review.review_text.strip():
            return self._rating_only(result)

        context = dict(
            brand_name=review.brand_name,
            business_name=review.business_name,
            business_category=review.business_category,
            business_description=review.business_description,
            review_text=review.review_text,
            star_rating=review.star_rating,
            language=review.language,
        )
        try:
            result.review_level = self.llm.complete_json(SYSTEM_ROLE, review_level_prompt(**context), ReviewLevelResult)
        except Exception as exc:  # noqa: BLE001 - any failure must be recorded on the row, not abort the batch
            log.error("Review %s: review-level analysis failed: %s", review.review_id, exc)
            result.error = f"Review-level analysis failed: {exc}"
            return result

        candidates = self.taxonomy.resolve(review.business_category, review.brand_name, review.custom_attributes)
        try:
            level2 = self.llm.complete_json(
                SYSTEM_ROLE,
                attribute_level_prompt(attributes=candidates, review_summary=result.review_level.customer_experience, **context),
                AttributeLevelResult,
            )
        except Exception as exc:  # noqa: BLE001
            log.error("Review %s: attribute-level analysis failed: %s", review.review_id, exc)
            result.status = "Partial"
            result.error = f"Attribute-level analysis failed: {exc}"
            return result

        result.attributes = self._reconcile(level2.attributes, candidates, category.display_name)
        result.status = "Success"
        result.processed_at = datetime.now()
        return result

    def analyze_many(
        self,
        reviews: list[ReviewInput],
        workers: int = 1,
        on_progress: Callable[[int, int, ReviewAnalysis], None] | None = None,
    ) -> list[ReviewAnalysis]:
        """Analyse reviews (optionally in parallel) and return results in input order."""
        results: list[ReviewAnalysis | None] = [None] * len(reviews)
        done, lock = 0, Lock()

        def run(index: int) -> None:
            nonlocal done
            results[index] = self.analyze(reviews[index])
            with lock:
                done += 1
                if on_progress:
                    on_progress(done, len(reviews), results[index])  # type: ignore[arg-type]

        if workers <= 1:
            for i in range(len(reviews)):
                run(i)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                list(pool.map(run, range(len(reviews))))
        return [r for r in results if r is not None]

    @staticmethod
    def _rating_only(result: ReviewAnalysis) -> ReviewAnalysis:
        """No text to analyse: derive sentiment from the stars alone (Partial), or fail when there are none."""
        implied = sentiment_from_rating(result.review.star_rating)
        if not implied:
            result.error = "Review Text is empty and no Star Rating given"
            return result
        stars = f"{result.review.star_rating:g}"
        result.review_level = ReviewLevelResult(
            overall_sentiment=implied,  # type: ignore[arg-type]
            overall_confidence=0.5,
            customer_experience=f"Rating-only review: the customer left {stars} stars without a comment.",
            customer_intent="Not stated",
            complaint_category="None",
            analysis=f"No review text. Sentiment is implied by the {stars}-star rating only, so no attributes can be identified.",
        )
        result.status, result.error = "Partial", "No review text; sentiment derived from star rating only"
        return result

    def _reconcile(
        self, found: list[AttributeSentiment], candidates: list[Attribute], category_display: str
    ) -> list[AttributeResult]:
        """Map model output onto configured attributes; unknown ones become 'Other'; drop duplicates."""
        reconciled: dict[str, AttributeResult] = {}
        for item in found:
            attribute = self.taxonomy.canonical(item.attribute, candidates) or Attribute(
                name=item.attribute.strip().title(),
                parent=item.parent_attribute.strip().title() or OTHER_PARENT,
                category=category_display,
            )
            if attribute.id and attribute.id not in reconciled:
                reconciled[attribute.id] = AttributeResult(attribute=attribute, sentiment=item)
        return list(reconciled.values())
