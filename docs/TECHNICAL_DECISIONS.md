# Technical Decisions

Short, dated records of significant technical decisions and their reasoning to answer the "why"
behind the architecture is discoverable without archaeology through commit history or chat
logs. Each entry follows a lightweight ADR (Architecture Decision Record) shape: context,
decision, consequences.

---

## TD-001: Hexagonal architecture (Ports & Adapters) over layered/Clean Architecture

**Context:** The project has two known, planned swap points: the input format (CSV now, PDF/
screenshot OCR later) and the reasoning engine (simple rule-based now, neurosymbolic/
knowledge-graph reasoning for future development). The architecture needs to make
these swaps cheap.

**Decision:** Use Hexagonal Architecture. The domain layer (`domain/`) defines abstract
interfaces ("ports") for input, validation, feature extraction, reasoning, and output.
Concrete implementations ("adapters") live outside the domain and depend on it, never the
reverse. A single composition root (`main.py`) wires concrete adapters into the pipeline.

**Consequences:** Swapping the reasoning engine means writing a new adapter that implements
`ReasoningPort` and changing one line in the composition root, not touching the pipeline,
domain models, or any other adapter. Full Clean Architecture's additional concentric layers
(entities/use-cases/interface-adapters/frameworks) were deliberately not adopted since the
project's actual swap points don't justify that many layers, and adding them would be
unjustified ceremony for a PoC of this size.

---

## TD-002: Python over Go

**Context:** The author's day job is backend engineering (context not specified as Go, but
common in Indonesian fintech); the question was which language to write this platform in.

**Decision:** Python.

**Reasoning:** The project's own stated end goal is to swap the rule-based reasoning engine
for a neurosymbolic AI engine over a knowledge graph, post-master's. That ecosystem
(`rdflib`/`owlready2` for knowledge graphs, `PyTorch Geometric`/`DGL` for graph learning,
`networkx` for graph manipulation) is overwhelmingly Python-native, with no comparable Go
equivalent. Writing the PoC in Go now would mean the planned reasoning-engine swap becomes a
full platform rewrite rather than a plug-in, defeating the purpose of TD-001's architecture.
Secondary factors: the companion synthetic-data-generator sub-project is already Python
(pandas/numpy), and Python's PDF/OCR ecosystem (for the planned future input format) is
richer than Go's.

**Consequences:** Accepting Python's weaker raw performance and concurrency story versus Go is acceptable, since this is a research PoC, not a high-throughput production payment system.

---

## TD-003: Feature Extraction and Rule Engine are separate pipeline stages

**Context:** It would be simpler to combine "compute signals from transactions" and "judge
those signals" into a single stage.

**Decision:** Keep them strictly separate. Feature Extraction produces only descriptive,
non-judgmental facts (e.g. `revenue_cv: 0.12`); the Rule Engine consumes those facts and
produces judgments (pass/fail, score contribution, explanation).

**Reasoning:** This is what makes the reasoning-engine swap (TD-002) real rather than
aspirational. If judgment logic leaked into Feature Extraction, a future neurosymbolic engine
would need the same facts recomputed in a compatible way, effectively rebuilding this layer
too. Keeping it purely descriptive means the future engine can consume identical input to
today's rule engine.

**Consequences:** Slightly more code/indirection than a combined stage would need. Judged
worth it given the swap is a stated project goal, not a hypothetical.

---

## TD-004: Validation failures produce `null` score + `not_assessed`, never a low numeric score

**Context:** A merchant with insufficient transaction history or a data-integrity red flag
could either (a) be given a low score reflecting "high risk," or (b) be excluded from scoring
entirely with a null score and explanation.

**Decision:** (b). `score: null`, `decision: "not_assessed"`, with a specific explanation of
what failed validation and why.

**Reasoning:** A merchant who was never actually assessed is not the same as one assessed and
found risky, collapsing them into the same numeric scale misrepresents what the engine did.
This is also more consistent with POJK 29/2024 Pasal 2's "tidak menyesatkan" (not misleading)
principle: implying a risk judgment was made when none occurred would be misleading, even if
unintentionally.

**Consequences:** Downstream consumers (e.g. a future API or loan-officer UI) must handle four
outcomes: `eligible`, `manual_review`, `not_eligible` and `not_assessed`, instead of a simple
pass/fail. This is a deliberate, disclosed complexity.

---

## TD-005: Rule weights are hand-assigned constants in external config, not learned parameters

