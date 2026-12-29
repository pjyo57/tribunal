# The Tribunal

**Public deployed application:** https://tribunal-a6sz.onrender.com

The Tribunal is an agentic web application developed for the Agentic
Software Engineering course at Plaksha University. It helps a human
examine a controversial decision through four independent advocates and
three independent judges, each applying a distinct moral or political
perspective. It presents separate reasoned judgments and never replaces
human judgment or aggregates verdicts.

The initial case is **TRB-JS-001**: Was Jon Snow justified in killing
Daenerys Targaryen, judged using information reasonably available at the
time?

## Tribunal Versions

Both versions run in the same repository and deployed application with
the same charge sheet, profiles, prompts, strict validators, independence
rules, stage barriers and output formats. Model assignments are configured
server-side; the browser selects only the version, never arbitrary model
identifiers.

- **Version 1 (`version_1`)**: one configured LLM plays all seven
  participants.
  - Local evaluation and deployed configuration:
    `deepseek/deepseek-v4.1-flash`.
- **Version 2 (`version_2`)**: seven distinct configured LLMs, one per
  official participant.
  - Jon Snow: `deepseek/deepseek-v4.1-flash`
  - Tyrion Lannister: `qwen/qwen3.7-flash`
  - Daenerys Targaryen: `google/gemma-4-31b-it`
  - Grey Worm: `nvidia/nemotron-3.5-lightning`
  - Judge A (Duty and Right): `openai/gpt-oss-20b`
  - Judge B (Harm and Liberty): `mistralai/mistral-small-3.2-24b-instruct`
  - Judge C (Power and Responsibility): `z-ai/glm-5.3-flash`

## Architecture and Independent Workflow

- **Backend:** Python 3.10-compatible FastAPI application with Pydantic v2
  strict schemas as the single source of truth for assets and outputs.
- **Frontend:** plain HTML, CSS and JavaScript served by FastAPI.
- **Orchestration:** Python `asyncio`, with independent participant calls
  and bounded concurrency.
- **LLM provider:** OpenRouter over HTTPS; mock mode requires no
  credentials.
- **Persistence:** SQLite run records with charge-sheet snapshots,
  validated outputs, failures and per-agent observability.
- **Deployment:** Render free Python web service configured by
  `render.yaml`.

The workflow has two strict stages:

1. Four independent advocates receive the same submitted charge sheet and
   only their own profile. They execute independently under the configured
   concurrency limit and never see each other's outputs.
2. Three independent judges receive the original charge sheet, all four
   validated advocate arguments and only their own profile. Judges never
   see other judges' profiles, reasoning or verdicts.

If any advocate fails validation, judges are not convened. If a judge
fails, other validated judge outputs remain visible and the run is marked
`incomplete`. Verdicts are never aggregated, ranked, merged or replaced by
a default. Failed executions never become verdicts.

## Key Features and Reliability Safeguards

- Editable, resettable charge sheet with stable fact IDs and run-snapshot
  fact traceability.
- Side-by-side independent judicial verdicts and browser-only human
  reflection (not persisted).
- Run history and explicit `running`, `completed`, `failed` and
  `incomplete` states.
- Strict validation of agent JSON, verdict values, argument counts,
  fact-ID references, one-sentence positions and closing length limits.
- Official-endpoint-only OpenRouter base URL validation; no redirects;
  auth failures are not retried.
- Bounded retries with backoff and `Retry-After`, one hard deliberation
  deadline, bounded concurrency and bounded concurrent/queued runs.
- Live execution gated by `TRIBUNAL_LIVE_ACCESS_TOKEN` via the
  `X-Tribunal-Live-Access` header; users enter the token in the browser,
  and no secret is embedded in frontend source code.
- Incoming request bodies bounded by actual received bytes; charge-sheet
  fields and collection sizes are bounded.
- Per-agent observability records requested model, actual returned model,
  mismatches, execution mode, attempts, correction attempts, latency,
  token usage and cost where reported, sanitized failure category and
  sanitized provider `finish_reason`. Missing metrics remain unknown.
- Bounded same-model validation recovery: at most two corrections per
  participant with sanitized feedback and a fresh, complete, concise JSON
  request. Models are never substituted and there is no mock fallback.
