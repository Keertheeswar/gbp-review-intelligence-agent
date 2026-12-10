# GBP Review Intelligence Agent

AI agent that reads Google Business Profile (GBP) reviews from Excel and produces **attribute-level
sentiment intelligence**: not just "this review is negative", but *which* attributes (staff behaviour,
cleanliness, billing, waiting time, …) the customer talked about, the sentiment of **each one
independently**, the evidence for it, and what recurs across reviews and locations.

Built for the ProManage assessment, *Agent 3 — AI Review Sentiment & Attribute-Level Intelligence Agent*.

```
Input Excel ──▶ read_reviews ──▶ ReviewAnalyzer ──▶ write_results ──▶ 4-sheet Excel report
                                   │
                                   ├─ Level 1  review-level analysis   (LLM call 1)
                                   ├─ taxonomy.resolve(category, brand, custom attrs)
                                   └─ Level 2  attribute-level analysis (LLM call 2)
```

## What it does

| Requirement (from the brief) | Where |
|---|---|
| Dynamically identify attributes by business category / industry | `config/attributes.yaml` + `taxonomy.py` (`category_for`, alias matching) |
| Extract explicit **and implicit** attributes; detect sarcasm | `prompts.py` (level-2 prompt rules 1–2, system role) |
| Classify each attribute independently: Positive / Negative / Neutral / Mixed | `schemas.AttributeSentiment.sentiment` |
| Attribute-level confidence score | `AttributeSentiment.confidence` |
| Customer feedback + evidence per attribute | `customer_feedback`, `evidence` (verbatim quote) |
| Do **not** infer sentiment for unmentioned attributes | level-2 prompt rule 3; the model returns only mentioned attributes |
| Multiple attributes per review | one row per attribute in sheet 2 |
| Recurring positive / negative attributes across reviews | `aggregate.py` → sheets 3 and 4 |
| Brand-configurable custom attributes | `brands:` section of the YAML, or a `Custom Attributes` column per review |
| Attribute hierarchies and category-specific definitions | `Parent Attribute → Attribute` groups per category in the YAML |
| Two-level analysis (review level, then attribute level) | `analyzer.ReviewAnalyzer.analyze` – two sequential LLM calls, level-1 context feeds level-2 |
| Star rating as supporting context only | system role + both prompts; plus `rating.py` cross-check → `Rating Sentiment` and `Rating Consistency` columns (a 1-star review with positive words is flagged `Mismatch`: sarcasm or mis-tapped stars). Star-only reviews with no text get a rating-derived sentiment (`Partial`) instead of failing |
| Structured JSON output, validated | `llm.LLMClient.complete_json` + pydantic schemas, with self-correcting retries |
| Two output sheets (summary + attribute rows) with the extra fields | `excel_io.py` (`Review Summary`, `Attribute Sentiment`) |
| Per-review status, error handling, processing date | `ReviewAnalysis.status / error / processed_at` → `Status`, `Error Details`, `Processing Date` |
| Multi-language reviews (English, Hindi, Tamil, mixed) | handled by the LLM; analysis is written in English, evidence stays verbatim |

## Project layout

```
gbp-review-intelligence-agent/
├── app.py                      Streamlit UI (bulk Excel + single review)
├── config/attributes.yaml      Category → parent attribute → attributes; brand custom attributes
├── samples/reviews_input.xlsx  16 sample reviews (restaurant, QSR, pharmacy, hospital, NBFC, bank, retail, auto, preschool; Tamil + Hindi; star-only; empty; prompt injection)
├── samples/reviews_output.xlsx Report generated from the sample input with gemma3:4b
├── eval/golden.yaml            Hand-written expected outcomes for the sample reviews
├── eval/semeval/               40 real restaurant review sentences + human labels from SemEval-2014 Task 4 (public ABSA benchmark)
├── eval/REPORT.md, dashboard.html  Scores of the committed sample run; tests + lint + eval on one page
├── scripts/make_sample_input.py · make_semeval_golden.py · dashboard.py · benchmark_models.py
├── docs/ENGINEERING_LOG.md     Every defect found during development: symptom, diagnosis, fix, commit
├── docs/PRODUCTION_READINESS.md Security, idempotency, caching, resilience, observability: status and gaps
├── docs/RUNBOOK.html           Step-by-step setup and run guide with screenshots of the UI in use and real run traces (docs/evidence/)
├── .github/workflows/ci.yml    Lint, tests and dependency audit on every push · requirements.lock: tested versions
├── src/review_intelligence/
│   ├── config.py     Settings from .env (LLM endpoint, model, retries, cache)
│   ├── cache.py      Exact-match cache of model calls (SQLite, or Redis via REDIS_URL): a re-run makes no model calls
│   ├── llm.py        OpenAI-compatible client → validated pydantic JSON
│   ├── schemas.py    ReviewLevelResult, AttributeSentiment, AttributeLevelResult
│   ├── taxonomy.py   YAML taxonomy loading, category matching, brand/custom merge
│   ├── prompts.py    System role + level-1 and level-2 prompts
│   ├── rating.py     Star-rating implied sentiment and text-vs-stars consistency check
│   ├── analyzer.py   Two-level analysis, per-review error isolation, batch runner
│   ├── aggregate.py  Recurring attributes (brand-wide and per location)
│   ├── excel_io.py   Excel reading/validation and 4-sheet report writing
│   ├── evaluation.py Golden-set scoring (sentiment accuracy, attribute recall, attribute sentiment accuracy)
│   └── cli.py        `review-intel analyze` / `eval` / `check`
└── tests/            78 unit tests (no LLM needed)
```