**Context:** "Weights" in a rule-based system and "weights" in a machine learning model are
different concepts that share a name; it would be easy to over-engineer this PoC by importing
ML-style weight-tuning machinery (e.g. optimizing weights against a loss function) where none
is needed.

**Decision:** Weights are simple, hand-assigned point contributions (e.g. `+20`/`-20`) per
rule, justified by one-line domain reasoning each, stored in `config.json`. No fitting,
training, or optimization procedure is applied to them.

**Reasoning:** This PoC's rule engine is deliberately the *simple, swappable* half of the
architecture (see TD-001, TD-003). The sophistication is meant to arrive later via the
neurosymbolic engine, not be smuggled into this stage via ML-style weight learning that would
blur the "simple baseline vs. sophisticated future engine" distinction the project is built
around.

**Consequences:** Weights and rule limits are set from domain reasoning (what a lender would
tolerate), each with a one-line justification. They are not fitted to the fixtures. The
synthetic fixtures and their `expected_eligible` labels are a sanity check on behaviour only;
tuning thresholds to those labels would be circular. The thresholds are therefore not validated
against real repayment outcomes, which is listed as a limitation in the README.

---

## TD-006: Single external config file (JSON) for all tunable values

**Context:** Rule weights, score thresholds, and validation minimums could live scattered
across code, in multiple config files, or in one place.

**Decision:** One `config.json` file holds validation minimums, score thresholds
(including the eligible/review/reject bands), and per-rule weights/enabled flags.

**Reasoning:** For a PoC-stage project, "what's configurable" should be answerable by opening
one file, not by searching the codebase. JSON was chosen over YAML for readability preference;
comment-like documentation is included via `_note`/`_comment` keys since standard JSON has no
native comment syntax.

**Decision:** One `config.json` file holds validation minimums, score thresholds (the
eligible/review bands), and per-rule weights and limits. A rule is active if and only if it has
a block under `rules`; removing the block disables it, and an unknown rule name fails at
startup.

---

## TD-007: Functional Core, Imperative Shell

**Context:** Rules and scoring need to be easy to test and easy to replace.

**Decision:** Feature extraction, rules, scoring and the decision are pure functions of plain
data (`Features`, lists of `RuleResult`, config dicts). Only adapters at the edges do I/O:
reading CSV, writing JSON, loading config. `assess_merchant` only sequences them.

**Reasoning:** Each rule is tested with a hand-built `Features` object and no files. Results
are deterministic, and a new reasoning engine can reuse the same scoring and decision code.

**Consequences:** Data crosses stage boundaries as dataclasses, which adds some boilerplate.

## TD-008: Fair treatment of temporary shocks

**Context:** A temporary closure (fire, renovation, illness) distorts whole-series statistics.
In a simulation, one shock with partial recovery doubled the residual CV of an otherwise flat
merchant (0.072 to 0.141) and made the trend read about -77% over a year. Naive scoring would
punish the same event in several rules.

**Decision:**
1. A shock is 5 or more consecutive zero-sales days, with at least 80% active days in the 14
   days on each side.
2. Stability and trend are measured within the segments between shocks, so the closure and
   the level shift are not read as instability or decline.
3. The shock is judged once, by `shock_recovery`: the ratio of average daily sales in the 28
   days after versus before (the worst ratio across shocks) must be at least 0.8, with at most
   2 shocks per observation window.
4. A rule that does not apply (no shock) is marked `applicable=False` and drops out of that
   merchant's maximum score.
5. The gap rule ignores recognised shock days and regular weekly closure days.

**Reasoning:** Merchants with and without a shock should be judged on equal ground. The ratio
0.8 comes from lender reasoning: a permanent 20% revenue loss can consume most of a small
warung's profit margin. A cap of 2 allows one holiday closure plus one accident.

**Consequences:** Shock-detection parameters (5 days, 14-day window, 80%) are defaults in the
extractor, not in `config.json`. A Lebaran closure looks identical to an accident, since there
is no holiday calendar. A permanently closed business has no recovery window, so it is handled
separately (TD-011). Pooling slopes across segments can shift the measured trend of a strongly
growing merchant (one simulation moved 89.6% to 100.4%), which was not decision-changing.

---

## TD-009: Score aggregation and Bahasa Indonesia explanations

**Decision:** Each applicable rule contributes between -w and +w. The score is
`scale_max * (sum of contributions + M) / (2M)`, where M is the sum of maximum points of the
applicable rules, clamped to 0 to `scale_max`. Each rule returns its own explanation in Bahasa
Indonesia, including the measured value and the limit, from a dedicated messages module.

