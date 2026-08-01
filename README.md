# Business Report Agent — Supervisor/Worker Multi-Agent System

A system that answers natural-language business questions by cross-referencing
**structured data**, **external context (news)**, and **visualization**, using
a supervisor/worker pattern orchestrated with LangGraph.

Inspired by a real enterprise BI problem, implemented here with open synthetic
data for public portfolio use.

![Business Report Agent demo](docs/capture1.png)
![Business Report Agent demo](docs/capture2.png)
![Business Report Agent demo](docs/capture3.png)
![Business Report Agent demo](docs/capture4.png)
![Business Report Agent demo](docs/capture5.png)
## Architecture

```mermaid
graph TD
    A[User: business question] --> B[Supervisor: plan_node]
    B --> C[DATA Worker: text-to-SQL over DuckDB]
    C --> D[NEWS Worker: contextual web search]
    D --> E[VIZ Worker: chart generation with Plotly]
    E --> F[Supervisor: assess_confidence + synthesize_node]
    F --> G[Executive report + sources + confidence]
```

- **DATA Worker**: turns the question into SQL (with schema grounding via
  `data/schema.md`), executes it against DuckDB, and summarizes the
  quantitative findings — without inventing numbers not present in the results.
- **NEWS Worker**: uses the DATA Worker's summary to generate a more precise
  search and find external context that explains the finding (or confirms
  there is no external explanation).
- **VIZ Worker**: decides the appropriate chart type and generates it.
- **Supervisor (assess_confidence + synthesize)**: first evaluates, in a
  structured way, how well-supported any causal explanation is; then drafts
  the report using that same assessment — so the confidence number and the
  text never contradict each other. If the data shows an anomaly but no news
  explains it, **the report says so explicitly** instead of hallucinating a
  cause — this is the project's central design decision.

## The "hidden event" used to test the system

The synthetic dataset (`data/generate_data.py`) injects a real 18% drop in
industrial product sales in the **LATAM-North region during Q3 2025**,
simulating a supplier disruption. The system must discover this by
cross-referencing the DATA Worker (detects the numeric drop) with the NEWS
Worker (searches for context that explains it).

Test question:
> "Why did industrial product sales drop in LATAM-North in Q3 2025?"

## Stack

| Component | Tool |
|---|---|
| Orchestration | LangGraph (explicit state graph) |
| LLM | Claude API (Anthropic) |
| Data | DuckDB (local, no infra) |
| Web search | `ddgs` (default, free, no API key) — Tavily optional |
| Visualization | Plotly |
| Backend | FastAPI |
| Demo UI | Streamlit |
| Eval | Custom harness (`tests/eval_harness.py`) |

## Setup

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\Activate.ps1
pip install -r requirements.txt

cp .env.example .env
# edit .env and set your ANTHROPIC_API_KEY

