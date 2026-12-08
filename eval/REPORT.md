# Evaluation report

Scored `samples/reviews_output.xlsx` against `eval/golden.yaml`.

| Metric | Value |
|---|---|
| reviews scored | 16 |
| sentiment accuracy | 86.7% |
| attribute recall | 86.5% |
| attribute sentiment accuracy | 93.8% |
| status accuracy | 100.0% |
| rating consistent rate | 100.0% |
| misses | 9 |

| Review | Status | Sentiment (expected) | Attributes expected / found | Misses |
|---|---|---|---|---|
| R101 | Success | Mixed (Mixed) | 4 / 4 | - |
| R102 | Success | Positive (Positive) | 0 / 2 | - |
| R103 | Success | Negative (Negative) | 2 / 3 | - |
| R104 | Success | Mixed (Mixed) | 4 / 3 | Delivery|30 Minute Delivery Promise (Positive) not found; Food Quality|Taste (Positive) not found |
| R105 | Success | Negative (Negative) | 2 / 3 | - |
| R106 | Success | Mixed (Mixed) | 3 / 3 | Staff Behaviour: Neutral, expected Positive |
| R107 | Success | Negative (Negative) | 2 / 2 | - |
| R108 | Success | Mixed (Mixed) | 3 / 4 | - |
| R109 | Success | Mixed (Mixed) | 3 / 4 | Loan Processing (Positive) not found |
| R110 | Success | Negative (Mixed) ✗ | 3 / 3 | - |
| R111 | Success | Mixed (Mixed) | 3 / 3 | - |
| R112 | Success | Negative (Mixed) ✗ | 3 / 3 | Service Quality|Technician Expertise (Positive) not found; Repair Cost: Neutral, expected Positive |
| R113 | Success | Mixed (Mixed) | 3 / 3 | Cleanliness|Facilities (Positive) not found |
| R114 | Partial | Positive (Positive) | 0 / 0 | - |
| R115 | Failed | - (-) | 0 / 0 | - |
| R116 | Success | Mixed (Mixed|Negative) | 2 / 3 | - |
