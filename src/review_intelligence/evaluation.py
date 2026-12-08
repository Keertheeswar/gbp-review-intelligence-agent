"""Score a run output (the four-sheet Excel) against hand-written golden expectations (eval/golden.yaml)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import yaml


@dataclass
class EvalReport:
    metrics: dict[str, float | int] = field(default_factory=dict)
    rows: list[dict[str, object]] = field(default_factory=list)  # one entry per golden review
    misses: list[str] = field(default_factory=list)  # human-readable list of everything that did not match


def load_golden(path: str | Path) -> dict[str, dict]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return {str(k): (v or {}) for k, v in data.items()}


def evaluate(summary: pd.DataFrame, attributes: pd.DataFrame, golden: dict[str, dict]) -> EvalReport:
    """Compare the Review Summary / Attribute Sentiment sheets with the golden file."""
    report = EvalReport()
    by_id = {str(r["Review ID"]): r for _, r in summary.iterrows()}
    found_by_id: dict[str, dict[str, str]] = {}
    for _, r in attributes.iterrows():
        found = found_by_id.setdefault(str(r["Review ID"]), {})
        found[str(r["Attribute"]).lower()] = str(r["Sentiment"])
        parent = str(r["Parent Attribute"]).lower()  # group-level view: two sentiments under one group → Mixed
        found[parent] = str(r["Sentiment"]) if found.get(parent, r["Sentiment"]) == r["Sentiment"] else "Mixed"

    sentiment_hits = sentiment_total = status_hits = attr_expected = attr_found = attr_right = 0
    for review_id, expected in golden.items():
        row = by_id.get(review_id)
        if row is None:
            report.misses.append(f"{review_id}: missing from the output")
            continue
        found = found_by_id.get(review_id, {})
        entry: dict[str, object] = {"review_id": review_id, "status": row["Status"], "expected_status": expected.get("status", "Success")}
        status_hits += entry["status"] == entry["expected_status"]
        if entry["status"] != entry["expected_status"]:
            report.misses.append(f"{review_id}: status {entry['status']}, expected {entry['expected_status']}")

        if "sentiment" in expected:
            actual = str(row["Overall Sentiment"]) if pd.notna(row["Overall Sentiment"]) else ""
            entry.update(expected_sentiment=expected["sentiment"], sentiment=actual, sentiment_ok=actual in expected["sentiment"].split("|"))
            sentiment_total += 1
            sentiment_hits += entry["sentiment_ok"]
            if not entry["sentiment_ok"]:
                report.misses.append(f"{review_id}: sentiment {actual or '-'}, expected {expected['sentiment']}")

        missed: list[str] = []
        for names, sentiment in (expected.get("attributes") or {}).items():
            attr_expected += 1
            match = next((n for n in names.split("|") if n.strip().lower() in found), None)
            if match is None:
                missed.append(f"{names} ({sentiment}) not found")
                continue
            attr_found += 1
            if found[match.strip().lower()] in str(sentiment).split("|"):
                attr_right += 1
            else:
                missed.append(f"{match}: {found[match.strip().lower()]}, expected {sentiment}")
        entry.update(attributes_expected=len(expected.get("attributes") or {}), attributes_found=int((attributes["Review ID"].astype(str) == review_id).sum()),
                     attribute_misses=missed)
        report.misses += [f"{review_id}: {m}" for m in missed]
        report.rows.append(entry)

    report.metrics = {
        "reviews_scored": len(report.rows),
        "sentiment_accuracy": _ratio(sentiment_hits, sentiment_total),
        "attribute_recall": _ratio(attr_found, attr_expected),
        "attribute_sentiment_accuracy": _ratio(attr_right, attr_found),
        "status_accuracy": _ratio(status_hits, len(report.rows)),
        "rating_consistent_rate": _ratio(int((summary["Rating Consistency"] == "Consistent").sum()), int(summary["Rating Consistency"].notna().sum())),
        "misses": len(report.misses),
    }
    return report


def write_report(report: EvalReport, out_dir: str | Path, source: str) -> Path:
    """Write report.json (machine-readable) and REPORT.md (renders on GitHub); return the markdown path."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps({"source": source, **report.__dict__}, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = [f"# Evaluation report\n\nScored `{source}` against `eval/golden.yaml`.\n", "| Metric | Value |", "|---|---|"]
    lines += [f"| {k.replace('_', ' ')} | {_fmt(v)} |" for k, v in report.metrics.items()]
    lines += ["", "| Review | Status | Sentiment (expected) | Attributes expected / found | Misses |", "|---|---|---|---|---|"]
    for r in report.rows:
        sentiment = f"{r.get('sentiment', '-')} ({r.get('expected_sentiment', '-')})" + ("" if r.get("sentiment_ok", True) else " ✗")
        lines.append(f"| {r['review_id']} | {r['status']} | {sentiment} | {r['attributes_expected']} / {r['attributes_found']} | {'; '.join(r['attribute_misses']) or '-'} |")
    path = out / "REPORT.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _ratio(hits: int, total: int) -> float:
    return round(hits / total, 3) if total else 1.0


def _fmt(value: float | int) -> str:
    return f"{value:.1%}" if isinstance(value, float) else str(value)
