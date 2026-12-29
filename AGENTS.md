# Tribunal — Agent Context

## Project Purpose

This repository contains the Tribunal project for the
Agentic Software Engineering course at Plaksha University.

The Tribunal presents multiple independent reasoned
judgments without replacing human decision-making.

## Source of Truth

Read SPECIFICATION.md before planning or implementing changes.

The official case assets define the factual record,
advocate profiles, judge profiles and output requirements.

Do not invent or silently change course requirements.

## Engineering Rules

- Follow the written specification.
- Explain assumptions and unresolved ambiguities.
- Propose a plan before implementation.
- Implement only the approved scope of the current turn.
- Prefer simple, maintainable solutions.
- Do not introduce unnecessary dependencies.
- Keep secrets out of source code and Git.
- Do not commit or push changes without human approval.
- Do not claim that tests passed unless they were executed.
- Do not fabricate execution logs or verification evidence.

## Architecture Decisions

- Python 3.10-compatible backend.
- FastAPI for the application API.
- Pydantic for structured validation.
- HTML, CSS and JavaScript for the frontend.
- Python asyncio for independent agent execution.
- OpenRouter as the proposed runtime LLM provider.
- SQLite for run persistence.
- Pytest for automated verification.

The architecture may evolve through documented decisions.

## Mandatory Workflow Invariants

- Exactly four advocates.
- Exactly three judges.
- All advocates receive the same charge sheet.
- Advocates execute independently.
- Judges receive all four validated arguments.
- Judges never receive other judges' verdicts.
- Verdicts are never aggregated.
- Failed executions never become verdicts.
- Human judgment remains independent.

## Verification Expectations

Every implementation turn must identify:

- Requirements addressed
- Files changed
- Tests added or updated
- Verification commands
- Actual verification results
- Remaining limitations

Use mocked model responses for deterministic tests.

Live model executions must be distinguished from mocked tests.

## Documentation

Maintain:

- SPECIFICATION.md
- AGENTS.md
- docs/DESIGN.md
- docs/AUDIT_TRAIL.md
- docs/VERIFICATION.md
- README.md

Documentation must reflect actual implementation and
verification, not intended or imagined results.

## Current Project State

Completed:

- Local repository initialized.
- Public GitHub repository created.
- Initial README and .gitignore committed.
- OpenCode 1.19.6 installed.
- Initial project specification prepared.
- Official case materials reviewed and structured case
  assets prepared and validated in Task 002.
- Task 002 independently verified and approved.
- Task 003 mock-mode FastAPI backend implemented, locally
  verified, independently reviewed and approved.
- Task 004 targeted backend hardening implemented with
  regression tests.
- Task 004 responsive Tribunal frontend implemented using
  plain HTML, CSS and JavaScript served by FastAPI.
- Task 004 automated tests executed: 81 passed, including
  the full suite without private assets present.
- Task 004 local real-server smoke test passed: root
  frontend, static routes, charge-sheet loading, edited
  charge-sheet submission, four advocates, three
  independent judges, run retrieval/history, `/docs` and
  private-asset 404 checks.
- Task 005 live OpenRouter integration implemented with
  simulated HTTP responses only (HTTPX MockTransport);
  no real API calls were made.
- Task 005 automated tests executed: 113 passed,
  including simulated live-mode client, retry, observability
  and failure-propagation tests.
- Task 005 configuration loading from environment variables
  and the ignored `.env` file, with explicit environment
  variables taking precedence.
- Task 005 live mode supports configurable timeout, bounded
  retries (default two), exponential backoff with jitter,
  Retry-After handling, concurrency limit (default one live
  request at a time) and a total execution time budget.
- Task 005 run records include per-agent observability
  (requested model, actual returned model, execution mode,
  attempts, latency, token usage where reported, cost where
  reported, sanitized failure category).
- Task 005B live integration hardening implemented and
  verified: official-endpoint-only provider URL validation,
  run-scoped observability with run IDs on observations,
  hard end-to-end deliberation deadlines (including semaphore
  waiting, provider requests and retry delays), strict
  provider response/usage validation, numeric configuration
  validation, `TRIBUNAL_LIVE_ACCESS_TOKEN` gating of public
  live execution, live run rate limiting, a 1,000,000-byte
  incoming request body bound and synthetic endpoint-based
  regression tests.
- Task 005B automated tests executed: 145 passed, including
  run-scoped observability, deadline, response/usage
  validation, endpoint security, configuration, access gate,
  rate limit and request-size tests.