python data/generate_data.py   # generates data/sales.duckdb
```

## Usage

**Interactive demo (Streamlit):**
```bash
streamlit run streamlit_app.py
```

**API (FastAPI):**
```bash
uvicorn app:app --reload
# POST http://localhost:8000/report  {"query": "..."}
```

**Evaluation** (consumes real API credits — see cost note below):
```bash
python -m tests.eval_harness
```
Runs a fixed set of questions and measures success rate, expected-keyword
coverage in the report, average supervisor confidence, and latency — useful
for catching regressions when changing prompts or models. If a case fails,
the generated SQL and error message are saved to `tests/eval_results.json`
so it can be debugged without rerunning the pipeline.

### Approximate cost per question

Each question triggers ~8 calls to the Claude API (plan -> SQL -> summary ->
search -> search summary -> chart type -> confidence assessment -> final
draft). The eval harness runs 3 questions by default (~24 calls per full
run). Web search (`ddgs`) is free and does not consume Anthropic credits.

## Design decisions (worth discussing in an interview)

1. **DATA -> NEWS is sequential, not parallel**: the NEWS Worker uses the
   DATA Worker's summary to generate a more targeted search instead of
   searching blindly. Trade-off: more latency, better precision. A v2 could
   parallelize NEWS and VIZ since both only depend on DATA.
2. **Confidence is a structured model judgment, not an external heuristic**:
   see bug #3 below — this was the project's most important design fix.
3. **Swappable search provider (`ddgs` <-> Tavily)**: the worker doesn't
   depend on a specific provider, only on the `web_search()` function —
   makes it easy to swap to a paid provider for better production quality.
4. **Explicit schema grounding, including date range**: the text-to-SQL step
   receives a data dictionary as context (`data/schema.md`) instead of
   trusting the LLM to "guess" the structure — reduces hallucination of
   columns/tables and of comparisons against periods with no data.
5. **SQL kept outside JSON**: arbitrary code should not travel inside JSON
   fields if it can be avoided — see bug #2 below.

## Bugs found and fixed

Documented in the actual chronological order they appeared while testing the
system — not an idealized list, the real debugging process.

### 1. Invalid JSON from literal line breaks in SQL fields

When the LLM was asked to return SQL inside a JSON field (`{"sql": "..."}`),
it sometimes formatted it "nicely" with real line breaks inside the string,
which is invalid per the JSON spec (`json.loads` failed with
`"Unterminated string"`) even though the content was semantically correct.
This caused the DATA Worker to fail silently.

**Fix:** `src/utils/json_parse.py` — a parser with progressive degradation
(extracts the balanced `{...}` block, retries with `strict=False` to tolerate
control characters, and as a last resort normalizes line breaks to spaces).

### 2. Double quotes in SQL breaking JSON, non-reproducibly

After the previous fix, the same type of error came back intermittently.
This time the cause was different: DuckDB allows (and the model sometimes
chose) double-quoted identifiers or aliases
(`SELECT "date", SUM(revenue) AS "Total Revenue"`), and those unescaped
double quotes immediately break a JSON string, no matter how robust the
parser is. Unlike the line-break bug, this one has no reliable fix *inside*
JSON.

**Root fix (not another patch):** JSON was removed for this step entirely.
The DATA Worker now requests SQL between plain-text delimiters
(`<sql>...</sql>`) and extracts it with a simple regex. The content is
copied verbatim — no escaping required at all. **General lesson:** don't
nest arbitrary code inside JSON fields if you can avoid it; delimited text
+ regex extraction is more robust than chasing every way escaping can fail.

### 3. Confidence number inconsistent with the report's own narrative

The confidence badge showed 85% while the report text explicitly concluded
"Confidence: LOW". The cause: the number was computed with a separate,
simplistic heuristic (`if data_result.error: 0.2 elif not
news_result.findings: 0.5 else: 0.85`) that only checked whether search
*returned* results, not whether they were *relevant* — while the model,
when drafting the narrative, did evaluate relevance and reached a different
conclusion. Two sources of truth that never talked to each other.

**Fix:** a new `assess_confidence()` function — asks the model for an
explicit, structured judgment ("generic sources don't count as strong
support even if they exist"), and that judgment is passed to the drafting
step with instructions not to contradict it. A single source of truth for
both.

### 4. Numeric hallucination in the summary step (the most important bug)

The DATA Worker correctly executed a query comparing 2024 vs. 2023, but the
database only contains records from 2024-01-01 onward — 2023 doesn't exist
at all. The SQL correctly returned zeros/NULL for 2023. However, when asked
to *summarize* those results in prose, the model invented a specific,
non-zero figure for "2023 units" and presented it as an "inconsistency
finding worth investigating".

This is the most dangerous bug in the project because **it doesn't crash**
— the system doesn't report `error: true`, it produces a report that looks
trustworthy and isn't. Without access to the trace, there was no way to
notice it.

**Mitigations applied:**
1. `data/schema.md` now explicitly documents the covered date range, so the
   DATA Worker knows that asking about 2023 returns zeros due to missing
   data, not a real drop.
2. The summary prompt now explicitly forbids using numbers that don't
   literally appear in the returned rows, and requires reporting zero/NULL
   columns as "no data" rather than as an anomaly.

**What this does NOT fully fix:** neither mitigation guarantees with 100%
certainty that the model won't invent a number again — they reduce
probability, they are not a mathematical proof. The real long-term
mitigation would be **programmatic grounding verification**: comparing
every number in the summary/report against the exact values in `rows`
before accepting it, and regenerating if there's no match. See "Future
extensions" below.

### 5. Markdown contamination in search queries

The NEWS Worker sometimes wrapped the generated query in markdown bold and
decorative quotes (`**"US West consumer spending trends"**`), and those
characters leaked literally into the `ddgs` search, degrading result quality.

**Fix:** regex cleanup (`re.sub(r"[*_]+", "", raw_query)`) before using the
query, instead of only `.strip('"')`, which didn't cover this case.

### 6. SQL truncated mid-query, and the planner requesting non-existent columns

A complex question caused the DATA worker to fail with `sql: null, error:
true` and no further detail. Two compounding causes:

1. **The planner didn't have the schema.** `plan_node` generated the DATA
   subtask without ever seeing `schema.md`, so it asked for breakdowns by
   "customer segment" and "product subcategory" — columns that don't exist
   in the table at all. This likely bloated the SQL the model tried to write.
2. **The response got truncated.** The resulting query was long enough that
   the model's output hit `max_tokens=1000` before it could close the
   `</sql>` tag, and the regex extraction (correctly) refused to guess at
   an incomplete match, returning `None`.

The trace also didn't help: it only logged `sql` and `error`, not the
actual failure reason, making this harder to diagnose than it should have been.

**Fixes:**
1. `plan_node` now receives the real schema before drafting the DATA
   subtask, and the prompt explicitly forbids requesting dimensions that
   aren't in the schema.
2. `max_tokens` raised from 1000 to 2000 for the SQL generation call.
3. SQL extraction now has a fallback: if `<sql>` opens but never closes
   (truncation), it takes everything after the opening tag instead of
   failing outright — DuckDB then reports a specific syntax error instead
   of a generic "no `<sql>` block found".
4. The trace now includes `error_detail` (a snippet of the actual error
   message) whenever a worker fails, so failures are diagnosable from the
   trace alone, without guessing or rerunning the pipeline.

### 7. Dollar signs rendered as LaTeX instead of currency

Report text like `$98,608.86 ... $130,349.21` rendered as garbled math
notation in the UI instead of plain currency figures. The cause: Streamlit's
markdown renderer treats a pair of literal `$` characters as KaTeX math
delimiters, so everything between two dollar signs anywhere in the text
gets parsed as a LaTeX formula. This has nothing to do with the agents or
the LLM output — it's a Markdown/LaTeX integration quirk that anyone
rendering financial figures in Streamlit will eventually hit.

**Fix:** escape every `$` as `\$` before passing the report text to
`st.markdown()`, forcing it to render as a literal character instead of
opening math mode.

## Future extensions (v2)

- **Grounding verification**: programmatically compare every number in the
  final report against the actual data returned by SQL before accepting the
  report — the most valuable extension given bug #4.
- Parallelize NEWS and VIZ with LangGraph fan-out (both only depend on DATA).
- Add a "sector comparables" worker (a fourth worker).
- Integrate Langfuse for detailed token/cost tracing per step.
- Human-in-the-loop: pause before `synthesize` if `confidence < 0.5`.

## License

MIT — see [LICENSE](LICENSE).
