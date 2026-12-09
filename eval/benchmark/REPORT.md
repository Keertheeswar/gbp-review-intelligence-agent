# Model benchmark

Same input (`/home/keertheeswarp/work/PM_POC/gbp-review-intelligence-agent/samples/reviews_input.xlsx`), same settings, scored against `eval/golden.yaml`. Generated 2026-12-09 13:36.

| Model | Reviews | Total time | Per review | Slowest | Failed | Sentiment | Attr. recall | Attr. sentiment | Status | Misses |
|---|---|---|---|---|---|---|---|---|---|---|
| `gemma3:4b` | 16 | 35.6 min | 133 s | 236 s | 1 | 93.3% | 86.5% | 100.0% | 100.0% | 6 |
| `qwen2.5:7b` | 16 | 52.0 min | 195 s | 332 s | 1 | 73.3% | 86.5% | 100.0% | 100.0% | 9 |

Per-model outputs: `eval/benchmark/output_gemma3_4b.xlsx`, `eval/benchmark/output_qwen2.5_7b.xlsx`.