- Task 005C implemented both Tribunal versions in the same
  repository and application: `version_1` uses one
  server-configured LLM for all seven participants and
  `version_2` uses seven distinct server-configured LLMs.
  The frontend selects a version and displays resolved
  assignments from `/api/tribunal-config`; clients cannot
  supply arbitrary model IDs.
- Task 005C completed the remaining live hardening:
  explicit `(run_id, agent_id)` observation keying with
  run cleanup, one deadline across a complete deliberation
  including provider queue waiting, configured `max_tokens`
  instead of character/token comparison, actual received-byte
  request limits, bounded concurrent/queued deliberations,
  charge-sheet field bounds and consistent resolved
  configuration paths.
- Task 005C automated tests executed: 166 passed, including
  the full suite with private course assets temporarily
  absent; Python compilation, JavaScript syntax, Git
  whitespace and asset source-fidelity validation passed.
  No real provider requests were made.
- Task 005D implemented bounded same-model validation
  recovery for observed live execution validation failures:
  at most two correction attempts per participant after an
  advocate or judge output validation failure, sanitized
  validation feedback requesting one complete corrected JSON
  response, same assigned model on every correction for both
  Tribunal versions, and no mock substitution or silent
  output rewriting. Correction attempts remain within client
  concurrency, provider retry and overall deliberation
  deadline limits. Observability now records
  `correction_attempts` and cumulative attempts, latency,
  token usage and cost across attempts where reported
  (missing metrics remain unknown), and shared prompts
  strengthen position/closing length and fact, prediction and
  assumption discipline.
- Task 005D automated tests executed: 179 passed, including
  13 new recovery regressions covering both versions,
  advocates and judges, two-sentence position, overlength
  closing, invalid JSON, exhausted corrections, same-model
  enforcement, independence and stage barriers, deadline
  enforcement, cumulative and missing usage observability,
  sanitized feedback and strengthened prompts. Python
  compilation, JavaScript syntax and Git diff checks passed.
  No real provider requests or credential accesses were made.
- Task 006 implemented secure Render deployment preparation:
  render.yaml free single-worker Python web service configuration,
  startup provisioning of private JSON assets from a base64-encoded
  Render secret ZIP with path, file-type, size, required-asset and
  schema validation, atomic installation, deployment documentation and
  synthetic provisioning regression tests. The core deliberation
  workflow, both Tribunal versions, strict validation, bounded recovery,
  participant independence and live access protection were preserved.
- Task 006 automated tests executed: 217 passed, including 38 new
  provisioning/deployment regressions using synthetic assets only;
  Python compilation, JavaScript syntax and Git diff checks passed. No
  real credentials, `.env` reads, private asset uploads, external API
  calls, deployment, commit or push occurred.
- Task 006B pinned the exact model assignments and reliability settings
  from the successful genuine live evaluations in `render.yaml`,
  preserved secret declarations and provisioning, hardened private asset
  backup restoration on install/restore failure, and updated deployment
  tests and documentation. No deliberation workflow changes were made.
- Task 006B automated tests executed: 222 passed, including 5 new
  deployment configuration and backup recovery regressions using
  synthetic assets only; Python compilation, JavaScript syntax and Git
  diff checks passed. No real credentials, `.env` reads, private asset
  uploads, external API calls, deployment, commit or push occurred.
- Task 007 implemented the deployed reliability corrections without
  changing model assignments, strict validators, participant
  independence, authentication, stage barriers or execution limits:
  the frontend falls back to the validated `execution_mode` from
  `/api/tribunal-config` when `/health` is unavailable, accepts only
  `mock` and `live`, handles conflicting or unknown modes safely by
  disabling runs and hiding the token field, and keeps live token
  authentication unchanged. Provider observability now records a
  sanitized `finish_reason`; token-limit truncation
  (`finish_reason=length`) uses bounded same-model validation recovery
  (maximum two corrections) with a fresh complete concise JSON request,
  preserves available usage/cost metadata on failed attempts, and never
  accepts truncated fragments. Other incomplete responses and
  content-filter/safety terminations are not retried as controls.
  README.md was reorganized into a concise final project README with the
  public deployment URL, architecture, both versions, local live
  evaluation results, honest deployed evaluation status, setup, testing,
  deployment and limitations.