**Reasoning:** POJK 29/2024 Pasal 32 requires an explanation in Bahasa Indonesia. The earlier
formula floored a raw total of 0 to a score of 0, which was too harsh. Normalising by the
applicable maximum is what makes shocked and unshocked merchants comparable.

**Consequences:** Adding or removing a weighted rule changes how much each other rule counts.
Thresholds must be re-examined whenever the rule set changes. This is why TD-010's blocker has
no weight.

---

## TD-010: Decision policy and approval blockers

**Decision:** `eligible` at a score of 80 or more, `manual_review` from 50 to 79, `not_eligible`
below 50. A weightless rule with `blocks_approval` caps an `eligible` decision at
`manual_review` when it fails.

**Reasoning:** With the current weights (20, 15, 15, 10), a score of 80 or more means no
stability, trend or gap rule failed. A failed recovery alone (-10, giving 83) is tolerated. An
earlier config value of 70 let a merchant with a single failed 15-point rule be auto-approved
(the declining and event-based fixtures), which contradicts the intended policy. The blocker is
separate from the score because "is the business still trading" is a different question from
"how did it behave while trading".

**Consequences:** Score and decision can legitimately differ (a score of 100 with
`manual_review`). Document this in the README.

---

## TD-011: Explicit assessment date (`as_of`)

**Context:** A business that stopped trading leaves no dip to detect; the data just ends.

**Decision:** The use case takes an `as_of` date. The CLI defaults to today. The library
default (`None`) means the last transaction date, so historic fixtures are not flagged merely
for being old. `days_since_last_transaction` feeds the `recent_activity` rule (limit 14 days).

**Consequences:** Tests of the ended-business case must pass `as_of` explicitly. A future API
caller who omits it loses this protection, so the API should require the date or default to
today.

---

## TD-012: Input errors become `not_assessed`

**Decision:** Input adapters raise `InvalidInputError` with a Bahasa Indonesia reason (empty
file, missing columns, an invalid value with its line number, more than one merchant).
`assess_merchant` converts it to `not_assessed` for merchant `UNKNOWN`. A missing file still
raises, as an operator error.

**Reasoning:** This extends TD-004. A malformed file is not a risk judgment, so it never
produces a score.

**Consequences:** User-facing reason strings live in the adapters.
---

## TD-013: HTTP API as a stateless inbound adapter (FastAPI)

**Context:** A web front end (the separate `fe_credit_scoring_engine` project) needs to run the
engine from a browser. Until now the CLI (`main.py`) was the only entry point. The companion
generator project gets its own API; the two services are deliberately independent.

**Decision:** Add an inbound adapter in `adapters/http/` built with FastAPI and served by
uvicorn. It reuses `main.build_pipeline()` and calls `domain.assess.assess_merchant`
unchanged. Endpoints, all under `/api/v1`:

| Method & path | Purpose |
|---|---|
| `GET /health` | liveness |
| `GET /rules` | active rules, weights, limits and decision thresholds, read from `config.json` |
| `POST /assessments` | `multipart/form-data`: `file` (CSV, required), `as_of` (optional, default today, as TD-011 asks of an API), `years_operated` and `location` (optional) |

The upload goes straight to `CsvInput.parse` as an in-memory `BytesIO` (pandas reads
file-like objects), so no temp files are written. The optional profile fields are applied by
`ProfileOverridingInput`, a small wrapper around the input port inside the HTTP adapter; no
rule uses them yet. The API is **stateless**: nothing is stored, and persistence stays on the
roadmap (the SQLite adapter is not wired in). The browser relays data between the services:
it downloads the CSV from the generator API and uploads it here. The engine never calls the
generator.

**Consequences:** The domain, the rules and the CLI are untouched; the HTTP adapter is just
another composition of the same ports, which is what TD-001 promised. FastAPI also gives
OpenAPI docs at `/docs`, which serve as the contract for the front end.

---

## TD-014: `not_assessed` is HTTP 200; HTTP errors are only for transport problems

**Decision:** A file that cannot be assessed (too few transactions, missing columns, bad
values) returns **200** with `decision: "not_assessed"`, `score: null` and a Bahasa Indonesia
`reason`. HTTP errors are reserved for problems with the request itself: 400 for a malformed
`as_of`, 413 for an upload over 10 MB, 415 for a non-CSV upload, and 422 (FastAPI's standard
validation error) when the `file` field is missing.

