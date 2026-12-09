"""Exact-match cache: an identical analysis call is served locally; a changed prompt, model or setting is not."""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from review_intelligence.cache import RedisCache, SqliteCache, open_cache
from review_intelligence.config import Settings
from review_intelligence.llm import LLMClient


class Pong(BaseModel):
    ok: bool


class FakeRedis:
    def __init__(self) -> None:
        self.store: dict[str, bytes] = {}

    def get(self, key: str) -> bytes | None:
        return self.store.get(key)

    def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.store[key] = value.encode()


@pytest.fixture
def client(monkeypatch) -> LLMClient:
    monkeypatch.setattr("review_intelligence.llm.time.sleep", lambda _: None)
    return LLMClient(Settings(max_retries=3), cache=SqliteCache())


def test_identical_calls_hit_the_cache_and_different_ones_do_not(client: LLMClient, monkeypatch) -> None:
    calls: list[int] = []
    monkeypatch.setattr(client, "_create", lambda messages, response_format: calls.append(1) or '{"ok": true}')
    client.complete_json("sys", "review A", Pong)
    client.complete_json("sys", "review A", Pong)
    client.complete_json("sys", "review B", Pong)
    assert len(calls) == 2


def test_cache_key_changes_with_model_and_temperature() -> None:
    keys = {LLMClient(Settings(**kw), cache=SqliteCache())._key("chat", "Pong", {}, []) for kw in ({}, {"model": "qwen2.5:7b"}, {"temperature": 0.0})}
    assert len(keys) == 3


def test_a_second_run_over_the_same_file_makes_no_model_calls(client: LLMClient, monkeypatch) -> None:
    from review_intelligence.analyzer import ReviewAnalyzer
    from review_intelligence.config import DEFAULT_TAXONOMY_PATH
    from review_intelligence.excel_io import read_reviews
    from review_intelligence.taxonomy import load_taxonomy

    level1 = '{"overall_sentiment": "Positive", "overall_confidence": 0.9, "customer_experience": "Good", "key_topics": ["staff"], ' \
             '"positive_aspects": ["staff"], "negative_aspects": [], "customer_intent": "praise", "complaint_category": "None", "analysis": "ok"}'
    level2 = '{"attributes": [{"attribute": "Staff Behaviour", "sentiment": "Positive", "confidence": 0.9, "customer_feedback": "friendly", ' \
             '"evidence": "friendly staff", "importance": "High", "recommended_improvement": ""}]}'
    calls: list[str] = []

    def create(messages, response_format):
        calls.append(messages[-1]["content"][:20])
        return level2 if '"attributes"' in messages[0]["content"] else level1  # the level-2 schema has an "attributes" key

    monkeypatch.setattr(client, "_create", create)
    analyzer = ReviewAnalyzer(client, load_taxonomy(DEFAULT_TAXONOMY_PATH))
    reviews = [r for r in read_reviews("samples/reviews_input.xlsx") if r.review_text.strip()][:3]
    first = analyzer.analyze_many(reviews)
    n = len(calls)
    second = analyzer.analyze_many(reviews)
    assert n > 0 and len(calls) == n, "the second run must be served entirely from the cache"
    assert [a.status for a in first] == [a.status for a in second]


def test_redis_backend_and_open_cache(tmp_path, monkeypatch) -> None:
    redis = RedisCache("redis://unused", client=FakeRedis())
    redis.set("k", "v")
    assert redis.get("k") == "v" and redis.get("missing") is None
    assert open_cache(None) is None
    assert open_cache(tmp_path / "c.db") is not None and (tmp_path / "c.db").exists()
    monkeypatch.setenv("LLM_CACHE_DB", "off")
    assert Settings.from_env().cache_path is None