- Task 007 automated tests executed: 230 passed, including regression
  tests for frontend health fallback, conflicting and unknown modes,
  sanitized finish reasons, length-truncation recovery, exhausted
  recovery, content-filter non-retry and preserved observability
  metadata; Python compilation, JavaScript syntax and `git diff --check`
  passed. No real credentials, `.env` reads, private asset transmission,
  real provider calls, deployment, commit or push occurred.
- Task 008 recorded the actual human deployed live verifications of both
  Tribunal versions on the public Render deployment
  (`https://tribunal-a6sz.onrender.com`) on 29 December 2026 and finalized
  submission documentation. Both versions completed genuine live
  executions with 100% final participant validation and 0 model
  mismatches. An earlier deployed Version 2 attempt was `incomplete` and
  correctly preserved valid outputs without fabricating a verdict.
  Independent Task 007 verification was recorded as 230 tests passed with
  two pre-existing dependency warnings, Python compilation, JavaScript
  syntax and asset validation. Earlier local and deployed failures,
  historical evidence and semantic limitations were preserved. Task 008
  was documentation-only: no application code, tests, configuration,
  assets or model assignments were modified, and no live provider calls,
  credentials exposure, commit, push or deployment occurred.

Pending:

- Manual browser verification of remaining visual layout and interactive
  state checklist items in `docs/VERIFICATION.md`; browser-extension tests
  were not performed and are not claimed.
- The documented live evaluations are a limited sample; future runs are
  not guaranteed to succeed. Same-model correction recovery was observed
  on the deployed service, but live token-limit truncation recovery was
  not specifically demonstrated without per-attempt evidence.
- Structural validation still does not establish factual correctness or
  philosophical quality; semantic limitations remain documented.

## Current Development Goal

Final academic submission documentation is complete and reflects actual
local and deployed verification. Task 008 documentation changes have been
independently reviewed and approved for the final commit. Public deployment verification of
both versions succeeded on 29 December 2026; remaining limitations are
recorded honestly in `README.md`, `docs/LIVE_EVALUATION.md` and
`docs/VERIFICATION.md`.

## Task 003 — Backend Implementation

Task 003 mock-mode backend baseline: commit `726fe55`.
Verification: 52 automated tests passed, complete mock
seven-agent workflow succeeded, persistence and retrieval
succeeded.

## Task 004 — Frontend and Backend Hardening

Task 004 implementation instructions:

docs/agent_tasks/004_frontend_and_hardening.md

Task 004 implementation is complete in the working tree and
awaits human review. Backend hardening resolves safe asset
loading, execution-mode derivation, prompt instruction
hierarchy, runtime hindsight exclusion and sanitized API
errors. The frontend provides the charge-sheet editor,
mock-mode labeling, independent advocate/judge displays,
run-snapshot fact traceability, run history, human judgment
reflection and explicit failure states.

Task 004 was mock-mode only; Task 005 added live OpenRouter
mode using simulated HTTP responses. Genuine live model
execution, deployment, Git commit and push remain outside
the current task scope. Browser automation was unavailable;
no browser visual verification is claimed. Tests use
independent synthetic assets and mocked or simulated model
responses. Manual browser verification steps and remaining
limitations are documented in `docs/VERIFICATION.md`.


## Task 006 — Secure Render Deployment Preparation

Task 006 instructions: docs/agent_tasks/006_deployment.md

Task 006 prepares secure public deployment without changing the core
deliberation workflow. `render.yaml` configures a free Python Render web
service with `pip install -r requirements.txt`, a single Uvicorn worker
bound to `0.0.0.0:$PORT`, and health check `/health`. Secret variables
are declared with `sync: false` and no credentials are committed.
`app/provision_assets.py` decodes a base64-encoded Render secret ZIP
file at startup, validates base64, archive size/entry limits, allowed
asset paths, entry types, required assets and strict asset schemas
before atomically installing assets into `TRIBUNAL_ASSET_DIR`. Synthetic
provisioning tests cover success, replacement, malformed archives,
traversal, symlinks, encrypted entries, duplicates, size limits, missing
or invalid assets, startup integration and Render/Git ignore settings.
Public deployment, secret upload, real credentials, external calls,
commit and push remain pending human action. Free hosting limitations
are documented in `README.md`.


## Task 006B — Final Deployment Configuration

Task 006B instructions: docs/agent_tasks/006b_deployment_configuration.md

