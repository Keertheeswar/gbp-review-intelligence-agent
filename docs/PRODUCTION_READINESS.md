# Production readiness checklist

Status of every non-functional aspect, where it lives in the code, and what is deliberately deferred.
"Done" means implemented and covered by a test or a committed measurement; "Gap" means not in this
prototype, with the intended production answer.

## Security

| Aspect | Status | Where |
|---|---|---|
| Prompt injection through review text | Done | System prompt marks the review as untrusted data to analyse, never to obey; output is a typed JSON schema validated in code; `R116` in the sample set and golden file |
| Excel formula injection | Done | Every cell written as text (`excel_io.py`); `test_safety.py` |
| Input validation | Done | Required columns, blank or duplicate ids, exact duplicate headers, literal "NA" cells kept as text; one bad row never aborts the batch |
| Secrets | Done | `.env` git-ignored; API key only from the environment; git history scanned for key-like strings (clean, 2026-12-09) |
| Dependency vulnerabilities | Done | `pip-audit -r requirements.txt` clean on 2026-12-09; runs in CI on every push; `requirements.lock` records the tested versions |
| Personal data in logs | Done | Logs carry review ids and statuses, never review text |
| Streamlit app exposure | Gap | No login: a local operator tool. In production put it behind SSO or a reverse proxy and set `server.maxUploadSize` |
| Data retention | Done by construction | Nothing is stored between runs except the exact-match cache (`data/cache.db`, git-ignored), which holds prompts and model answers: purge it under the same retention policy as the input files |

## Idempotency

The analysis is a pure function of the input row, the taxonomy and the model: it keeps no state. Running
the same file twice produces the same report, and with the cache on, the second run makes no model calls
(`test_cache.py`). Rows are processed independently, so a re-run after a partial failure repeats only the
model calls that are not cached.

## Caching

| Aspect | Status | Where |
|---|---|---|
| Level-1 and level-2 calls | Done, exact-match | `cache.py` (SQLite at `data/cache.db`, off with `LLM_CACHE_DB=off`); key = model, temperature, JSON mode, token cap, schema, full prompt |
| Shared cache across workers | Done, optional | `REDIS_URL` switches to Redis (7-day TTL); the `redis` package is only imported when configured |
| Semantic cache | Rejected, measured | With `nomic-embed-text`: "Staff were helpful" vs "Staff were not helpful" = 0.90 cosine, "Clean rooms" vs "Dirty rooms" = 0.82, while "Good" vs "Good!" = 0.85. A threshold that merges the harmless pair also serves a negated review its opposite's cached sentiment, which is exactly the error this agent exists to avoid. Exact match only |
| Benchmarks | Uncached | `scripts/benchmark_models.py` builds its client without a cache so timings are real |
| Stale entries after a schema change | Done | A cached value that no longer validates is ignored and refreshed |

## Retrieval and reranking

Not applicable: this agent classifies each review on its own; there is no retrieval step. The attribute
taxonomy is resolved deterministically (`taxonomy.py`, whole-word alias matching, 29-case matrix test).

## Resilience

| Aspect | Status | Where |
|---|---|---|
| Model errors | Retries with exponential backoff; non-retryable errors fail fast | `llm.py`, `test_llm.py` |
| Malformed JSON | Corrective retry with the validation error and the expected shape; typographic quotes repaired; per-completion token cap | `llm.py` |
| Timeouts | Per-request timeout (`LLM_TIMEOUT_SECONDS`) | `config.py` |
| Partial failure | Per-review isolation: `Failed` or `Partial` row with the reason, batch continues | `analyzer.py`, `test_analyzer.py` |
| Health check | `review-intel check` round-trips the model | `cli.py` |
| Concurrency | `--workers N` against a cloud endpoint; local Ollama serves one request at a time; progress counter is lock-protected | `analyzer.py` |

## Observability

| Aspect | Status |
|---|---|
| Per-row trail | `Status`, `Error Details`, `Processing Date`, `Rating Consistency`, confidence per attribute |
| Logs | Review id, level, attempt; no content |
| Quality | `eval/REPORT.md` (hand-written golden set), `eval/semeval/REPORT.md` (public benchmark), `eval/benchmark/REPORT.md` (models side by side), `eval/dashboard.html` |
| Gap | No metrics endpoint or tracing. Production: OpenTelemetry spans per level and counters for retries and failures |

## Reproducibility and delivery

| Aspect | Status |
|---|---|
| Tests | 78 tests, fake model, under three seconds; `.github/workflows/ci.yml` runs lint, tests and `pip-audit` on every push |
| Versions | `requirements.lock` lists the versions the committed runs used; model tags pinned in `.env.example` |
| Golden sets | `eval/golden.yaml` (hand-written), `eval/semeval/` (SemEval-2014 Task 4) |
| Defect history | `docs/ENGINEERING_LOG.md`, every entry with its commit |
