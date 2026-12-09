"""Runtime settings, loaded from environment variables (optionally via a .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CACHE_PATH = PACKAGE_ROOT / "data" / "cache.db"
DEFAULT_TAXONOMY_PATH = PACKAGE_ROOT / "config" / "attributes.yaml"
DEFAULT_GOLDEN_PATH = PACKAGE_ROOT / "eval" / "golden.yaml"


@dataclass(frozen=True)
class Settings:
    """Connection settings for any OpenAI-compatible chat endpoint (Ollama by default)."""

    base_url: str = "http://localhost:11434/v1"
    api_key: str = "ollama"
    model: str = "gemma3:4b"
    timeout_seconds: float = 600.0  # a 7B model on CPU can need several minutes per call
    max_retries: int = 3
    max_tokens: int = 1024  # hard cap per completion: stops a model that fails to close its JSON from running for minutes
    json_mode: str = "object"  # "object": response_format=json_object (default); "schema": grammar-enforced json_schema
    temperature: float = 0.2
    cache_path: Path | None = DEFAULT_CACHE_PATH  # exact-match cache of analysis calls and embeddings; None = off
    redis_url: str = ""  # shared cache for several workers (REDIS_URL); the SQLite file is used when empty

    def __post_init__(self) -> None:
        if self.max_retries < 1:
            raise ValueError("LLM_MAX_RETRIES must be at least 1")
        if self.timeout_seconds <= 0:
            raise ValueError("LLM_TIMEOUT_SECONDS must be positive")
        if self.max_tokens <= 0:
            raise ValueError("LLM_MAX_TOKENS must be positive")
        if self.json_mode not in ("object", "schema"):
            raise ValueError("LLM_JSON_MODE must be 'object' or 'schema'")

    @classmethod
    def from_env(cls, env_file: str | Path | None = None) -> Settings:
        """Build settings from the environment. Values in a .env file never override real env vars."""
        load_dotenv(env_file)
        return cls(
            base_url=os.getenv("LLM_BASE_URL", cls.base_url),
            api_key=os.getenv("LLM_API_KEY", cls.api_key),
            model=os.getenv("LLM_MODEL", cls.model),
            timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", cls.timeout_seconds)),
            max_retries=int(os.getenv("LLM_MAX_RETRIES", cls.max_retries)),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", cls.max_tokens)),
            json_mode=os.getenv("LLM_JSON_MODE", cls.json_mode).strip().lower(),
            temperature=float(os.getenv("LLM_TEMPERATURE", cls.temperature)),
            cache_path=None if os.getenv("LLM_CACHE_DB", "").lower() == "off" else Path(os.getenv("LLM_CACHE_DB", str(cls.cache_path))),
            redis_url=os.getenv("REDIS_URL", ""),
        )
