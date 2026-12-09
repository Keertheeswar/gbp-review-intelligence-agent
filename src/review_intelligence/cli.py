"""Command-line interface: `review-intel analyze`, `review-intel eval` and `review-intel check`."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
import typer

from .analyzer import ReviewAnalysis, ReviewAnalyzer
from .cache import open_cache
from .config import DEFAULT_GOLDEN_PATH, DEFAULT_TAXONOMY_PATH, Settings
from .evaluation import evaluate, load_golden, write_report
from .excel_io import read_reviews, write_results
from .llm import LLMClient
from .taxonomy import load_taxonomy

app = typer.Typer(help="AI Review Sentiment & Attribute-Level Intelligence Agent", add_completion=False)


@app.callback()
def _configure(verbose: bool = typer.Option(False, "--verbose", "-v", help="Show debug logs")) -> None:
    logging.basicConfig(level=logging.DEBUG if verbose else logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    for noisy in ("httpx", "httpcore", "httpx2", "httpcore2", "openai"):  # -v is for this agent's decisions, not HTTP wire chatter
        logging.getLogger(noisy).setLevel(logging.WARNING)


@app.command()
def analyze(
    input: Path = typer.Option(..., "--input", "-i", exists=True, dir_okay=False, help="Input Excel with reviews"),
    output: Path = typer.Option(..., "--output", "-o", dir_okay=False, help="Output Excel to create"),
    config: Path = typer.Option(DEFAULT_TAXONOMY_PATH, "--config", "-c", exists=True, help="Attribute taxonomy YAML"),
    workers: int = typer.Option(1, "--workers", "-w", min=1, help="Parallel LLM calls (keep 1 for CPU-only Ollama)"),
    env_file: Path | None = typer.Option(None, "--env-file", help=".env file with LLM_* settings"),
) -> None:
    """Analyse every review in INPUT and write the four-sheet report to OUTPUT."""
    settings = Settings.from_env(env_file)
    analyzer = ReviewAnalyzer(LLMClient(settings, cache=open_cache(settings.cache_path, settings.redis_url)), load_taxonomy(config))
    reviews = read_reviews(input)
    typer.echo(f"Loaded {len(reviews)} review(s). Model: {settings.model} @ {settings.base_url}")

    def progress(done: int, total: int, result: ReviewAnalysis) -> None:
        sentiment = result.review_level.overall_sentiment if result.review_level else "-"
        typer.echo(f"[{done}/{total}] {result.review.review_id}: {result.status} ({sentiment}, {len(result.attributes)} attributes)")

    analyses = analyzer.analyze_many(reviews, workers=workers, on_progress=progress)
    write_results(analyses, output)
    counts = {s: sum(1 for a in analyses if a.status == s) for s in ("Success", "Partial", "Failed")}
    typer.echo(f"Done. {counts} -> {output}")


@app.command(name="eval")
def eval_(
    results: Path = typer.Option(..., "--results", "-r", exists=True, dir_okay=False, help="Output Excel produced by `analyze`"),
    golden: Path = typer.Option(DEFAULT_GOLDEN_PATH, "--golden", "-g", exists=True, help="Golden expectations YAML"),
    out_dir: Path = typer.Option(Path("eval"), "--out", help="Where report.json and REPORT.md are written"),
) -> None:
    """Score a run output against the golden set (no model needed)."""
    sheets = pd.read_excel(results, sheet_name=["Review Summary", "Attribute Sentiment"])
    report = evaluate(sheets["Review Summary"], sheets["Attribute Sentiment"], load_golden(golden))
    for key, value in report.metrics.items():
        typer.echo(f"{key:<30} {value:.1%}" if isinstance(value, float) else f"{key:<30} {value}")
    for miss in report.misses:
        typer.echo(f"  miss: {miss}")
    typer.echo(f"Report -> {write_report(report, out_dir, str(results))}")


@app.command()
def check(env_file: Path | None = typer.Option(None, "--env-file", help=".env file with LLM_* settings")) -> None:
    """Verify the LLM endpoint is reachable and returns JSON."""
    settings = Settings.from_env(env_file)
    try:
        LLMClient(settings).ping()
    except Exception as exc:  # noqa: BLE001
        typer.echo(f"FAILED: {settings.model} @ {settings.base_url}: {exc}", err=True)
        raise typer.Exit(code=1) from None
    typer.echo(f"OK: {settings.model} @ {settings.base_url}")


if __name__ == "__main__":
    app()
