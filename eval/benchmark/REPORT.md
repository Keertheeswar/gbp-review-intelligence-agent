# Model benchmark

Same input (`/home/keertheeswarp/work/PM_POC/gbp-review-intelligence-agent/samples/reviews_input.xlsx`), same settings, scored against `eval/golden.yaml`. Generated 2026-12-09 12:44.

| Model | Reviews | Total time | Per review | Slowest | Failed | Sentiment | Attr. recall | Attr. sentiment | Status | Misses |
|---|---|---|---|---|---|---|---|---|---|---|
| `gemma3:4b` | 16 | 35.6 min | 133 s | 236 s | 1 | 93.3% | 86.5% | 100.0% | 100.0% | 6 |

Per-model outputs: `eval/benchmark/output_gemma3_4b.xlsx`.