**Reasoning:** This extends TD-004 and TD-012 to HTTP. "This merchant cannot be assessed" is a
valid answer from the engine, not a failure of the call, and a client should render it like
any other decision rather than through an error path.

---

## TD-015: `DictOutput` exposes `max_points` and `blocks_approval`

**Context:** The front end explains the score visually, with a waterfall from the neutral
midpoint to the final score. To do that it needs each rule's best case, which `JsonOutput`
does not print.

**Decision:** Add `adapters/output/dict_output.py`, an `OutputPort` implementation used only by
the HTTP adapter. It returns a dict with each rule's `points`, `max_points` and
`blocks_approval`. The response also carries `scoring.best_possible` (the sum of `max_points`
over applicable rules) and the thresholds. A client then reproduces the score exactly as
`domain/scoring.py` computes it: `score = 100 × (total + best) / (2 × best)`. In other words, the
waterfall starts at 50 and each applicable rule moves it by `points × 50 / best`. A test checks
this identity.

**Consequences:** The CLI output (`JsonOutput`) is unchanged. The HTTP response uses the key
`rules` where the CLI uses `explanations`.

---

## TD-016: Running the server: native venv + uvicorn, a Makefile, env vars

**Decision:**
- Run natively in the repo's `venv/` with uvicorn, from the repository root (so `domain`,
  `adapters` and `config.json` resolve). No Docker in this phase: a local proof of concept
  gains nothing from it yet, and native runs keep debugging simple. Docker stays on the roadmap.
- A `Makefile` wraps the commands: `make install` (create venv + install), `make api`
  (uvicorn with auto-reload), `make test`. The raw commands are in the README for users
  without `make`. `VENV=… make …` points it at a different venv.
- Configuration comes from environment variables with local defaults, with no `.env`
  tooling: `PORT` (8000), `CORS_ORIGINS` (`http://localhost:5173`, comma-separated),
  `ENGINE_CONFIG` (`<repo>/config.json`), `MAX_UPLOAD_BYTES` (10 MB). See
  `adapters/http/settings.py`.
- Fixed local ports by convention: engine 8000, generator API 8001, front end 5173. The
  services do not depend on each other, so start order does not matter.

**Consequences:** `python main.py …` keeps working next to the API. Running everything
locally takes one terminal per service until the front end adds a combined `make dev`.

**Update:** the "no Docker" part is superseded by TD-019. The native venv workflow stays the
way to develop; Docker is the way to run the API as a packaged service.

---

## TD-017: Two audiences for explanations (loan officer and merchant)

**Context:** The explanations were written for a BPR loan officer: measured values, limits and
terms such as "fluktuasi di luar pola tren". The merchant being assessed should understand the
result as well, so the result can be discussed with them and they know what to improve.

**Decision:**
- In the HTTP response, each rule's `explanation` and a new top-level `summary` are objects
  `{loan_officer, merchant}`. The score and the decision are unchanged. `not_assessed` results
  also get a `summary`. The loan officer's text equals `reason`, and the merchant gets a plain
  version from the validator (`ValidationResult.merchant_reason`), or a generic line when the
  CSV itself could not be read (that is a file problem, not a business problem).
- The domain keeps `RuleResult.explanation` as the loan officer's text and adds
  `merchant_explanation`. Both are written by the rule, from `messages.py`, where each merchant
  function sits under its loan-officer counterpart with the same arguments.
  `adapters/reasoning/summary.py` puts the result as a whole into words.