Task 006B pins the exact assignments from the successful genuine live
evaluations in `render.yaml`: Version 1 uses
`deepseek/deepseek-v4.1-flash`; Version 2 assigns
`deepseek/deepseek-v4.1-flash`, `qwen/qwen3.7-flash`,
`google/gemma-4-31b-it`, `nvidia/nemotron-3.5-lightning`,
`openai/gpt-oss-20b`, `mistralai/mistral-small-3.2-24b-instruct` and
`z-ai/glm-5.3-flash` to the seven official participants. It also pins
timeout 180 seconds, retries 1, concurrency 1, total time budget 900
seconds, maximum completion tokens 8192, maximum concurrent runs 1 and
maximum queued runs 0. Secret declarations remain `sync: false`.

Private asset provisioning backup handling was hardened: failed installs
restore the previous target, and if restoration itself fails the backup
is retained for recovery instead of being deleted. Deployment tests
verify exact deployment values, resolved configuration, secret
declarations and simulated backup recovery failures. The deliberation
workflow was not modified. No real credentials, `.env` reads, private
asset uploads, external API calls, deployment, commit or push occurred.


## Task 007 — Final Deployment Reliability and Documentation

Task 007 instructions:
docs/agent_tasks/007_final_reliability_and_documentation.md

Task 007 addresses two observed deployed issues without changing the seven
verified model assignments, strict validators, participant independence,
authentication, advocate-before-judge stage barrier or execution limits.
The frontend now resolves the execution mode from `/health` with a safe
fallback to the validated `execution_mode` from `/api/tribunal-config`
when `/health` is unavailable. Only `mock` and `live` are accepted;
conflicting or unknown modes are handled explicitly, the live token field
is shown only in live mode and hidden in mock or unknown mode, and run
submission is disabled when the mode is unknown. Backend token
authentication is unchanged.

Provider observability records a sanitized `finish_reason`. Token-limit
truncation (`finish_reason=length`) now uses the existing bounded
same-model validation recovery (maximum two corrections) with a fresh,
complete and concise JSON correction request. Truncated content is never
accepted or concatenated, available usage/cost metadata for failed
attempts is preserved without inventing missing values, and
content-filter or safety-related or other incomplete responses are not
retried as validation corrections.

README.md was reorganized into a concise final project README with the
public deployment URL, objective and course context, both versions,
architecture, reliability safeguards, actual local live evaluation
comparison, honest deployed evaluation status, live access token
instructions, setup/testing/deployment instructions and limitations.
Detailed development history remains in `docs/AUDIT_TRAIL.md`.

Task 007 verification: 230 automated tests passed; Python compilation,
JavaScript syntax and `git diff --check` passed. No real credentials, `.env`
reads, private asset transmission, real provider calls, commit, push or
deployment occurred. Successful deployed live deliberations remained
unverified pending redeployment and human verification at the time of
Task 007.

## Task 008 — Final Evaluation and Submission Documentation

Task 008 instructions: docs/agent_tasks/008_final_evaluation.md

Task 008 documented the actual human deployed live verifications of both
Tribunal versions on the public Render deployment
(`https://tribunal-a6sz.onrender.com`) on 29 December 2026.

- Version 1, run `25618b0e-9ee9-437c-b77c-3ba30b2fe2ea`: completed, live,
  4/4 advocates and 3/3 judges validated, 1 actual distinct model, 0 model
  mismatches.
- Version 2, run `7b590b41-7f48-45db-826d-a822853b6ab6`: completed, live,
  4/4 advocates and 3/3 judges validated, 7 actual distinct models, 0
  model mismatches.
- Earlier deployed Version 2 run
  `87a1c0e7-b693-4705-a952-8906a8012a7d`: incomplete, with valid judge
  outputs preserved, one judge failed after exhausted corrections, and no
  verdict fabricated or aggregated.

Both successful deployed runs produced the same three independent
verdicts (Judge A NOT JUSTIFIED, Judge B JUSTIFIED, Judge C NOT
JUSTIFIED), which does not imply identical reasoning. Same-model
correction recovery was demonstrated, but live token-limit truncation
recovery was not specifically demonstrated without per-attempt evidence.
Earlier local and deployed failures and semantic limitations were
preserved.

Independent Task 007 verification was recorded as 230 automated tests
passed with two pre-existing dependency warnings, Python compilation,
JavaScript syntax and asset validation. Task 008 was documentation-only:
no application code, tests, configuration, assets or model assignments
were modified, and no live provider calls, credentials exposure, commit,
push or deployment occurred.