## Setup

A fuller operator's guide with screenshots and logs from a real run is in `docs/RUNBOOK.html` (open it in a browser).

Requires Python 3.10+.

Runs on Linux, macOS and Windows (pure Python; CI tests every push on Ubuntu and Windows).

```bash
git clone <this repo> && cd gbp-review-intelligence-agent
python3 -m venv .venv && source .venv/bin/activate     # Windows: python -m venv .venv && .venv\Scripts\activate
pip install -e .
cp .env.example .env                                     # Windows: copy .env.example .env
```

### Option A — local, free: Ollama (default)

```bash
curl -fsSL https://ollama.com/install.sh | sh     # Windows/macOS: installer at https://ollama.com/download
ollama pull gemma3:4b                               # ~3.3 GB, runs on CPU (8 GB RAM is enough)
ollama serve                                         # if not already running as a service
review-intel check                                   # -> OK: gemma3:4b @ http://localhost:11434/v1
```

`gemma3:4b` was chosen after comparing it with `qwen2.5:7b` on the sample reviews: it follows the JSON
schema (Ollama enforces it with a grammar), reads Hindi and Tamil correctly and is about twice as fast.
On a 12-core CPU without a GPU it takes roughly 60–90 s per review (two LLM calls). Any larger model
or a cloud model (Option B) only improves the scores in `eval/REPORT.md`.

### Option B — any OpenAI-compatible cloud API

Edit `.env`:

```
LLM_BASE_URL=https://api.openai.com/v1      # or Groq, Together, Gemini's OpenAI endpoint, ...
LLM_API_KEY=sk-...
LLM_MODEL=gpt-4o-mini
```

No code changes needed; the client only uses the chat-completions API with JSON mode.

## Usage

### CLI

```bash
review-intel analyze --input samples/reviews_input.xlsx --output report.xlsx
review-intel analyze -i reviews.xlsx -o report.xlsx --config my_attributes.yaml --workers 4   # cloud API
review-intel check                                                                            # connectivity test
```

Progress is printed per review; failures are recorded on the row and never abort the batch.

### Streamlit UI

```bash
streamlit run app.py
```

Upload the Excel, click **Analyse reviews**, preview all four sheets, download the report.
The second tab analyses a single pasted review for quick demos.

### Tests

```bash
pytest        # 78 tests, uses a fake LLM, runs in <1 s
pip install ruff && ruff check .   # lint (config in pyproject.toml)
```

### Evaluation against golden sets

Two golden sets, both model-free to score:

| Set | Source | Size | What it checks |
|---|---|---|---|
| `eval/golden.yaml` | hand-written from the sample reviews | 16 | overall sentiment, required attributes + sentiment (parent-group or attribute level), status per row, prompt-injection resistance (R116) |
| `eval/semeval/` | **SemEval-2014 Task 4** restaurant gold test set (Pontiki et al.), sampled by `scripts/make_semeval_golden.py` | 40 sentences, 1,025-label corpus | real reviews with human aspect-category labels (food / service / ambience / price → Food / Service / Environment / Value), `conflict` → Mixed |

```bash
review-intel eval --results samples/reviews_output.xlsx                       # -> eval/REPORT.md + report.json
review-intel analyze -i eval/semeval/reviews_input.xlsx -o eval/semeval/output.xlsx
review-intel eval --results eval/semeval/output.xlsx --golden eval/semeval/golden.yaml --out eval/semeval
python scripts/dashboard.py --report eval/report.json --report eval/semeval/report.json   # runs pytest + ruff, writes eval/dashboard.html
```