- Merchant writing rules: "Anda" voice, short sentences, no jargon (CV, residual, RRN,
  kontinuitas) and no limits or thresholds, at most a rounded everyday number, a "Tips:"
  sentence for every failed rule, and never a promise or refusal of credit ("Keputusan akhir
  tetap di pihak bank."). Both texts stay in Bahasa Indonesia (TD-009). Tests enforce the
  jargon and tip rules.
- A score of 100 held back by `recent_activity` (TD-010) tells the merchant that their record
  is good but there have been no recent sales, rather than blaming the score.

**Consequences:** `explanation` changed from a string to an object, which is a breaking change
for HTTP clients. The front end must read `explanation.loan_officer` (or `.merchant`). The CLI
output (`JsonOutput`) is unchanged.

---

## TD-018: CI on GitHub Actions

**Context:** The repository had no automated checks. Dockerizing the API meant changing the
dependency list, which is easy to break without noticing.

**Decision:**
- `.github/workflows/ci.yml` runs on every pull request and on pushes to `main`.
- **test job:** Ubuntu, Python 3.14 (the version used locally), pip cache, installs
  `requirements-dev.txt` and runs `python -m pytest -q` from the repository root (tests read
  `config.json` by a relative path).
- **docker job** (`needs: test`): builds the image, polls `GET /api/v1/health` for up to 30
  seconds and prints the container logs if it never answers, then posts a fixture to
  `POST /api/v1/assessments` and checks for `"decision":"eligible"`. This proves that scoring
  works inside the container, not only that it starts.
- CI was set up before the Dockerfile, so the dependency split (TD-019) was checked by tests on
  Linux first.

**Consequences:** A broken test or image fails the pull request. Images are built in CI but not
pushed to a registry; that waits until there is somewhere to deploy them.

---

## TD-019: Docker image for the HTTP API

**Context:** TD-016 kept Docker out of the first phase. It is now added so that the engine, and
later the generator and the front end, can run as packaged services and be started together.

**Decision:**
- **Dependencies split:** `requirements.txt` holds only the runtime packages (FastAPI, uvicorn,
  python-multipart, pydantic, pandas, numpy). `requirements-dev.txt` includes it and adds pytest
  and httpx. The notebook and plotting packages were dropped from the engine, because nothing in
  it imports them.
- **Image:** `python:3.14-slim`; dependencies are installed before the code is copied, so a
  code change does not reinstall them; only `config.json`, `main.py`, `config/`, `domain/` and
  `adapters/` are copied (`.dockerignore` keeps out venvs, tests, docs and git data).
- **Runtime:** uvicorn on `0.0.0.0:8000` without `--reload`, as a non-root user (uid 10001).
  The `HEALTHCHECK` calls `/api/v1/health` with Python's `urllib`, because the slim image has no
  `curl`. Configuration uses the same environment variables as TD-016.

**Consequences:** The image is a few hundred MB, mostly pandas and numpy. Local development
still uses the native venv. Next: images for the generator (port 8001) and the front end (nginx
serving the build and forwarding `/engine-api` and `/generator-api`), plus a `docker compose`
file to start all three.


## TD-020: Loan-officer feedback: silence at the end, steep decline, recent sales, wording

**Context:** a review of the demo found four problems.
- A warung with no sales for 82 days scored 100/100. The continuity text said "longest gap 0
  days" while the recent-activity text said 82 days. The daily series ended at the last sale, not
  at `as_of`, so the silence at the end was never counted.
- A photocopy shop losing about 56% of its sales in a year scored 70, above a merchant with flat
  but choppy sales (60). A failed trend cost 15 points, less than failed stability (20).
- The front end showed the whole-period average turnover (Rp 7.1 million a month), which hides a
  fall: the last month was about Rp 4.5 million. A loan should be sized on recent sales.
- "Persetujuan otomatis ditahan" suggested that the system approves loans. The officer decides.

**Decision:**
- **The daily series runs to `as_of`** (when it is after the last sale). Days without sales at
  the end count as a gap. The ended warung now fails continuity (82 days, 22% of days) and
  scores 70, and both texts agree.
- **A weekly closure covers at most 3 weekdays.** Counting the silence at the end exposed a flaw:
  an event-based merchant counted as "regularly closed" on every weekday, so none of its empty
  days were gaps. A shop closed 4 or more days a week has no weekly closing day.
- **A failed trend costs 30 points** (`weight_if_failed: -30`, was -15; option A). The limit
  stays at -5% a month, which is already about -46% a year, so any failure is a steep fall. The
  declining merchant scores 55: still "perlu dicek", now below volatile sales. Making it "belum
  layak" (-40 or more) is a credit-policy choice left to a BPR officer.
- **The trend text gives the change per year first** (compounded from the monthly rate), e.g.
  "setara sekitar -59% per tahun (-7.2% per bulan)".
- **`revenue_facts` in the response:** sales in rupiah counted back from `as_of`, 30 days as a
  month: `avg_month`, `last_30_days`, `avg_month_last_90_days`, `avg_month_first_90_days` and
  `change_first_to_last_90_days`. They come from the uploaded CSV, so a client does not need the
  generator.
- **Wording:** the summary names a category ("kategori layak dipertimbangkan / perlu dicek lebih
  lanjut / belum layak", the front end's words), and a blocker reads "belum bisa masuk kategori
  layak karena syarat wajib belum terpenuhi". No text says the system approves.

**Consequences:**
- Scores change: declining 70 -> 55; the ended seasonal merchant 100 -> 70; the others are
  unchanged. A score of 100 held back only by `recent_activity` no longer happens, because 15
  silent days also exceed the 7-day gap limit.
- An `as_of` far after the data (the HTTP default is today) now also fails continuity, not only
  `recent_activity`. That is intended: old data says nothing about the business today.
- The weights are still hand-set (TD-005); a BPR officer should review -30 and the 3-day cap.


## TD-021: No score for a business that has stopped selling

**Context:** after TD-020 the closed warung (last sale 10 October, assessed 31 December) still
scored 70, above the open but declining photocopy shop (55). Its page contradicted itself: the
trend was "within normal limits" (+15) beside a 92% fall, because the slope only sees days with
sales, and "no temporary closure detected" stood beside an 82-day gap, because a closure is only
recognised once the business reopens.

**Decision:**
- **Stopped** means silent for more than `recent_activity.max_days_without_sales` (14) **and**
  for longer than any earlier gap of the same business. The second condition protects merchants
  that only sell at events: the bazaar vendor is silent for 38 days but once went 139 days
  between sales, so it keeps its score (70) and its warning.
- **The score is held:** `score` is null, `decision` is `manual_review`, and the new `score_hold`
  gives `days_without_sales` and `since` (the first day without sales). It is not `not_assessed`
  (TD-004): the data is sufficient, and the officer still gets the rules and `revenue_facts`.
- **`trend_direction` and `shock_recovery` do not apply** to a stopped business and say why, even
  if an earlier closure did recover. The continuity rule counts the whole silence as one gap, so
  weekly closing days cannot hide it.
- The reasoning engine decides this (`RuleResult.withholds_score`); `assess.py` only obeys it.

**Consequences:**
- Amends TD-010 and TD-020: a silence can now remove the score, not only cap the category. Between
  the 14-day limit and the longest earlier gap, the TD-010 behaviour is unchanged.
- Clients must accept a null `score` with a decision other than `not_assessed`.
- Demo data: only the closed merchant changes (70 -> held).
- A business that closed for a long time once must be silent for longer than that before it counts
  as stopped. Until then only the required check warns the officer.

## TD-022: Explanations in English as well

**Context:** the front end has an English mode, but the engine's own texts stayed in Bahasa
Indonesia, so an English reader could not read the explanations.

**Decision:**
- **The HTTP response adds `explanation_en` per rule, `summary_en` and `reason_en`**, with the same
  shape as the Indonesian fields. Both languages are always sent, so switching language needs no
  second request and the engine stays stateless.
- `messages_en.py` and `summary_en.py` have the same functions as `messages.py` and `summary.py`;
  `texts.py` fills all four versions of a finding. Tests check that the functions match, that both
  languages give the same percentages and tips, and that no Indonesian is left in the English.
- CSV and validation errors carry an English reason too.

**Consequences:** the change only adds fields, so existing clients keep working. The CLI output stays
in Bahasa Indonesia (TD-009). A new or changed text must be written in both files.

## TD-023: Sales per calendar month in the response

**Context:** the officer should see a fall in sales at a glance. `revenue_facts` had only averages.

**Decision:** `revenue_facts.monthly` lists every calendar month from the first transaction to
`as_of`: total sales, `days_covered` and `days_in_month`. Months without sales are included as 0.
A month that is only partly covered can look like a fall, so a client can mark it.

**Consequences:** the months are for display only. No rule reads them, so no score changes. Calendar
months differ from the 30-day "months" of the other figures (TD-020), so they do not match exactly.

## TD-024: One merchant, several payment apps

**Context:** a merchant often takes QRIS through more than one app. Each app sees only its own part:
when customers move from app A to app B, app A shows a failing shop although total sales are steady.

**Decision:**
- **`POST /assessments` accepts the `file` field more than once.** `MultiFileInput` parses each file
  and puts the transactions together before validation. Rules, weights and features are unchanged,
  so two files give exactly the result of one merged file.
- **No payment counts twice:** the existing RRN check runs on the combined transactions.
- Files with different `merchant_id`s are `not_assessed` with a reason. An unreadable file is named.
- **`sources`** in the response lists each file with its number of transactions and first and last
  date. An export that ends early would look like falling sales; the engine does not judge that, the
  client shows the dates.

**Consequences:** a request with one file works as before. Real apps give a merchant different IDs;
matching those needs an agreed key (e.g. the national merchant ID) and is not solved here. The CLI
still takes one file.
