# The Tribunal

An agentic web application developed for the Agentic Software
Engineering course at Plaksha University.

## Objective

Examine a decision through four independent advocates and
three independent judges, each applying a distinct perspective.

The system presents three reasoned verdicts separately.
The final judgment remains with the human user.

## Initial Case

TRB-JS-001: Was Jon Snow justified in killing Daenerys Targaryen?

## Development Approach

The application is developed by directing OpenCode through
specification-driven, iterative and auditable engineering.

## Current Status

Task 002 structured case assets were prepared, independently
verified and approved.

Task 003 implemented and independently verified the backend in
**mock mode**: strict Pydantic v2 validation, asset loading,
independent prompt construction, deterministic mock LLM responses,
asynchronous seven-agent orchestration, SQLite persistence, FastAPI
endpoints and automated tests.

Task 004 added targeted backend hardening and a complete responsive
frontend served by FastAPI:

- Safe case-identifier validation and asset-path confinement.
- Execution mode and model metadata derived from the configured
  client, with unsupported modes rejected explicitly.
- Explicit prompt hierarchy distinguishing trusted workflow rules,
  approved role instructions, and untrusted charge-sheet/generated
  argument data.
- Runtime removal of post-decision sentences from profile context
  without modifying original private assets.
- Sanitized API errors that do not expose internal paths, stack
  traces or credential-like values.
- Responsive judicial interface with an editable/resettable charge
  sheet, mock-mode labeling, independent advocate and judge panels,
  interactive fact traceability from the run snapshot, human
  reflection (not persisted), run history and explicit failure states.

Task 005 added live OpenRouter LLM integration using simulated HTTP
responses only (HTTPX `MockTransport`); no real API calls were made
and no API credentials were accessed.

Live OpenRouter calls, deployment and Git commit/push remain outside
the current task scope. Live outputs are genuine model outputs only
when a real OpenRouter run is performed by a human; otherwise failed
live requests are shown as failures and never replaced by mock
results.

## Live OpenRouter Mode (Simulated Only)

Mock mode is the default and requires no API credentials. To run the
workflow against OpenRouter, set `TRIBUNAL_LLM_MODE=openrouter` and
provide `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` and
`TRIBUNAL_LIVE_ACCESS_TOKEN`. Explicit environment variables take
precedence over the ignored local `.env` file. Live mode requires
all three values and never falls back to mock.

Reliability settings (all optional):

- `TRIBUNAL_LLM_TIMEOUT=30`
- `TRIBUNAL_LLM_MAX_RETRIES=2`
- `TRIBUNAL_LLM_MAX_CONCURRENCY=1`
- `TRIBUNAL_LLM_BACKOFF_BASE_DELAY=0.5`
- `TRIBUNAL_LLM_BACKOFF_MULTIPLIER=2.0`
- `TRIBUNAL_LLM_TOTAL_TIME_BUDGET=300`

Retries cover rate limits (HTTP 429), transient server errors
(HTTP 408, 500, 502, 503, 504), network failures and timeouts,
respecting `Retry-After` within the total execution time budget.
Authentication failures (HTTP 401/403) and invalid configuration are
never retried. Each run record includes per-agent observability:
requested model, actual returned model, execution mode, request
attempts, latency, token usage where reported, cost where reported,
and a sanitized failure category where a request failed.

Task 005B hardening additionally enforces:

- `OPENROUTER_BASE_URL` must be the official endpoint
  `https://openrouter.ai/api/v1`; arbitrary hosts, insecure HTTP,
  credentials in URLs, explicit ports, query strings and fragments are
  rejected on every construction path.
- Provider responses must be success responses with chat choices,
  `finish_reason: "stop"`, non-empty message content and a single
  JSON object. Provider error payloads, truncated completions,
  malformed, negative or non-finite usage metrics, missing actual
  model metadata (kept unknown) and configured maximum completion
  token limits are rejected.
