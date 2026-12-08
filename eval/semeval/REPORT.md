# Evaluation report

Scored `eval/semeval/output.xlsx` against `eval/golden.yaml`.

| Metric | Value |
|---|---|
| reviews scored | 40 |
| sentiment accuracy | 90.0% |
| attribute recall | 84.1% |
| attribute sentiment accuracy | 92.5% |
| status accuracy | 100.0% |
| rating consistent rate | 100.0% |
| misses | 18 |

| Review | Status | Sentiment (expected) | Attributes expected / found | Misses |
|---|---|---|---|---|
| SE-001 | Success | Negative (Negative) | 3 / 4 | - |
| SE-002 | Success | Positive (Positive) | 2 / 3 | - |
| SE-003 | Success | Positive (Positive) | 2 / 2 | - |
| SE-004 | Success | Negative (Negative) | 1 / 1 | - |
| SE-005 | Success | Positive (Positive) | 1 / 2 | - |
| SE-006 | Success | Negative (Negative) | 2 / 1 | Food (Negative) not found |
| SE-007 | Success | Positive (Positive) | 2 / 1 | Food (Positive) not found |
| SE-008 | Success | Positive (Positive) | 1 / 3 | - |
| SE-009 | Success | Positive (Positive) | 1 / 1 | - |
| SE-010 | Success | Negative (Negative) | 2 / 1 | Value (Negative) not found |
| SE-011 | Success | Positive (Neutral) ✗ | 1 / 1 | - |
| SE-012 | Success | Negative (Negative) | 2 / 1 | Food (Negative) not found |
| SE-013 | Success | Positive (Positive) | 1 / 1 | Food (Positive) not found |
| SE-014 | Success | Negative (Negative) | 2 / 2 | - |
| SE-015 | Success | Positive (Positive) | 1 / 3 | Food: Mixed, expected Positive |
| SE-016 | Success | Positive (Positive) | 2 / 3 | - |
| SE-017 | Success | Positive (Positive) | 1 / 2 | - |
| SE-018 | Success | Mixed (Positive) ✗ | 1 / 1 | Food: Mixed, expected Positive |
| SE-019 | Success | Negative (Negative) | 1 / 1 | - |
| SE-020 | Success | Positive (Positive) | 1 / 1 | - |
| SE-021 | Success | Positive (Positive) | 2 / 3 | - |
| SE-022 | Success | Positive (Positive) | 2 / 2 | Environment (Positive) not found |
| SE-023 | Success | Positive (Positive) | 2 / 2 | - |
| SE-024 | Success | Positive (Positive) | 2 / 4 | - |
| SE-025 | Success | Positive (Positive) | 3 / 3 | Food: Mixed, expected Positive; Service (Positive) not found |
| SE-026 | Success | Positive (Positive) | 1 / 3 | - |
| SE-027 | Success | Positive (Positive) | 1 / 3 | - |
| SE-028 | Success | Negative (Negative) | 1 / 2 | - |
| SE-029 | Success | Positive (Positive) | 1 / 1 | - |
| SE-030 | Success | Negative (Mixed) ✗ | 2 / 1 | Food (Positive) not found |
| SE-031 | Success | Positive (Mixed) ✗ | 1 / 1 | Environment: Positive, expected Mixed |
| SE-032 | Success | Positive (Positive) | 1 / 2 | - |
| SE-033 | Success | Positive (Positive) | 1 / 1 | - |
| SE-034 | Success | Negative (Negative) | 1 / 1 | Environment (Negative) not found |
| SE-035 | Success | Positive (Positive) | 1 / 1 | - |
| SE-036 | Success | Positive (Positive) | 2 / 2 | - |
| SE-037 | Success | Positive (Positive) | 2 / 2 | Value (Positive) not found |
| SE-038 | Success | Positive (Positive) | 3 / 3 | - |
| SE-039 | Success | Positive (Positive) | 2 / 2 | - |
| SE-040 | Success | Positive (Positive) | 2 / 3 | - |
