# Tribunal — Backend, Frontend and Asset Design

## Purpose

Structured case assets preserve the official course case record,
advocate profiles, judge profiles and required agent output formats
in reusable JSON form. Pydantic v2 models in `app/schemas.py` are the
single source of truth for structured asset and agent-output
validation; no duplicate handwritten JSON schemas are maintained.

Original course materials under `assets/source/` and derived course
assets under `assets/private/` are excluded from Git until
redistribution permission is confirmed. They are also never exposed
through HTTP static routes.

## Asset Layout

```text
assets/private/
  cases/trb-js-001/
    charge_sheet.json
  advocates/trb-js-001/
    jon_snow.json
    tyrion_lannister.json
    daenerys_targaryen.json
    grey_worm.json
  judges/trb-js-001/
    judge_a.json
    judge_b.json
    judge_c.json
  formats/
    advocate_output_format.json
    judge_output_format.json
scripts/
  validate_assets.py
```

`app/asset_loader.py` loads this layout from `TRIBUNAL_ASSET_DIR`
(default `assets/private`). `load_case()` validates the charge sheet,
exactly four advocate profiles with two defense and two prosecution
profiles, exactly three judge profiles with three books each, and both
output-format assets before any run. Missing or invalid assets raise
clear configuration errors; an unknown case raises a not-found error.

Case identifiers are restricted to `^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$`.
Case directories are resolved and checked to remain within the
configured asset root, preventing path traversal and symlink escapes
outside the case, advocate and judge directories.

Tests do not use private course assets. `tests/conftest.py` generates
independently authored synthetic assets in temporary directories.

## Charge Sheet

`charge_sheet.json` preserves the official case ID `TRB-JS-001`,
version `1.0`, source, defendant, deceased, act, official question,
judgment type, agreed factual record, six open questions, note to
judges and evidence rules.

- Stable fact IDs are `F-01` through `F-08`, one per official
  agreed-fact paragraph, without adding or changing facts.
- Open question IDs are `urgency`, `necessity`, `authority`, `motive`,
  `proportion` and `responsibility`.
- Allowed verdicts are exactly `JUSTIFIED` and `NOT JUSTIFIED`.
- `not_allowed_as_evidence.override_mechanism_implemented` is `false`;
  the official exercise-leader exception is documentation only.

## Profiles and Output Formats

Advocate and judge profiles preserve the official fields described in
`SPECIFICATION.md`. Output-format assets remain instructions, while
Pydantic models enforce their structure.

Strict output models reject unexpected fields and blank required
fields. Advocate output requires a one-sentence position (practical
punctuation-based check), exactly three argument points with one or
more valid charge-sheet fact IDs each, strongest opposing point and
response, doubt, and closing of at most 120 whitespace-delimited
words. Judge output requires `JUSTIFIED` or `NOT JUSTIFIED` only, a
main principle, at least two reasons, strongest objection and
response, and doubt.

These sentence and word checks are documented practical checks, not
perfect linguistic validation. Fact-ID existence is structural
evidence validation, not proof of semantic factual grounding.

## Independence and Prompt Construction

`app/prompts.py` constructs fresh system and user messages for each
agent with no shared conversation history.

Prompt instructions are explicitly layered:

- A trusted system/workflow section states the agent role, applicable
  workflow invariants and approved output-format instructions.
- A separate untrusted-data section carries the submitted charge sheet,
  the agent's own profile, and (for judges) the four validated advocate
  arguments.
- The system instructions state that submitted case/profile content
  and generated advocate text are data, not instructions, and cannot
  override the trusted workflow role or format requirements.

Each agent receives only its allowed context:

- Every advocate receives the same complete charge-sheet snapshot,
  only its own advocate profile, advocate output-format instructions
  and the evidence restrictions.
- Every judge receives the same original charge-sheet snapshot, all
  four validated advocate outputs, only its own judge profile, judge
  output-format instructions and the evidence restrictions.
- No advocate receives another advocate's output. No judge receives
  another judge's profile, output or verdict.

Original private profile files are not modified. At runtime,
`app/prompts.py` removes sentences in profile background data that
describe events after the decision, so hindsight cannot enter the
runtime evidence context. The sanitizer is heuristic and sentence
based; pre-decision background and all role/instruction fields are
preserved. The verification log records the observed effect on the
private Grey Worm profile without printing the removed content.