- Token-limit truncation (`finish_reason=length`) is distinguished from
  other incomplete responses and uses the same bounded same-model recovery.
  Content-filter or safety-related termination is not retried as a
  validation correction, and truncated fragments are never accepted or
  concatenated.
- Frontend execution-mode handling: the browser uses `/health` and falls
  back to the validated `execution_mode` from `/api/tribunal-config` when
  `/health` is blocked. Only `mock` and `live` are accepted; conflicting
  or unknown modes disable run submission and hide the live token field.
- Secure startup provisioning of private JSON assets from a base64-encoded
  Render secret ZIP, with path, type, size, required-asset and schema
  validation plus atomic installation and backup recovery.

## Actual Local Live Evaluation

Genuine local live evaluations of both versions were completed on
29 December 2026 and are recorded in `docs/LIVE_EVALUATION.md`.

- Version 1 run: `7f4f5f0e-c41b-46b2-a3a5-86186d2bd0a6`
- Version 2 run: `7986a535-a6df-4df6-a7d3-f9c1a6b6ec93`

| Metric | Version 1 | Version 2 |
|---|---:|---:|
| Actual distinct models | 1 | 7 |
| Validated participants | 7/7 | 7/7 |
| API attempts | 7 | 9 |
| Validation corrections | 0 | 2 |
| First-attempt success | 100% | 71.43% |
| Final participant success | 100% | 100% |
| Input tokens | 30055 | 39876 |
| Output tokens | 34731 | 18927 |
| Total tokens | 64786 | 58803 |
| Duration (seconds) | 152.98 | 138.52 |
| Reported cost (USD) | 0.0252127662 | 0.008428506 |

| Judge | Version 1 | Version 2 |
|---|---|---|
| Duty and Right | NOT JUSTIFIED | NOT JUSTIFIED |
| Harm and Liberty | JUSTIFIED | JUSTIFIED |
| Power and Responsibility | JUSTIFIED | JUSTIFIED |

No collective verdict is generated. In these observed runs Version 2 used
seven distinct models, had 66.57% lower reported API cost, 9.45% shorter
duration and 9.23% fewer total tokens; Version 1 required no validation
corrections. One successful run per version is not enough for general
comparative conclusions.

## Deployed Live Evaluation

Both Tribunal versions completed genuine live executions on the public
deployment on 29 December 2026.

| Metric | Version 1 | Version 2 |
|---|---:|---:|
| Run ID | `25618b0e-9ee9-437c-b77c-3ba30b2fe2ea` | `7b590b41-7f48-45db-826d-a822853b6ab6` |
| Status | completed | completed |
| Actual distinct models | 1 | 7 |
| Validated participants | 7/7 | 7/7 |
| API attempts | 8 | 12 |
| Validation corrections | 1 | 5 |
| First-attempt success | 85.71% | 57.14% |
| Final participant success | 100% | 100% |
| Total tokens | 72891 | 83774 |
| Duration (seconds) | 179.47 | 162.33 |
| Reported cost (USD) | 0.02869128 | 0.00957373 |

| Judge | Version 1 | Version 2 |
|---|---|---|
| Duty and Right | NOT JUSTIFIED | NOT JUSTIFIED |
| Harm and Liberty | JUSTIFIED | JUSTIFIED |
| Power and Responsibility | NOT JUSTIFIED | NOT JUSTIFIED |

In these two successful deployed runs Version 2 had approximately 66.63%
lower reported API cost, 9.55% shorter duration and 14.93% more total
tokens; Version 1 required fewer validation corrections. Both achieved
100% final participant validation and produced the same three independent
verdicts, which does not imply identical reasoning. A separate deployed
Version 2 attempt was `incomplete` after one judge exhausted bounded
corrections; valid outputs were preserved and no verdict was fabricated.
Detailed metrics for all deployed runs, earlier local and deployed
failures, and comparative analysis are in `docs/LIVE_EVALUATION.md`.

## Live Access Token

Live access requires an evaluator token supplied privately by the project
owner. Live mode requires server-side secrets that are never committed:

- `OPENROUTER_API_KEY`: OpenRouter API key.
- `TRIBUNAL_LIVE_ACCESS_TOKEN`: high-entropy shared access token required
  by the `X-Tribunal-Live-Access` header for live run creation.

Users enter the live access token in the browser's live-mode token field.
It is never embedded in frontend source code or returned by the API. Do
not put either secret in `render.yaml`, `.env.example` or Git.