Results of the committed runs (`gemma3:4b` on CPU, see `eval/REPORT.md` and `eval/semeval/REPORT.md` for every miss):

| Golden set | Rows | Sentiment accuracy | Attribute recall | Attribute sentiment accuracy | Status accuracy |
|---|---|---|---|---|---|
| Hand-written sample (incl. Tamil, Hindi, sarcasm, prompt injection) | 16 | 86.7% | 86.5% | 93.8% | 100% |
| SemEval-2014 restaurant gold (human labels) | 40 | 90.0% | 84.1% | 92.5% | 100% |

Metrics: sentiment accuracy, attribute recall (expected attribute found), attribute sentiment accuracy
(found with the right polarity), status accuracy, rating-consistency rate, and a list of every miss so a
reviewer can see exactly where the model disagrees with the labels. The committed `eval/REPORT.md` is the
score of the committed `samples/reviews_output.xlsx`.

## Input Excel

First sheet, one review per row. Header names are case-insensitive.

| Column | Required | Notes |
|---|---|---|
| Review ID | yes | unique reference |
| Review Text | yes | any language |
| Brand Name | no | enables brand-specific custom attributes |
| Business Name | no | store / location name; used in the per-location breakdown |
| Business Category | no | free text, e.g. "Multi-speciality Hospital" → matched to a taxonomy category by keywords |
| Business Description | no | extra context for the model |
| Star Rating | no | 1–5, supporting context only |
| Language | no | expected language hint |
| Custom Attributes | no | comma-separated extra attributes for this review |

## Output Excel

1. **Review Summary** – one row per review: Review ID, Brand Name, Business Name, Business Category,
   Star Rating, Review Text, Overall Sentiment, Overall Sentiment Score, Rating Sentiment, Rating Consistency
   (Consistent / Mismatch / N/A), Customer Experience, Key Topics,
   Positive Aspects, Negative Aspects, Customer Intent, Complaint Category, AI Analysis, Attributes Found,
   Processing Date, Status (Success / Partial / Failed), Error Details.
2. **Attribute Sentiment** – one row per attribute per review: Review ID, Business Name, Attribute ID,
   Attribute, Parent Attribute, Attribute Category, Sentiment, Sentiment Confidence, Customer Feedback,
   Evidence / Review Text, Attribute Importance, Recommended Improvement Area.
3. **Recurring Attributes** – brand-wide: Attribute, Parent Attribute, Mentions, Positive, Negative,
   Neutral, Mixed, Net Score (−1..1), Positive Share %, Signal (Strength / Mixed / Improvement Area).
4. **Attributes by Location** – the same counts per Business Name, to compare stores.

`Status` is `Partial` when the review-level analysis succeeded but the attribute-level call failed, or when
the review has stars but no text (sentiment then comes from the rating alone, with confidence 0.5).
`Failed` rows (no text and no rating, model errors) carry the reason in `Error Details`.

## Configuring attributes

`config/attributes.yaml`:

```yaml
categories:
  healthcare:
    display_name: Hospital / Healthcare
    aliases: [hospital, clinic, pharmacy, diagnostic, ...]   # matched against "Business Category"
    attributes:
      Clinical:   [Doctor Expertise, Treatment Quality, Patient Care]   # parent -> children
      Service:    [Staff Behaviour, Waiting Time, Appointment Management]
brands:
  Apollo Pharmacy:
    custom_attributes:
      Brand Specific: [Medicine Availability, Home Delivery]
```

Unknown categories fall back to `default`. The model may still add an attribute that is clearly
discussed but not configured; it is written with `Parent Attribute = Other`, so new themes surface
instead of being lost.

## Design notes