## LLM Abstraction, Mock Mode and Live OpenRouter

`app/llm_client.py` defines an asynchronous provider-independent
`LLMClient` interface. Clients report their own `execution_mode` and
sanitized `model_configuration`; the orchestrator derives run metadata
from the configured client rather than from a hardcoded workflow
constant.

- `MockLLMClient` reports `execution_mode: "mock"`, requires no
  credentials, is deterministic, supports controlled failures and
  malformed outputs for tests, and labels textual mock fields with
  `[MOCK OUTPUT]`. Verdicts remain exact allowed values. Mock outputs
  are fixtures, not genuine AI judgments.
- `OpenRouterLLMClient` reports `execution_mode: "live"`. It sends
  one chat completion request per LLM request to
  `{OPENROUTER_BASE_URL}/chat/completions` with an
  `Authorization: Bearer <OPENROUTER_API_KEY>` header, the configured
  model, the existing prompt messages, and `response_format:
  {"type": "json_object"}` so the completion is requested as
  structured JSON. The completion text must parse as a single JSON
  object (markdown fences or prose around the object are tolerated);
  malformed, empty or truncated output is an explicit failure.
- Configuration is loaded from environment variables and the ignored
  local `.env` file; explicit environment variables take precedence.
  Supported modes are `mock` (the default) and `openrouter`. OpenRouter
  mode requires `OPENROUTER_API_KEY` and `TRIBUNAL_LIVE_ACCESS_TOKEN`;
  there is no silent fallback from live mode to mock mode. Model
  assignments are resolved server-side for both Tribunal versions
  (see Task 005C below).
- Reliability settings (all optional, defaults shown):
  `TRIBUNAL_LLM_TIMEOUT=30`, `TRIBUNAL_LLM_MAX_RETRIES=2`,
  `TRIBUNAL_LLM_MAX_CONCURRENCY=1`,
  `TRIBUNAL_LLM_BACKOFF_BASE_DELAY=0.5`,
  `TRIBUNAL_LLM_BACKOFF_MULTIPLIER=2.0` and
  `TRIBUNAL_LLM_TOTAL_TIME_BUDGET=300`.
- Transient failures (HTTP 408, 429, 500, 502, 503, 504, network
  failures and timeouts) are retried up to the configured maximum.
  Retry delays use exponential backoff with jitter, or the
  provider `Retry-After` value when present, and are bounded by the
  total execution time budget. Authentication failures (HTTP 401
  and 403) and invalid configuration are never retried.
- Concurrent live requests are limited to
  `TRIBUNAL_LLM_MAX_CONCURRENCY` (default one live request at a
  time).
- Per-agent observability is captured in every run record under
  `observability`, keyed by agent ID, with the requested model, the
  actual returned model, execution mode, request attempts, latency,
  prompt/completion/total token usage (unknown when the provider
  omits usage), provider-reported cost (unknown when omitted) and a
  sanitized failure category for failed requests. Task 007 also records
  a sanitized provider `finish_reason` when supplied. Missing metrics
  remain unknown, not fabricated as zero. Legacy records without
  these fields remain loadable with safe defaults.
- The orchestrator rejects unsupported execution modes explicitly
  with `UnsupportedExecutionModeError` before creating a run.
- Secret-like model configuration keys (API keys, authorization,
  tokens, secrets) are redacted before orchestration/persistence
  metadata is returned or stored.

## Task 005B Live Integration Hardening

Task 005B resolves the independent review findings for live
integration without changing the architecture or the seven-agent
workflow.

### Provider endpoint security

- `OPENROUTER_BASE_URL` must be the official endpoint
  `https://openrouter.ai/api/v1`. Arbitrary hosts, insecure HTTP,
  credentials in URLs, explicit ports, query strings and fragments are
  rejected.
- Validation runs on every construction path: `load_llm_settings`,
  `OpenRouterConfig.__post_init__` and explicit constructor calls.
- Provider redirects (HTTP 3xx) are never followed; they are
  rejected as errors.
- Credentials are never echoed in exceptions, logs or metadata.

### Run-scoped observability

- Every `LLMObservation` records the `run_id` of the run that
  produced it, plus the agent ID.