## Local Setup and Testing

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Mock mode needs no credentials. Private structured assets under
`assets/private/` are ignored by Git; configure their location with
`TRIBUNAL_ASSET_DIR` (see `.env.example`).

```bash
TRIBUNAL_ASSET_DIR=assets/private \
TRIBUNAL_DB_PATH=data/tribunal.db \
TRIBUNAL_LLM_MODE=mock \
.venv/bin/uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/`. Interactive API docs are at `/docs`.

For local live mode, set `TRIBUNAL_LLM_MODE=openrouter`,
`OPENROUTER_API_KEY`, `TRIBUNAL_LIVE_ACCESS_TOKEN`, and the model
assignments from the environment or the ignored local `.env` file.
Explicit environment variables take precedence over `.env`. Live mode
never falls back to mock mode.

Run the automated tests with synthetic assets and simulated provider
responses:

```bash
.venv/bin/pytest
```

Task 007 verification on 29 December 2026: **230 passed** (two pre-existing
dependency deprecation warnings). Python compilation, JavaScript syntax and
`git diff --check` passed. No real credentials, private asset transmission,
real provider calls, commits, pushes or deployments occurred during
verification.

## Render Deployment

`render.yaml` defines one free Python web service:

- Build: `pip install -r requirements.txt`
- Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`
- Health check: `/health`
- Pinned assignments and reliability settings matching the verified local
  and deployed live evaluations.
- Secret variables `OPENROUTER_API_KEY` and `TRIBUNAL_LIVE_ACCESS_TOKEN`
  declared with `sync: false`.

Private JSON assets are supplied as a Render secret file containing a
base64-encoded ZIP archive at `/etc/secrets/tribunal-assets.zip.b64`
(configured by `TRIBUNAL_ASSET_ARCHIVE_FILE`). Startup validates the
archive and assets before atomically installing them into
`TRIBUNAL_ASSET_DIR`; invalid archives fail startup without damaging
existing assets. See `docs/VERIFICATION.md` and `docs/AUDIT_TRAIL.md` for
the exact setup steps and provisioning limits.

## Limitations

- **Free hosting:** Render free services can cold-start after inactivity;
  SQLite run history is ephemeral; the single worker has limited CPU and
  memory and supports one active deliberation at a time by default.
- **Provider limits:** Live execution depends on OpenRouter and configured
  model availability, rate limits and timeouts. Failed provider responses
  remain explicit failures, never verdicts.
- **Coarse access protection:** The shared live access token and
  single-process rate/capacity limits are not multi-user authentication or
  distributed rate limiting.
- **Semantic validation:** Validators check structure, allowed values,
  fact-ID existence, sentence/word heuristics and independence. They do not
  prove factual grounding, evidence quality or sound philosophical
  reasoning. Fact-ID existence is structural traceability only. Observed
  successful runs still contained unsupported claims (for example that
  Daenerys was unarmed, which F-06 alone does not establish), overconfident
  predictions, insufficiently supported feasibility judgments and an
  ambiguously phrased judge doubt.
- **Correction recovery:** Same-model correction recovery was observed in
  deployed runs. Final `finish_reason=stop` does not establish the original
  reason for each correction, so live token-limit truncation recovery has
  not been specifically demonstrated without per-attempt evidence.
- **Sample size:** The documented evaluations are a small number of runs.
  Comparative cost, token and duration observations are not statistically
  established general conclusions, and future runs are not guaranteed to
  succeed.
- **Human judgment:** The Tribunal is a moral and political deliberation
  aid, not a criminal-law judgment and not a replacement for human
  decision-making. Matching verdicts across judges or versions do not imply
  equivalent reasoning.

## Documentation

- [SPECIFICATION.md](SPECIFICATION.md) — project specification and
  requirements.
- [AGENTS.md](AGENTS.md) — agent context, invariants and current state.
- [docs/DESIGN.md](docs/DESIGN.md) — architecture and implementation
  design.
- [docs/AUDIT_TRAIL.md](docs/AUDIT_TRAIL.md) — full development and
  verification history.
- [docs/VERIFICATION.md](docs/VERIFICATION.md) — commands, actual results
  and verification coverage.
- [docs/LIVE_EVALUATION.md](docs/LIVE_EVALUATION.md) — genuine local and
  deployed live evaluation results, historical failures and limitations.
