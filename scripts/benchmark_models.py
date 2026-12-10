"""Benchmark chat models on the golden set: accuracy and speed side by side.

    python scripts/benchmark_models.py --models gemma3:4b qwen2.5:7b [--input samples/reviews_input.xlsx] [--out eval/benchmark]

Runs the full two-level analysis once per model with the same settings, scores each run against
eval/golden.yaml, and writes eval/benchmark/REPORT.md + benchmark.json plus one output workbook per model.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from review_intelligence.analyzer import ReviewAnalyzer  # noqa: E402
from review_intelligence.config import DEFAULT_GOLDEN_PATH, DEFAULT_TAXONOMY_PATH, Settings  # noqa: E402
from review_intelligence.evaluation import evaluate, load_golden  # noqa: E402
from review_intelligence.excel_io import read_reviews, write_results  # noqa: E402
from review_intelligence.llm import LLMClient  # noqa: E402
from review_intelligence.taxonomy import load_taxonomy  # noqa: E402

METRICS = ("sentiment_accuracy", "attribute_recall", "attribute_sentiment_accuracy", "status_accuracy")


def benchmark(model: str, input_path: Path, out_dir: Path, golden: dict) -> dict:
    """Analyse every review with one model; return accuracy metrics and timing."""
    settings = replace(Settings.from_env(), model=model)
    analyzer = ReviewAnalyzer(LLMClient(settings), load_taxonomy(DEFAULT_TAXONOMY_PATH))  # no cache: the benchmark measures real calls
    reviews = read_reviews(input_path)
    seconds: list[float] = []
    results = []
    for i, review in enumerate(reviews, 1):
        started = time.perf_counter()
        results.append(analyzer.analyze(review))
        seconds.append(time.perf_counter() - started)
        print(f"[{model}] {i}/{len(reviews)} {review.review_id}: {results[-1].status} in {seconds[-1]:.0f}s", flush=True)
    output = out_dir / f"output_{model.replace(':', '_').replace('/', '_')}.xlsx"
    write_results(results, output)
    sheets = pd.read_excel(output, sheet_name=["Review Summary", "Attribute Sentiment"])
    report = evaluate(sheets["Review Summary"], sheets["Attribute Sentiment"], golden)
    return {
        "model": model,
        "reviews": len(reviews),
        "total_seconds": round(sum(seconds), 1),
        "seconds_per_review": round(sum(seconds) / len(seconds), 1),
        "slowest_review_seconds": round(max(seconds), 1),
        "failed": sum(1 for r in results if r.status == "Failed"),
        "metrics": {k: report.metrics[k] for k in METRICS},
        "misses": len(report.misses),
        "output": str(output.relative_to(ROOT)),
    }


def write_report(rows: list[dict], out_dir: Path, input_path: Path) -> Path:
    """Write benchmark.json and a Markdown comparison table."""
    (out_dir / "benchmark.json").write_text(json.dumps({"generated": datetime.now().isoformat(timespec="seconds"), "input": str(input_path), "runs": rows}, indent=2), encoding="utf-8")
    lines = [
        "# Model benchmark", "",
        f"Same input (`{input_path}`), same settings, scored against `eval/golden.yaml`. Generated {datetime.now():%Y-%m-%d %H:%M}.", "",
        "| Model | Reviews | Total time | Per review | Slowest | Failed | Sentiment | Attr. recall | Attr. sentiment | Status | Misses |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        m = r["metrics"]
        lines.append(
            f"| `{r['model']}` | {r['reviews']} | {r['total_seconds'] / 60:.1f} min | {r['seconds_per_review']:.0f} s | {r['slowest_review_seconds']:.0f} s | {r['failed']} "
            f"| {m['sentiment_accuracy']:.1%} | {m['attribute_recall']:.1%} | {m['attribute_sentiment_accuracy']:.1%} | {m['status_accuracy']:.1%} | {r['misses']} |"
        )
    lines += ["", "Per-model outputs: " + ", ".join(f"`{r['output']}`" for r in rows) + ".", ""]
    path = out_dir / "REPORT.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--input", type=Path, default=ROOT / "samples" / "reviews_input.xlsx")
    parser.add_argument("--golden", type=Path, default=DEFAULT_GOLDEN_PATH)
    parser.add_argument("--out", type=Path, default=ROOT / "eval" / "benchmark")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    golden = load_golden(args.golden)
    rows = []
    for model in args.models:
        rows.append(benchmark(model, args.input, args.out, golden))
        write_report(rows, args.out, args.input)  # partial report after every model, so a long run is never lost
    print(f"Report -> {write_report(rows, args.out, args.input)}")


if __name__ == "__main__":
    main()