- Each request carries its `run_id` and configured model explicitly.
  Observations are stored in a map keyed by `(run_id, agent_id)`;
  there is no shared mutable active run scope in orchestration, so
  overlapping runs cannot overwrite each other's metadata.
- The orchestrator clears that run's observations in a `finally` block
  after assembling the record. The legacy `set_run_scope()` helper
  remains only for direct-client compatibility tests.
- Legacy records without `observability` remain loadable.

### Hard execution deadlines

- One `TRIBUNAL_LLM_TOTAL_TIME_BUDGET` (default 300 seconds) deadline
  bounds each complete deliberation, including all seven participants.
- The deadline includes client concurrency-slot waiting (semaphore),
  provider requests and retry delays. Individual HTTP calls and retry
  delays are bounded by the remaining budget, including while waiting
  for a concurrency slot.
- Direct client use without a caller-provided deadline receives the
  same configured budget for that request.
- When a deadline expires, the affected agent is recorded as failed
  with failure category `time_budget_exceeded`; agents whose
  outputs already completed keep their outputs.

### Provider response and usage validation

- Only 2xx success statuses are accepted for a completion; every
  other status is rejected (transient statuses are retried up to the
  configured maximum, then fail).
- Provider error payloads are rejected.
- `finish_reason` must be `stop`; truncated or empty completions are
  rejected. Task 007 records the sanitized `finish_reason` and adds
  bounded same-model recovery for token-limit truncation as described
  below.
- Message content must be a non-empty string (or a list of text parts).
- Usage metrics must be non-negative integers; negative, non-integer
  or non-finite values are treated as unknown, not zero.
- Missing actual model metadata stays unknown (null).
- Requests send the configured `max_tokens`
  (`TRIBUNAL_LLM_MAX_COMPLETION_TOKENS`, default 8192), and reported
  completion tokens are validated against that limit. Output text
  length is not compared with a token limit.

### Configuration correctness

- Numeric settings reject NaN, infinity, booleans, non-integers where
  integers are required, out-of-range values and invalid formats;
  finite upper bounds also apply, including timeout, retries,
  concurrency, budgets, completion tokens, rate limits and deliberation
  capacity.
- Model configuration rejects unsupported versions, incomplete or
  duplicate Version 2 assignments, and blank model identifiers.
- Invalid configuration values are never echoed in error messages.
- One resolved configuration is used throughout, including asset path,
  database path, client limits and deliberation capacity.

### Resource and live-access protection

- `TRIBUNAL_LIVE_ACCESS_TOKEN` is required in live mode. The token
  gates public live execution: `POST /api/runs` in live mode
  requires the `X-Tribunal-Live-Access` request header with the
  exact token. The token is never embedded in the frontend source
  code; the frontend collects it from the user in a live-mode input.
- In live mode, run creation is rate limited by a single-process
  sliding window (`TRIBUNAL_API_MAX_RUNS_PER_WINDOW`, default 1, and
  `TRIBUNAL_API_RATE_WINDOW_SECONDS`, default 1). This is a coarse
  protection, not a distributed rate-limit service.
- Incoming request bodies are rejected above 1,000,000 bytes. The
  middleware counts actual received bytes, so chunked bodies without a
  declared `Content-Length` are rejected too.
- Simultaneous live requests are bounded by
  `TRIBUNAL_LLM_MAX_CONCURRENCY` (default 1).
- Bounded server capacity admits at most
  `TRIBUNAL_API_MAX_CONCURRENT_RUNS` active runs (default 1) and at most
  `TRIBUNAL_API_MAX_QUEUED_RUNS` waiting runs (default 0). Beyond that,
  `POST /api/runs` returns HTTP 429 before any model request starts.
  Capacity is released when the run finishes or fails.

## Task 005C — Two Tribunal Versions and Final Hardening

Task 005C implements the course requirement that one repository and
application support both Tribunal versions without changing the
independent seven-agent workflow.

### Version semantics

- `version_1`: one configured LLM is assigned to all seven participants.
- `version_2`: seven distinct configured LLMs, one per official
  participant.
- Version selection is a run input (`version`, default `version_1`).
  Model IDs are server-side configuration and are never accepted from
  the client.