- **Two-level analysis** matches the brief: level 1 understands the whole review, and its summary is
  passed into level 2 so attribute sentiment is judged in context (e.g. sarcasm in "Truly a five-star
  experience" is not read as praise).
- **Deterministic structure, probabilistic content.** The LLM only fills typed JSON; everything else
  (taxonomy, IDs, reconciliation, aggregation, Excel layout) is plain code and unit-tested.
- **Provider-agnostic.** One small client over the OpenAI SDK; Ollama by default so the prototype runs
  with no API key or cost.
- **Failure isolation.** Each review is independent; model errors, bad JSON, empty text are recorded on
  that row with a status and reason.
- **Scale path.** `--workers N` parallelises calls against a cloud endpoint. For very large files the same
  `analyze_many` can be driven by a queue worker; the pipeline has no shared mutable state.

## Security and safety

- **Untrusted input.** Review text may contain instructions aimed at the model; the system prompt marks
  it as untrusted content to analyse, never to obey, and the output is constrained to a typed JSON schema
  that is validated in code.
- **No formula injection.** Every cell written to Excel is forced to text, so a review such as
  `=HYPERLINK(...)` opens as plain text, never as a live formula.
- **Input validation.** Blank or duplicate Review IDs are rejected before any model call.
- **No secrets in the repo.** `.env` is git-ignored; the API key is only sent to the configured endpoint.
- **Failure isolation.** A model error on one review never aborts the batch or leaks into another row.

## Architecture

```
┌──────────────── interfaces ────────────────┐
│  cli.py  (review-intel analyze/eval/check) │   app.py (Streamlit: bulk Excel + single review)
└──────────────────────┬─────────────────────┘
                       ▼
┌──────────────── pipeline (pure Python, unit-tested) ───────────────────────────────────────┐
│ excel_io.read_reviews ─▶ analyzer.ReviewAnalyzer.analyze (per review, independent) ─▶ excel_io.write_results
│                              │                                                             │
│                              ├─ rating.py        stars → implied sentiment (star-only rows)│
│                              ├─ level 1          prompts.review_level_prompt ─▶ llm ─▶ ReviewLevelResult
│                              ├─ taxonomy.resolve category aliases + brand + custom attrs   │
│                              ├─ level 2          prompts.attribute_level_prompt(summary, taxonomy) ─▶ llm ─▶ AttributeLevelResult
│                              ├─ rating.py        text sentiment vs stars → Rating Consistency
│                              └─ status           Success / Partial / Failed + Error Details │
│ aggregate.py: recurring attributes, brand-wide and per location (sheets 3 and 4)            │
└───────────────────────────────────────────────┬────────────────────────────────────────────┘
                                                ▼
┌──────────────── LLM client (llm.py) ───────────────────────────────────────────────────────┐
│ OpenAI SDK → any /v1 endpoint (Ollama by default) · JSON-object mode + pydantic validation  │
│ · example shape in the prompt · validation error fed back, up to N retries · token cap      │
│ · typographic-quote repair · connection retries with back-off                              │
└────────────────────────────────────────────────────────────────────────────────────────────┘
┌──────────────── configuration ─────────────┐  ┌──────────────── quality ──────────────────────┐
│ .env (endpoint, model, timeout, retries)   │  │ tests/ (78, FakeLLM) · eval/golden.yaml        │
│ config/attributes.yaml (taxonomy, brands)  │  │ eval/semeval (public benchmark) · evaluation.py│
└────────────────────────────────────────────┘  │ scripts/dashboard.py → eval/dashboard.html     │
                                                └────────────────────────────────────────────────┘
```

Control flow per review: read and validate the row → if the text is empty, derive sentiment from the
stars and mark `Partial` → level-1 call → resolve the taxonomy for the category → level-2 call with the
level-1 summary as context → reconcile attribute ids against the taxonomy (unknown ones become
`Other`) → cross-check text sentiment against the stars → write the row. Any exception is caught per
review and recorded as `Failed` with the reason, so one bad review never stops the batch.

## Component breakdown

| Module | Lines | Responsibility | Tests |
|---|---|---|---|
| `llm.py` | 175 | OpenAI-compatible client; validated JSON completions; retries, token cap, JSON repair | `test_llm.py` (13) |
| `analyzer.py` | 170 | Two-level analysis, status/error isolation, batch runner with optional workers | `test_analyzer.py` (9) |
| `excel_io.py` | 173 | Input validation (blank/duplicate ids), 4-sheet report, formula-injection-safe cells | `test_excel_and_aggregate.py`, `test_safety.py` |
| `taxonomy.py` | 112 | YAML taxonomy, whole-word category alias matching, brand and per-review custom attributes | `test_taxonomy.py` (5), `test_category_matrix.py` (29) |
| `evaluation.py` | 106 | Golden-set scoring: sentiment, attribute recall, attribute sentiment, status | `test_evaluation.py` (3) |
| `prompts.py` | 75 | System role (brief §3E), level-1 and level-2 prompts, untrusted-input framing | covered through `test_analyzer.py` |
| `schemas.py` | 66 | Pydantic models the LLM must satisfy | validated in every analyzer test |
| `aggregate.py` | 53 | Recurring attributes across reviews and per location | `test_excel_and_aggregate.py` (6) |
| `config.py` | 52 | Settings from `.env` | `test_llm.py` |
| `rating.py` | 30 | Star-implied sentiment, text-vs-stars consistency | `test_rating.py` (5) |
| `cli.py` | 79 | `analyze`, `eval`, `check` commands | smoke-tested in the live runs |
| `app.py` | — | Streamlit UI over the same functions | manual |

Total: about 1,100 lines of source, 78 tests that run in under two seconds, and no agent framework.

## How it was built

The work ran from the evening of 8 December to the morning of 9 December 2026, in this order. Each
step is visible in the git history.

1. **Requirement analysis.** Every bullet of the brief's Agent 3 section was turned into a row of the
   coverage table above before any code was written, so nothing was left to interpretation later.
2. **Domain research.** ProManage's public product (multi-location brands, Indian verticals, theme-level
   review grouping) shaped the data model (Brand → Location → Review), the per-location recurring
   attribute sheet and the sample data (bank, pharmacy, hospital, QSR, auto service, Tamil and Hindi).