- Observations are bound to their run and agent; pending agents
  never inherit another run's observations.
- Each live request is bounded by the total execution time budget,
  including semaphore waiting, provider requests and retry delays.
- Public live execution is gated by `TRIBUNAL_LIVE_ACCESS_TOKEN`:
  `POST /api/runs` in live mode requires the
  `X-Tribunal-Live-Access` request header with the exact token.
- In live mode, run creation is rate limited
  (`TRIBUNAL_API_MAX_RUNS_PER_WINDOW`, default 1, per
  `TRIBUNAL_API_RATE_WINDOW_SECONDS`, default 1).
- Incoming request bodies are rejected above 1,000,000 bytes.

No real API calls were made during Task 005; automated tests use
HTTPX `MockTransport` with synthetic credentials and simulated
responses.

## Local Application Setup

Use a local virtual environment and keep credentials out of Git:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Mock mode requires no API credentials. Private structured assets are
ignored by Git; configure their location with `TRIBUNAL_ASSET_DIR`
(see `.env.example`).

Start the application in mock mode:

```bash
TRIBUNAL_ASSET_DIR=assets/private \
TRIBUNAL_DB_PATH=data/tribunal.db \
TRIBUNAL_LLM_MODE=mock \
.venv/bin/uvicorn app.main:app --reload
```

Open the application at `http://127.0.0.1:8000/`.

- `/` serves the Tribunal frontend.
- `/styles.css` and `/app.js` serve only the frontend assets.
- `/docs` serves interactive API documentation.
- Private course assets under `assets/private/` and `assets/source/`
  are never exposed through HTTP static routes.

## User Flow

1. Review the loaded charge sheet; edit fields if needed and use
   Reset to original to restore the loaded record.
2. Choose **Convene the Tribunal**. The actual edited charge sheet is
   submitted to `POST /api/runs`; the synchronous response returns
   the completed mock run.
3. Review four independent advocate cards grouped by defense and
   prosecution. Fact-ID buttons reveal the corresponding fact from
   the submitted run snapshot.
4. Review three equally prominent, independent judge panels. Verdicts
   are never aggregated, counted, ranked or merged.
5. Read the human-judgment section; any reflection note is browser-only
   and not persisted.
6. Open **Run history** to reload earlier runs with their original
   charge-sheet snapshots, outputs and failure states.

## API Endpoints

- `GET /` — Tribunal frontend
- `GET /styles.css` — frontend stylesheet
- `GET /app.js` — frontend script
- `GET /health`
- `GET /api/cases`
- `GET /api/cases/{case_id}`
- `POST /api/runs` with `{"case_id": "TRB-JS-001"}` for the
  preloaded case, or with a validated `{"charge_sheet": {...}}`
  submission
- `GET /api/runs`
- `GET /api/runs/{run_id}`

`POST /api/runs` executes the mock workflow synchronously and returns
the persisted run record. If any advocate fails or produces invalid
output, judges do not run and the run is marked `failed`. If a judge
fails, successful judge outputs remain visible and the run is marked
`incomplete`. Verdicts are never aggregated, ranked or merged.

## Automated Tests

```bash
.venv/bin/pytest
```

Tests use independently authored synthetic assets and temporary
databases, so they run from a fresh public clone without private
course assets or API credentials. Task 004 verification passed 81
tests, including the same suite without private assets present.
Task 005 added simulated live OpenRouter tests (HTTPX
`MockTransport`) and the full suite passed with 113 tests.
Task 005B added endpoint security, run-scoped observability,
deadline enforcement, response and usage validation, configuration
validation, the live access token gate, the live run rate limit and
request-size bounds; the full suite passes with 144 tests.

## Documentation

- `SPECIFICATION.md`
- `AGENTS.md`
- `docs/DESIGN.md`
- `docs/AUDIT_TRAIL.md`
- `docs/VERIFICATION.md`

Manual browser verification steps and remaining limitations are
recorded in `docs/VERIFICATION.md`.