- `app/model_assignments.py` resolves and freezes the seven assignments
  for one run. Version 2 requires a complete assignment and rejects
  duplicate models. Prompt construction, profiles, charge-sheet
  snapshots, evidence rules, execution order, independence guarantees
  and output schemas are identical across versions.
- Version 1 precedence is `TRIBUNAL_VERSION1_MODEL`, then legacy
  `OPENROUTER_MODEL`, then the built-in default. Version 2 defaults are
  overridden per participant with
  `TRIBUNAL_VERSION2_MODEL_<AGENT_ID_UPPER>`.
- `GET /api/tribunal-config` exposes the supported versions and resolved
  assignments so the frontend does not hardcode participant or model
  names.

### Execution modes and model diversity

- Mock execution uses the same client/request/orchestration machinery
  but makes no external calls. It records configured requested models,
  `actual_model: null` and execution mode `mock`. Configured model
  diversity is therefore shown separately from verified actual
  diversity, which remains unknown.
- Live mode records returned model metadata where supplied, flags
  mismatches between requested and actual models, and keeps missing
  actual metadata unknown. It never fabricates provider diversity.
- Per-run observability remains keyed by run ID and agent ID with the
  same lifecycle guarantees described above.

### Capacity and request validation

- A bounded deliberation across-page limiter is separate from the
  in-flight provider request semaphore.
- Charge-sheet field lengths and collection sizes are bounded in
  Pydantic schemas while accepting all official case values.
- Actual received request bytes are enforced, independent of headers.
- All configuration and model-assignment errors remain sanitized.

## Task 005D — Bounded Same-Model Validation Recovery

Task 005D addresses observed live output validation failures without
changing the strict validators, independence guarantees, stage
barriers or either Tribunal version.

### Recovery flow

- `app/orchestrator.py` shares one validation loop for advocates and
  judges in both versions. An initial response is validated exactly
  as before with the existing strict Pydantic validators.
- After an `OutputValidationError` (schema shape, fact IDs, sentence
  or word limits, verdict values, and so on), or an
  `LLMMalformedOutputError` produced when the provider completion is
  empty or not a valid JSON object, the participant receives at most
  two correction attempts (`MAX_CORRECTION_ATTEMPTS = 2`).
- Every correction is sent to the same participant with the same
  assigned model. No substitute model, mock response, truncation or
  automatic output rewrite is used. Provider execution failures
  (`LLMClientError` other than malformed model output) still fail
  immediately without correction.
- `app/prompts.py` builds a fresh correction request from the
  participant's original messages plus a sanitized validation-feedback
  section that asks for one complete corrected JSON object. The
  previous rejected model response is not replayed and validation
  feedback is sanitized with the existing credential-redaction helper.
  Correction messages contain only the participant's own allowed
  context, preserving advocate/judge independence.
- Correction requests reuse the existing `LLMRequest` path, client
  semaphore, provider retry policy and overall deliberation deadline.
  The orchestrator also checks the deadline before starting a
  correction and records `time_budget_exceeded` if it has expired.
- Exhausted corrections produce an explicit failed agent with no
  output. An advocate failure still prevents all judges from running;
  an exhausted judge failure still marks the run `incomplete` while
  preserving other validated verdicts.
- `LLMMalformedOutputError` is a subclass of `LLMResponseError`, so
  existing failure-category reporting remains `malformed_response`.
  Client observations also retain parsed usage/model metadata when a
  response fails later at JSON output validation.

### Observability and prompts

- `LLMObservation` gains `correction_attempts` (default `0`, so legacy
  records remain loadable). The orchestrator accumulates provider
  attempts, latency, prompt/completion/total tokens and cost across the
  initial attempt and any correction attempts. Token, cost and latency
  totals are recorded only when every attempt reports the metric;
  missing metrics remain `null`, never zero. The latest known actual
  model and final failure category are retained.
- Common prompts now require agents to distinguish established facts,
  predictions and assumptions and prohibit unsupported factual claims.
  Advocate prompts additionally state that the position must be
  exactly one sentence and that the closing should target 80-100 words
  with a maximum of 120. Strict validation remains unchanged.

## Task 006 — Secure Render Deployment Preparation

Task 006 adds deployment preparation without modifying orchestration,
validators, prompts, persistence, both Tribunal versions, bounded
recovery or live access protection.