3. **Design decisions.** Local Ollama through the OpenAI SDK so the prototype runs with no key; typed
   JSON validated by pydantic instead of free text; two sequential LLM calls as the brief describes; all
   deterministic logic (taxonomy, reconciliation, aggregation, Excel) in plain code so it can be unit-tested.
4. **Build and test.** Modules were written bottom-up (client → schemas → taxonomy → prompts → analyzer →
   Excel → CLI → Streamlit) with tests at each layer using a fake LLM. A review pass then hardened input
   handling, retries and exception chaining, and ruff was made clean.
5. **First live runs** with `qwen2.5:7b` found the first real defects: the model mangled Hindi and Tamil
   text and was slow on CPU. `gemma3:4b` read both scripts correctly and ran faster, so it became the
   default. The choice was later measured on the full golden set with `scripts/benchmark_models.py`
   (`eval/benchmark/REPORT.md`, same input, same settings, CPU only):

   | Model | Per review | Total (16) | Sentiment | Attribute recall | Attribute sentiment |
   |---|---|---|---|---|---|
   | `gemma3:4b` | 133 s | 35.6 min | 93.3% | 86.5% | 100% |
   | `qwen2.5:7b` | 195 s | 52.0 min | 73.3% | 86.5% | 100% |

   Both find the same attributes with the same polarity; qwen loses on the overall verdict (it called the
   Hindi loan review Positive and the Tamil bank review Mixed, where the text and the golden set say Mixed and
   Negative) and takes half as long again.
6. **Model-behaviour defects fixed in code, not by hand-editing output.**
   - Under grammar-constrained JSON, gemma closed strings with typographic quotes, so a string never
     ended and one call ran for almost ten minutes. Fix: JSON-object mode by default, a per-completion
     token cap, and a repair step that fixes typographic quotes in delimiter positions before validation.
   - The model sometimes echoed the JSON schema instead of filling it. Fix: the prompt shows an example
     of the expected shape, and every correction message repeats it.
   - Speed praise ("served within minutes") was labelled Negative for the waiting-time attribute. Fix: an
     explicit prompt rule.
7. **Evaluation harness.** A hand-written golden set for the 16 sample reviews, then a sample of the
   public SemEval-2014 Task 4 restaurant gold set (real reviews with human aspect labels) so the scores
   are not only against our own expectations. The `eval` command scores any run; the dashboard script puts
   tests, lint and evaluation on one page.
8. **Security pass.** Untrusted-input framing in the system prompt, a prompt-injection review in the
   sample set and golden file, formula-safe Excel cells, no secrets in the repo.
9. **Final runs and commit.** The sample set (16 reviews) and the SemEval sample (40 sentences) were run
   with the final code and model; their outputs, reports and dashboard are committed so a reviewer can
   read the results without installing a model.

Results of those runs are in the Evaluation section above. Known remaining weaknesses are listed under
Limitations, and `docs/ENGINEERING_LOG.md` records every defect with its symptom, diagnosis, fix and commit.
`scripts/benchmark_models.py` runs the same golden set through several chat models and reports accuracy and
seconds per review side by side (`eval/benchmark/REPORT.md`).

## Limitations

- Confidence scores are model self-estimates, not calibrated probabilities (as the brief itself notes).
- Local 7B models are slower and slightly less precise than frontier models; evidence quotes are
  occasionally paraphrased rather than verbatim. Switching `LLM_MODEL` to a larger model improves this.