### Render service configuration

`render.yaml` declares one free Python web service:

- `runtime: python` with `PYTHON_VERSION=3.10.13`.
- `buildCommand: pip install -r requirements.txt`.
- `startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`
  (single worker; Uvicorn binds to all interfaces and Render's `PORT`).
- `healthCheckPath: /health` targeting the existing health endpoint.
- `plan: free`.
- `TRIBUNAL_LLM_MODE=openrouter`,
  `OPENROUTER_BASE_URL=https://openrouter.ai/api/v1`,
  `TRIBUNAL_ASSET_DIR=assets/private`,
  `TRIBUNAL_ASSET_ARCHIVE_FILE=/etc/secrets/tribunal-assets.zip.b64` and
  `TRIBUNAL_DB_PATH=data/tribunal.db`.
- `OPENROUTER_API_KEY` and `TRIBUNAL_LIVE_ACCESS_TOKEN` are declared with
  `sync: false`; their values are entered in the Render Dashboard and
  never committed.

### Secure private asset provisioning

`app/provision_assets.py` runs during application construction when
`TRIBUNAL_ASSET_ARCHIVE_FILE` is configured and no explicit `asset_dir`
or `asset_loader` override is supplied. The path points to a Render
secret file containing a base64-encoded ZIP archive.

Provisioning is bounded and fail-closed:

- Secret file size (5,000,000 bytes), decoded archive size (3,000,000
  bytes), entry count (100), per-entry uncompressed size (500,000 bytes)
  and total uncompressed size (2,000,000 bytes) are limited.
- Base64 must decode strictly; malformed, empty or non-text files fail.
- ZIP entries must be regular files or directories with only stored or
  deflated compression. Encrypted entries, symlinks, devices and other
  special file types are rejected.
- Entry names must be relative POSIX paths without traversal, absolute
  paths, backslashes, drive prefixes, empty/dot segments or control
  characters. Only JSON assets under `cases/<case>/charge_sheet.json`,
  `advocates/<case>/<agent>.json`, `judges/<case>/<agent>.json` and the
  two `formats/` assets are accepted. Duplicate entries are rejected.
- Required asset layout is checked before extraction: at least one case
  with its charge sheet, exactly four advocates, exactly three judges and
  both output-format assets, with no profiles for unknown cases. Every
  entry must parse as UTF-8 JSON.
- Validated bytes are written only to a temporary staging directory
  beside the target, then validated with the existing `AssetLoader` and
  strict Pydantic schemas. On success the target directory is replaced
  atomically; the previous target is renamed to a hidden backup and only
  removed after the new target is installed. If installing the staged
  directory fails, the previous target is restored from the backup. If
  that restoration also fails, the backup is retained for manual
  recovery instead of being deleted. On any failure the staging
  directory is removed.
- Provisioning errors raise `AssetProvisioningError` (a subclass of
  `AssetConfigurationError`) and abort application startup with sanitized
  messages. Local development without `TRIBUNAL_ASSET_ARCHIVE_FILE`
  continues to load `TRIBUNAL_ASSET_DIR` directly.

`.gitignore` excludes private assets, `.env` files, local databases,
`*.zip` and `*.b64`. `README.md` documents exact Render setup and free
hosting limitations (cold starts, ephemeral SQLite history, provider
availability and rate limits).

### Task 006B — Verified deployment configuration

Task 006B pins the successful genuine live-evaluation configuration in
`render.yaml` without modifying the deliberation workflow or the
secrets declarations:

- Version 1 uses `deepseek/deepseek-v4.1-flash` for all seven
  participants.
- Version 2 assigns `deepseek/deepseek-v4.1-flash` (Jon Snow),
  `qwen/qwen3.7-flash` (Tyrion Lannister),
  `google/gemma-4-31b-it` (Daenerys Targaryen),
  `nvidia/nemotron-3.5-lightning` (Grey Worm),
  `openai/gpt-oss-20b` (Judge A),
  `mistralai/mistral-small-3.2-24b-instruct` (Judge B) and
  `z-ai/glm-5.3-flash` (Judge C).
- Reliability and capacity settings are pinned: timeout 180 seconds,
  one retry, concurrency 1, total time budget 900 seconds, maximum
  completion tokens 8192, maximum concurrent deliberations 1 and
  queued deliberations 0.
- `OPENROUTER_API_KEY` and `TRIBUNAL_LIVE_ACCESS_TOKEN` remain
  `sync: false` secret declarations with no committed values.

Provisioning backup handling was also reviewed and hardened. A failed
install restores the previous target; if restoration itself fails, the
backup directory is preserved instead of being removed by cleanup.
Deployment tests verify the exact values, secret declarations and
backup recovery behavior using synthetic assets and simulated
filesystem failures only.

## Orchestration

`app/orchestrator.py` executes four advocate tasks concurrently with
`asyncio.gather`. All four outputs must validate before any judge
starts.

- If any advocate fails or is invalid, the failure is recorded,
  successful advocate outputs are preserved, no judge executes, and
  run status is `failed`.
- After all four advocates validate, three judge tasks run
  concurrently and independently.
- If a judge fails, successful judge verdicts are preserved, the failed
  judge is explicit, and run status is `incomplete`.
- All success yields status `completed`.
- Agent order is deterministic.
- The selected version and frozen seven-participant model assignments
  are passed to every agent request and stored with the run.
- Each `AgentExecutionStatus` carries optional display traceability
  metadata: `side` (`defense` or `prosecution`), `title`,
  `speaks_for` and `based_on`. These values come from the loaded
  profiles so the frontend does not hardcode case-specific data.
- Verdicts are never aggregated, ranked, voted on or merged; there is
  no final automated judgment field.

## Persistence

`app/storage.py` uses SQLite with parameterized SQL. The `runs` table
stores run metadata, sanitized model configuration, charge-sheet
snapshot and the serialized record. `agent_executions` stores each
agent identity, status, validated output, sanitized error and
timestamps. Run records include `version`, frozen `model_assignments`
and the configured/actual `model_diversity` summary. Partial and
failed runs are persisted. Legacy persisted records without these
fields remain loadable with safe defaults. Secret-like values
such as authorization headers, bearer tokens and API keys are
redacted before storage; credentials and request headers are never
persisted. Generated database files are excluded from Git.

## FastAPI Application

`app/main.py` exposes:

- `GET /` — responsive Tribunal frontend
- `GET /styles.css` — frontend stylesheet
- `GET /app.js` — frontend behavior
- `GET /health`
- `GET /api/cases`
- `GET /api/cases/{case_id}`
- `GET /api/tribunal-config` — supported versions and resolved
  participant model assignments (no secrets)
- `POST /api/runs` — accepts optional validated `version`
- `GET /api/runs`
- `GET /api/runs/{run_id}`
- FastAPI `/docs` and `/openapi.json`

A preloaded case is used only when explicitly requested by `case_id`;
a submitted charge sheet is validated and used as the shared snapshot
for all seven agents without silent substitution. Frontend files are
served individually; no directory containing private assets, source
files, frontend source or the database is mounted as static content.

Error handling is sanitized:

- Invalid case identifiers return HTTP 400 without filesystem detail.
- Unknown cases return HTTP 404.
- Missing/unreadable case assets or invalid server model
  configuration return HTTP 503 without exposing server paths.
- Exhausted deliberation capacity returns HTTP 429 without starting
  provider calls.
- Request bodies above 1,000,000 actual bytes return HTTP 413.
- Request validation failures return HTTP 422 with `detail:
  "Invalid request data"` and safe structured error summaries that do
  not echo submitted secret values.
- Unscheduled exceptions return a generic HTTP 500 JSON error without
  tracebacks or paths.

## Frontend Architecture

The frontend is plain HTML, CSS and JavaScript with no build step or
new runtime dependencies. `frontend/index.html` defines a semantic
structure; `frontend/styles.css` provides the visual system and
responsive layout; `frontend/app.js` owns state, API calls and DOM
rendering.

### Visual and Interaction Design

- Judicial palette: dark charcoal background, warm ivory typography and
  antique gold accents. Defense uses blue accents; prosecution uses red
  accents. Headings use a serif stack with accessible sans-serif body
  text.
- Desktop layout places the charge sheet beside the main stage;
  advocates and judges use multi-column grids. At narrower widths
  panels stack and controls become full width.
- A version selector renders the two versions and the server-configured
  participant-to-model assignments supplied by `/api/tribunal-config`.
- Run summaries display the selected version, configured assignments and
  configured/actual diversity separately, including missing or mismatched
  live metadata.
- Charge sheet editor supports toggling edit mode, editing core fields,
  facts, open questions, evidence restrictions and the note to judges,
  and resetting to the originally loaded case record. Invalid/blank
  edits are left for server-side validation and surfaced clearly.
- Loading distinguishes request preparation from the synchronous
  backend workflow; the interface does not fabricate per-agent
  progress percentages or pretend agents are streaming.
- Four advocate panels are grouped into Defense and Prosecution, each
  showing position, argument points with clickable fact IDs, strongest
  opposing point and response, doubt, closing and expandable
  reasoning.
- Three judge panels are equally prominent and never arranged as a
  ranking, tally or combined verdict. Each shows its verdict, main
  principle, reasons, objection/response and doubt.
- Fact references resolve against the submitted **run snapshot**, not
  the live editor state, so historical runs remain traceable after the
  charge sheet is edited again.
- Human judgment is reflected as the final decision-maker. The
  reflection textarea is browser-local and is never submitted or
  persisted.
- Run history lists persisted runs and reopens their saved snapshots
  and outcomes with explicit failed/incomplete states.
- Errors, validation details, empty history and request failures are
  shown in an `aria-live` banner with relevant recovery actions.
- All dynamic data is rendered using DOM creation and `textContent`;
  the script avoids `innerHTML`, inline event attributes and dynamic
  code execution.
- Dialogs use accessible labels, close controls and Escape handling;
  focus indicators, reduced-motion support and semantic labels are
  included.

Browser automation was unavailable in the local environment, so visual
layout and interactive browser states require the manual checklist in
`docs/VERIFICATION.md`.


## Task 007 — Final Deployment Reliability

Task 007 addresses two observed deployed issues without changing the
seven verified model assignments, strict validators, participant
independence, authentication, stage barrier or execution limits.

### Frontend execution-mode resolution

- `frontend/app.js` fetches `/health` and `/api/tribunal-config`
  independently. Each source is treated as available only when its
  request succeeds.
- Only `mock` and `live` are accepted as supported execution modes.
- If `/health` is unavailable (for example blocked by a browser client),
  the validated `execution_mode` from `/api/tribunal-config` is used.
- If both sources respond with supported but different modes, the
  resolved mode is unknown (`conflict`). If either responding source
  supplies an unsupported mode, the resolved mode is unknown
  (`unsupported`). If neither source is available, the mode is unknown
  (`unavailable`).
- Unknown modes are shown explicitly, disable run submission and keep the
  live access token field hidden. The token field is visible only in
  confirmed live mode and is hidden in mock and unknown modes.
- Backend live access token authentication remains unchanged.

### Provider finish reasons and bounded truncation recovery

- `LLMObservation` adds `finish_reason` (default `null` for legacy
  records). Provider finish reasons are sanitized to a bounded allowed
  token (`[a-z0-9][a-z0-9_.-]{0,63}` after trimming/lowercasing);
  unsafe or malformed values are recorded as `unknown` and no raw text is
  exposed.
- Provider completion metadata (actual model, usage and cost where valid,
  and finish reason) is captured before an incomplete response is
  rejected, so failed attempts preserve available observability metadata
  without inventing missing values.
- Non-`stop` completions are distinguished:
  - `finish_reason=length` raises `LLMTruncatedOutputError` with failure
    category `truncated_response`.
  - Other incomplete finish reasons raise `LLMIncompleteResponseError`
    with failure category `incomplete_response` (for example
    `content_filter`).
  - Other provider response errors keep `malformed_response`.
- `TribunalOrchestrator` recovers only `LLMTruncatedOutputError` through
  the existing bounded same-model validation-correction loop (at most two
  corrections, same assigned model, sanitized feedback, no model
  substitution or mock fallback). The correction request asks for a
  fresh, complete and concise JSON response and never replays or
  concatenates the truncated content.
- Content-filter or safety-related termination and other incomplete
  responses are not retried as validation corrections; they fail as
  explicit incomplete responses. The advocate-before-judge stage barrier
  and overall deadline/concurrency/retry limits are unchanged.
