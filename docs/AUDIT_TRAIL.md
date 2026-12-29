# Tribunal — Development Audit Trail

## Turn 00 — Project Initialization

Date: 2026-12-21

### Intent

Establish a public repository and a reproducible
development foundation.

### Decisions

- Use OpenCode as the implementation agent.
- Use a Python-based architecture.
- Separate development-time and runtime model providers.
- Maintain specification and context from the beginning.
- Exclude secrets from version control.

### Actions

- Verified Git, Python, Node.js and npm.
- Installed OpenCode 1.19.6.
- Verified GitHub CLI authentication.
- Initialized the Tribunal repository.
- Created README.md and .gitignore.
- Pushed the initial commit to GitHub.
- Prepared the initial specification and agent context.

### Verification

- OpenCode version command succeeded.
- GitHub authentication check succeeded.
- Local main branch matched origin/main.
- Initial working tree was clean.

### Git Reference

917804e — Initialize Tribunal repository with project
intent and secret exclusions.

### Agent Execution

No OpenCode implementation run has occurred yet.

### Pending Decisions

- Runtime model and API credentials.
- Deployment platform.
- Final interface design.
- Official case asset organization.

## Turn 001 — Source Review and Asset Planning

Date: 2026-12-21

### Intent

Review official course materials and prepare a structured
asset implementation plan before application development.

### Pre-run Git Reference

58903f7 — Define first agent task for case asset
preparation and planning.

### Agent Configuration

- Tool: OpenCode 1.19.6
- Model: opencode/deepseek-v4.1-flash-free
- Mode: Planning only
- Reported duration: 1 minute 25 seconds
- Instructions: docs/agent_tasks/001_asset_preparation.md

### Agent Findings

- Core workflow requirements match the official materials.
- Identified ten specification discrepancies or gaps.
- Proposed structured JSON assets for the charge sheet,
  four advocates and three judges.
- Proposed stable fact IDs for evidence traceability.
- Proposed deterministic asset and workflow verification.
- Identified unresolved public redistribution permissions.

### Human Review

Approved JSON assets, independent agent execution,
stable fact IDs and Pydantic v2.

Requested the following refinements:

- Avoid maintaining duplicate schema definitions.
- Require charge-sheet evidence for advocate arguments.
- Distinguish structural validation from factual grounding.
- Enforce word limits through application validation.
- Preserve evidence restrictions without adding unnecessary
  override functionality.
- Keep official and derived course materials private until
  redistribution permission is established.

### Verification

The agent reported successful read-only Git checks.
Original course materials remain ignored and untracked.
No implementation or test execution occurred in this turn.

### Outcome

Planning completed. Asset implementation requires a
separate approved and committed task.

## Turn 002 — Structured Case Assets

Date: 2026-12-21

### Intent

Convert the official case materials into structured,
reusable and verifiable JSON assets, correct the
specification against the source, and verify the assets.

### Pre-run Git Reference

40cb8eb — Review first agent plan and approve structured
asset implementation.

### Agent Configuration

- Tool: OpenCode 1.19.6
- Model: opencode/deepseek-v4.1-flash-free
- Instructions: docs/agent_tasks/002_asset_implementation.md

### Decisions Applied

- Used the official case question wording and case ID/version.
- Created JSON charge sheet, four advocate profiles and three
  judge profiles under `assets/private/`.
- Added stable fact IDs `F-01` through `F-08`, one per official
  agreed-fact paragraph, without adding facts.
- Preserved all six open questions, the note to judges and the
  evidence rules.
- Preserved all four complete advocate profiles and all three
  complete judge profiles, including three books and takeaways
  for each judge.
- Created separate advocate and judge output-format instruction
  files under `assets/private/formats/`.
- Recorded the official exercise-leader evidence exception as
  documentation only, with no override mechanism.
- Corrected SPECIFICATION.md against the official source wording.
- Added a standard-library validation script with optional
  source-fidelity comparison.

### Actions

- Updated SPECIFICATION.md to version 1.1.
- Created:
  - `assets/private/cases/trb-js-001/charge_sheet.json`
  - `assets/private/advocates/trb-js-001/jon_snow.json`
  - `assets/private/advocates/trb-js-001/tyrion_lannister.json`
  - `assets/private/advocates/trb-js-001/daenerys_targaryen.json`
  - `assets/private/advocates/trb-js-001/grey_worm.json`
  - `assets/private/judges/trb-js-001/judge_a.json`
  - `assets/private/judges/trb-js-001/judge_b.json`
  - `assets/private/judges/trb-js-001/judge_c.json`
  - `assets/private/formats/advocate_output_format.json`
  - `assets/private/formats/judge_output_format.json`
  - `scripts/validate_assets.py`
  - `docs/DESIGN.md`
  - `docs/VERIFICATION.md`
- Updated `docs/AUDIT_TRAIL.md`.

### Specification Corrections

- Restored official question wording and defendant name.
- Added the official source, act wording, case title and asset
  version.
- Documented advocate profile fields, side assignments and output
  requirements, including charge-sheet fact-ID references for
  advocate argument points.
- Documented all three judge book lists and full judge output
  requirements.
- Added the note to judges requirement.
- Strengthened evidence-grounding rules and documented the
  exercise-leader exception without an application override.
- Clarified that structural fact-ID validity is not proof of
  semantic grounding.
- Recorded Pydantic v2 as the eventual single source of truth
  and prohibited duplicate handwritten JSON schemas.
- Noted that original and derived course materials remain
  excluded from the public repository.

### Verification

- `python3 scripts/validate_assets.py --check-source` passed:
  8 facts, 6 open questions, 4 advocates (2 defense,
  2 prosecution), 3 judges with 3 books each, and
  211 source-derived strings found verbatim.
- `python3 scripts/validate_assets.py` passed structural checks.
- `python3 -m py_compile scripts/validate_assets.py` succeeded.
- `git check-ignore` confirmed original source files and all
  derived private assets are ignored by Git.
- No dependencies were installed, no application code was
  implemented, and no commit or push was made.

### Remaining Limitations

- Derived assets remain untracked under `assets/private/` pending
  redistribution permission.
- Validation is structural and textual only; semantic grounding
  of future agent outputs is not yet verified.
- No runtime Pydantic models or agent execution exist yet.
- No live model calls were made.

### Independent Human Verification and Review

Date: 2026-12-21

The developer independently reran structural validation,
source-fidelity validation, Python compilation and Git checks.

Results:
- Both asset validation commands passed.
- 211 source-derived strings matched.
- All 10 expected JSON assets were present.
- No original or derived course assets were tracked.
- Git diff whitespace check passed.

Decision: Task 002 approved.

Remaining limitations:
- Structural validation does not establish semantic grounding.
- Post-decision information in role backgrounds must not
  influence runtime judgments.
- Private asset provisioning for deployment remains unresolved.
- Public redistribution permission remains unconfirmed.

Next step: Implement and verify the backend using
deterministic mock model responses.

## Turn 003 — Mock-Mode Backend Implementation

Date: 2026-12-21

### Intent

Implement the approved Task 003 FastAPI backend with strict Pydantic
v2 models, configurable asset loading, independent prompt
construction, deterministic mock LLM responses, asynchronous
seven-agent orchestration, SQLite persistence, API endpoints and
automated tests, without live calls, frontend, deployment or commit.

### Pre-run Git Reference

3f7221d — Specify backend architecture and independent agent
workflow tests.

### Context Read

- `AGENTS.md`
- `SPECIFICATION.md`
- `README.md`
- `docs/DESIGN.md`
- `docs/AUDIT_TRAIL.md`
- `docs/VERIFICATION.md`
- `docs/agent_tasks/002_asset_implementation.md`
- `docs/agent_tasks/003_backend_implementation.md`
- `scripts/validate_assets.py`
- All structured JSON assets under `assets/private/`

### Decisions and Assumptions

- Pydantic v2 models in `app/schemas.py` are the single source of
  truth for asset, profile, output-format, agent-output and run
  validation with unexpected fields forbidden.
- The asset directory is configurable through `TRIBUNAL_ASSET_DIR`,
  the SQLite path through `TRIBUNAL_DB_PATH`, and mode through
  `TRIBUNAL_LLM_MODE` (mock only in this task).
- The submitted charge sheet is deep-copied and passed as the same
  snapshot to all seven agents; preloaded content is used only when
  explicitly requested by `case_id`.
- Each agent receives fresh messages with no shared history.
- Original private profiles are preserved. Runtime prompts state that
  profile background is character context and post-decision events
  must not be used as evidence; no semantic rewriting of private
  profile text was added.
- Sentence counting uses a documented practical terminal-punctuation
  heuristic; word counting uses whitespace splitting. These are
  structural checks, not full linguistic validation.
- Mock outputs are deterministic fixtures, labeled `[MOCK OUTPUT]` in
  textual fields, with `execution_mode: "mock"`; verdict fields remain
  exact allowed values. No live OpenRouter calls are implemented.
- OpenRouter configuration and a placeholder client are prepared for
  future work only.
- SQLite uses parameterized queries, stores full/partial/failed runs
  and sanitizes credential-like error text before persistence.
- Tests use independently authored synthetic assets generated in
  temporary directories and temporary SQLite databases, so no private
  course content is duplicated or required.

### Actions

Created:

- `app/__init__.py`
- `app/main.py`
- `app/schemas.py`
- `app/asset_loader.py`
- `app/prompts.py`
- `app/llm_client.py`
- `app/orchestrator.py`
- `app/validators.py`
- `app/storage.py`
- `requirements.txt`
- `.env.example`
- `pytest.ini`
- `tests/conftest.py`
- `tests/test_schemas_and_assets.py`
- `tests/test_prompts_and_validation.py`
- `tests/test_orchestrator.py`
- `tests/test_api.py`

Updated:

- `README.md`
- `AGENTS.md`
- `docs/DESIGN.md`
- `docs/VERIFICATION.md`
- `docs/AUDIT_TRAIL.md`

### Verification

- `.venv/bin/pytest -q` passed: 52 tests, 2 dependency deprecation
  warnings.
- The same 52 tests passed after temporarily moving `assets/private`
  aside, proving tests run without private assets.
- `.venv/bin/python -m compileall -q app tests` succeeded.
- `python3 scripts/validate_assets.py --check-source` passed with
  211 source-derived strings matched.
- Git ignore checks confirmed private assets, generated database,
  `.venv` and `.env` remain ignored; no private asset, credential or
  generated database entered Git tracking.
- Local mock API smoke test with Uvicorn succeeded: health, cases,
  preloaded case, synchronous run creation, run retrieval, run list
  and `/docs` all worked. Mock run completed with four advocate
  outputs and three separate verdicts; no aggregation field was
  present.

### Outcome

Mock-mode backend implementation and local verification complete.
No frontend, live model calls, deployment, commit or push occurred.
Working tree changes await human review.

### Task 003 — Independent Human Verification

Date: 2026-12-21

The developer independently executed the automated tests,
Python compilation, source-fidelity validation, API smoke
tests, persistence retrieval and Git checks.

Observed results:

- 52 tests passed in 2.57 seconds.
- Two non-blocking dependency deprecation warnings.
- Python compilation completed without errors.
- Asset validation passed.
- 211 source-derived strings matched.
- Health and case-list endpoints responded successfully.
- Four advocates and three judges executed successfully.
- All three verdicts were returned separately.
- No agent execution failures occurred.
- Completed run was successfully retrieved from storage.
- No private course assets were tracked by Git.
- Git diff whitespace check passed.

Verified run ID:
61b40cdd-e979-4936-82fc-1c8b922fe683

Execution mode: mock
Run status: completed
Observed execution duration: approximately 77.1 ms.

Human review identified the following improvements:

- Restrict case identifiers and asset paths.
- Remove hardcoded execution-mode metadata.
- Clarify prompt instruction hierarchy.
- Strengthen protection against hindsight.
- Improve judge evidence-reference validation.
- Strengthen error sanitization before live integration.

Decision:
Approve the verified mock backend as a development baseline.
Resolve identified issues before live model execution.

Mock execution does not establish genuine reasoning quality
or semantic factual grounding.

## Turn 004 — Backend Hardening and Tribunal Frontend

Date: 2026-12-21

### Intent

Implement approved Task 004: targeted backend hardening and a
complete responsive mock-mode Tribunal frontend, with regression tests,
local verification and documentation updates. No live LLM calls,
deployment, commit or push.

### Pre-run Git Reference

`38e452b` — Specify Tribunal frontend design and backend hardening
requirements.

### Context Read

- `AGENTS.md`
- `SPECIFICATION.md`
- `README.md`
- `docs/DESIGN.md`
- `docs/VERIFICATION.md`
- `docs/AUDIT_TRAIL.md`
- `docs/agent_tasks/004_frontend_and_hardening.md`
- Existing structured case assets under `assets/private/`
- Existing backend modules and tests under `app/` and `tests/`

### Decisions and Assumptions

- Preserve all Task 003 workflow invariants: exactly four independent
  advocates, exactly three independently context-isolated judges,
  identical charge-sheet snapshots, validation barrier before judges,
  persisted partial/failed runs, and no aggregation, ranking, voting or
  combined verdict.
- Mock mode remains the only supported execution mode. The orchestrator
  derives execution mode and model metadata from the configured client
  and rejects unsupported clients rather than hardcoding "mock".
- Safe case-ID validation uses `^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$` and
  resolved-path containment under each asset subdirectory.
- Prompt hierarchy separates trusted system/workflow/output instructions
  from untrusted charge-sheet, profile and generated-advocate data.
- Hindsight exclusion is implemented as a sentence-level runtime
  sanitizer for post-decision profile sentences without modifying
  private source assets. This is a heuristic, not semantic rewriting.
- API error handling returns safe details and redacts secret-like model
  configuration values; unexpected errors return a generic 500 response.
- `AgentExecutionStatus` gains optional display metadata (`side`,
  `title`, `speaks_for`, `based_on`) so the frontend reads case-specific
  labels from the run record instead of embedding case facts or names.
- Frontend is plain HTML, CSS and JavaScript served by FastAPI with no
  new dependencies and no build step. Dynamic DOM is built with
  `textContent` and no `innerHTML`.
- Current charge-sheet edits are submitted for new runs; fact-reference
  dialogs read the submitted run snapshot so historical runs remain
  traceable after further edits.
- Human-judgment reflection is intentionally browser-local and never
  persisted.

### Actions

Updated backend:

- `app/asset_loader.py` — case-ID validation and safe directory
  containment.
- `app/llm_client.py` — execution-mode metadata defaults and
  `UnsupportedExecutionModeError`; mock/live modes reported by clients.
- `app/orchestrator.py` — client-derived execution metadata, secret
  redaction, unsupported-mode rejection, profile-derived agent display
  metadata.
- `app/prompts.py` — trusted/untrusted prompt structure, post-decision
  profile sentence sanitizer.
- `app/main.py` — sanitized error handlers, explicit `/` `/styles.css`
  `/app.js` routes, no private directory static exposure.
- `app/schemas.py` — optional display/traceability metadata on agent
  execution status.
- `.env.example` — updated scope comment for Task 004.

Created frontend:

- `frontend/index.html`
- `frontend/styles.css`
- `frontend/app.js`

Updated tests:

- `tests/conftest.py`
- `tests/test_api.py`
- `tests/test_orchestrator.py`
- `tests/test_prompts_and_validation.py`
- `tests/test_schemas_and_assets.py`
- `tests/test_frontend.py` (new)

Updated documentation:

- `README.md`
- `AGENTS.md`
- `docs/DESIGN.md`
- `docs/VERIFICATION.md`
- `docs/AUDIT_TRAIL.md`

### Verification

- `.venv/bin/pytest -q` passed: 81 tests, 2 dependency deprecation
  warnings, 2.87 seconds.
- The same 81 tests passed with `assets/private` temporarily moved
  aside: 2.93 seconds.
- `.venv/bin/python -m compileall -q app tests` and
  `node --check frontend/app.js` succeeded.
- Runtime prompt inspection confirmed the private Grey Worm
  post-decision sentence was excluded from advocate messages,
  pre-decision background and role instructions remained, the original
  asset was unchanged, and trusted/untrusted hierarchy sections were
  present. No live model call was made.
- Local real-server mock smoke test on port 8124 passed: `/`,
  `/styles.css`, `/app.js`, `/health`, `/api/cases`,
  `/api/cases/TRB-JS-001`, edited-charge-sheet `POST /api/runs`,
  run retrieval/history, `/docs` and `/openapi.json` worked. The run
  completed with 4 advocates and 3 separate judge verdicts, preserved
  the edited snapshot, and exposed no aggregation fields. Private and
  unintended paths returned HTTP 404.
- Verified smoke run ID:
  `c7bd42c2-018a-4120-a19b-18cad87f3f07`; status `completed`; mode
  `mock`; timestamps
  `2026-12-21T09:38:39.436018+00:00` to
  `2026-12-21T09:38:39.484668+00:00`.
- `git check-ignore` confirmed `assets/private/`, `data/tribunal.db`,
  `.venv` and `.env` remain ignored.
- Browser automation availability check found no Chromium/Chrome/Firefox
  executable and no Playwright/Selenium module. No automated browser
  or visual verification was performed or claimed.

### Remaining Limitations

- Manual browser verification (desktop, mobile, loading/error states,
  editor, fact traceability, judge presentation, history, keyboard and
  accessibility checks) remains pending; checklist is recorded in
  `docs/VERIFICATION.md`.
- Prompt hindsight removal is heuristic; private profile semantics are
  not fully re-authored.
- Mock outputs are deterministic fixtures and do not establish genuine
  reasoning quality or semantic factual grounding.
- Live OpenRouter integration, deployment, Git commit and Git push
  remain outside Task 004 scope.

### Outcome

Task 004 implementation and local automated/real-server verification
complete. Working-tree changes await human review. No commit or push
was made.

### Task 004 — Independent Human Verification

Date: 2026-12-21

The developer independently executed automated tests,
Python compilation, JavaScript syntax validation,
Git checks and desktop browser verification.

Observed results:

- 81 automated tests passed in 3.02 seconds.
- Two non-blocking dependency deprecation warnings.
- Python compilation passed.
- JavaScript syntax validation passed.
- Git whitespace checks passed.
- No private course assets were tracked.

Browser verification:

- Tribunal homepage rendered successfully.
- Official charge sheet displayed correctly.
- Mock execution mode was clearly identified.
- Four independent advocate outputs were displayed.
- Advocate counterarguments, doubts and closing
  statements were expandable.
- Evidence reference F-01 resolved to the correct
  submitted charge-sheet snapshot.
- Three independent judge verdicts were displayed.
- Run history was accessible.
- No collective verdict was displayed.
- Human reflection remained separate from agent execution.

Verified browser run:
ae0f901e-58b7-41d1-8a74-ee93e981914b

Execution mode: mock
Run status: completed

Human design review:

The charcoal, ivory and antique-gold visual identity
was accepted. Defense and prosecution are visually
distinguished, and the three judges receive equal
visual prominence.

Remaining verification and improvements:

- Manual charge-sheet editing and reset verification.
- Mobile responsiveness verification.
- Check judge panel overflow at narrower widths.
- Remove redundant open-question identifiers.
- Consider navigation between long page sections.
- Evaluate rendering of genuine model-generated outputs.
- Evaluate semantic factual grounding during live execution.

Decision:

Approve Task 004 as the verified mock-mode application
baseline. Proceed to live LLM integration.

Mock outputs do not establish genuine reasoning quality.

## Turn 005 — Live LLM Integration

Date: 2026-12-22

### Intent

Implement the approved Task 005: live OpenRouter LLM
integration using the existing provider abstraction and HTTPX,
with mock mode remaining the default, configuration loading
from environment variables and the ignored `.env` file,
structured JSON request/response handling, bounded retries,
concurrency limits, observability, explicit failure handling,
frontend updates and regression tests. No real API calls,
credential access or Git commit/push.

### Pre-run Git Reference

`f5f66fe` — Specify live OpenRouter integration and provider
reliability requirements.

### Context Read

- `AGENTS.md`
- `SPECIFICATION.md`
- `docs/DESIGN.md`
- `docs/VERIFICATION.md`
- `docs/AUDIT_TRAIL.md`
- `docs/agent_tasks/005_live_llm_integration.md`
- `app/llm_client.py`, `app/orchestrator.py`, `app/main.py`,
  `app/schemas.py`, `frontend/app.js` and the existing tests.

### Decisions and Assumptions

- Pydantic v2 models in `app/schemas.py` remain the single
  source of truth; a new `LLMObservation` model records
  per-agent observability and `RunRecord` gained an optional
  `observability` mapping keyed by agent ID. Legacy records
  without `observability` remain loadable.
- Configuration is loaded from environment variables and the
  ignored `.env` file; explicit environment variables take
  precedence. Supported modes are `mock` (default) and
  `openrouter`. OpenRouter mode requires `OPENROUTER_API_KEY`
  and `OPENROUTER_MODEL`; there is no silent fallback from live
  mode to mock mode.
- Reliability settings: `TRIBUNAL_LLM_TIMEOUT=30`,
  `TRIBUNAL_LLM_MAX_RETRIES=2`,
  `TRIBUNAL_LLM_MAX_CONCURRENCY=1`,
  `TRIBUNAL_LLM_BACKOFF_BASE_DELAY=0.5`,
  `TRIBUNAL_LLM_BACKOFF_MULTIPLIER=2.0`,
  `TRIBUNAL_LLM_TOTAL_TIME_BUDGET=300`.
- The OpenRouter client sends one chat completion request per
  LLM request with an `Authorization: Bearer` header, the
  configured model, the existing prompt messages and
  `response_format: {"type": "json_object"}`. Completion text
  must parse as a single JSON object (fences/prose tolerated);
  malformed, empty or truncated output is an explicit failure.
- Retries cover HTTP 408, 429, 500, 502, 503, 504, network
  failures and timeouts; authentication failures (HTTP 401
  and 403) and invalid configuration are never retried.
  Retry-After is respected; backoff uses exponential growth
  with jitter; delays are bounded by the total execution time
  budget.
- Concurrency is limited to `TRIBUNAL_LLM_MAX_CONCURRENCY`
  (default one live request at a time) via an asyncio
  semaphore.
- The orchestrator accepts `mock` and `live` execution modes
  (any other mode is rejected with
  `UnsupportedExecutionModeError`), preserves the four
  advocate/two-stage judge workflow, the validation barrier,
  the immutable charge-sheet snapshot, agent independence and
  the absence of verdict aggregation.
- Failed live requests are recorded as agent failures with
  sanitized errors; no mock substitution occurs.

### Actions

Created:

- `app/config.py` — environment/.env loading with precedence,
  mode resolution, reliability settings and configuration
  validation.
- Live OpenRouter client implementation in
  `app/llm_client.py` (`OpenRouterLLMClient`) with retries,
  Retry-After handling, concurrency limiting, structured JSON
  request/response handling and per-agent observation
  recording; `MockLLMClient` now also records observations.
- `LLMObservation` schema and `RunRecord.observability`.
- Orchestrator observability attachment and support for
  `live` execution mode.
- `app/main.py` configuration-based client construction.
- `.env.example` updated with the new variables.
- Frontend: live-mode note in the mode banner, run summary
  display of configured and returned model, removal of
  redundant open-question identifiers.
- Tests: `tests/test_config.py`,
  `tests/test_openrouter_client.py`,
  `tests/test_live_orchestrator.py`,
  `tests/test_openrouter_api.py`; existing tests updated for
  the new `RunRecord` key set and the supported live mode.

Updated documentation:

- `README.md`
- `AGENTS.md`
- `docs/DESIGN.md`
- `docs/VERIFICATION.md`
- `docs/AUDIT_TRAIL.md`

### Verification

- `.venv/bin/pytest -q`: 113 passed, 2 warnings in 5.11s.
- Same suite without private assets: 113 passed, 2 warnings in
  4.84s.
- `.venv/bin/python -m compileall -q app tests`: success.
- `node --check frontend/app.js`: success.
- `git diff --check`: success.
- No real API calls, no credential reads, no private course
  asset transmission, no Git commit or push.

### Remaining Limitations

- Genuine live model execution with real OpenRouter
  credentials remains unverified; it must be performed by an
  independent human.
- Simulated provider responses are not genuine AI judgments.
- Prompt injection and semantic factual grounding of live
  model outputs are not verified; the trusted/untrusted prompt
  hierarchy and hindsight boundaries are unchanged.
- Missing provider metrics remain unknown, not fabricated as
  zero.
- Live mode will transmit the submitted charge-sheet snapshot
  and the agent context to the configured OpenRouter
  endpoint when a real request is made. This task made no real
  requests; no private course asset content was transmitted
  externally.
- The ignored `.env` file is loaded by the application as
  required; its contents were never read or displayed during
  implementation.
- Manual browser verification of the Task 005 frontend
  changes remains outstanding.

### Outcome

Task 005 live-mode implementation and simulated verification
complete. Working-tree changes await human review. No commit or
push was made.

### Task 005 — Independent human verification and review

Date: 2026-12-22

Coding model: opencode/flint-v1.1-free

The previous DeepSeek coding model exceeded its free usage
allowance. Flint passed a minimal connectivity test and
completed the committed Task 005 specification.

Independent verification:
- 113 automated tests passed in 6.57 seconds.
- Two non-blocking dependency deprecation warnings.
- Python compilation passed.
- JavaScript syntax validation passed.
- Asset validation passed, including 211 source-fidelity checks.
- Git whitespace validation passed.
- No private course assets are tracked.
- The environment example contains no API credentials.

Browser verification:
- Run ID: 64b14a01-46e1-41ac-8239-c3e8c6d43e19.
- Execution mode: mock.
- Four advocates and three judges completed successfully.
- Configured model and unknown returned model displayed.
- Redundant open-question identifiers removed.
- Independent verdicts and human judgment preserved.
- Evidence-reference interaction and history navigation
  were not independently reconfirmed during this pass.

Independent code review identified:
1. Provider URL validation permits arbitrary HTTP(S) hosts.
2. Execution time budget is not a hard end-to-end deadline.
3. Shared agent-keyed observations may mix concurrent runs.
4. Unexpected HTTP statuses and truncated completions
   require stronger validation.
5. Missing actual-model metadata must remain unknown.
6. Configured asset directory is not consistently applied.
7. Configuration parsing requires stronger numeric validation.
8. Public deployment requires bounded resource consumption
   and protection against unrestricted provider usage.

Decision:
Preserve this tested initial integration as an intermediate
development baseline. Correct the review findings in a
separately specified and verified hardening task before
public live deployment.

Genuine provider execution remains unverified because
three free OpenRouter models returned HTTP 429.
No genuine Tribunal deliberation has been claimed.
Private asset redistribution and external-processing
permission remain unresolved.

## Task 005B — Independent verification and review (2026-12-29)

The interrupted implementation was recovered after restarting the laptop.

Independent verification:
- 145 automated tests passed, with 2 dependency deprecation warnings.
- Python compilation and JavaScript syntax checks passed.
- Git whitespace checks passed.
- Asset validation passed, including 211 source-fidelity checks.
- API credentials and private assets remain excluded from Git.

Implemented improvements include endpoint restrictions, live access
protection, rate limiting, provider response validation and observability.

Independent review identified remaining issues:
- Shared mutable run scope can interfere with overlapping runs.
- Execution deadlines are per participant rather than per deliberation.
- Character length is incorrectly compared with a token limit.
- Request size protection relies on declared Content-Length.
- Configured asset directory is not consistently applied.
- Concurrent deliberations require an explicit resource limit.

Decision: preserve the tested implementation as an intermediate baseline
and resolve these findings in Task 005C.

Updated course requirement received from the instructor:
Version 1 uses one LLM for all seven participants.
Version 2 uses seven distinct LLMs.
Both versions must share the same repository and deployed application.
All other case and workflow requirements remain unchanged.

The course-provided OpenRouter credential has been configured locally.
Its non-renewable spending limit is USD 5.
Genuine provider execution has not yet been verified.

## Task 005C — Two Tribunal Versions and Final Hardening (2026-12-29)

### Intent

Implement the updated course requirement that one repository and
application support both a single-LLM Tribunal version and a
seven-distinct-LLM Tribunal version, while resolving the remaining
Task 005B live-integration review findings and updating documentation
and verification. Do not make real provider calls, read real
credentials, commit, push or deploy.

### Decisions and Assumptions

- `version_1` means one server-configured model assignment for all seven
  participants; `version_2` means seven distinct server-configured model
  assignments, one per participant.
- Model selection is configuration, not client input: the request
  selects only `version`, and clients cannot provide arbitrary model
  IDs. The frontend reads resolved assignments from
  `/api/tribunal-config`.
- Both versions share one orchestration path, prompts, profiles,
  charge-sheet snapshot, evidence constraints and independent verdict
  presentation. Version 1 is the default for compatibility.
- Version 1 model precedence is `TRIBUNAL_VERSION1_MODEL`, legacy
  `OPENROUTER_MODEL`, then the built-in default. Version 2 defaults are
  overridden with `TRIBUNAL_VERSION2_MODEL_<AGENT_ID_UPPER>` and must
  remain complete and distinct.
- Mock execution records configured models but keeps actual model
  metadata unknown. Actual diversity is reported separately from
  configured diversity and missing/mismatched live metadata is not
  fabricated.
- Observability uses explicit `(run_id, agent_id)` keying; one global
  deadline bounds a complete deliberation; configured `max_tokens` is
  sent to the provider; actual received bytes enforce the request limit;
  bounded active/queued deliberations protect server capacity.

### Actions

- Added `app/model_assignments.py` for version validation, defaults,
  per-run assignment resolution and configured/actual diversity
  summaries.
- Updated `app/config.py` for model configuration, finite bounds,
  deliberation capacity and sanitized malformed-configuration errors.
- Updated `app/schemas.py` for version/assignment/diversity fields,
  mismatch metadata and charge-sheet bounds with legacy compatibility.
- Updated `app/llm_client.py` for explicit run/agent observation keying,
  cleanup, request deadlines, `max_tokens`, model mismatch reporting and
  mock actual-model handling.
- Updated `app/orchestrator.py` to execute both versions, freeze
  assignments, share one deliberation deadline and persist version and
  diversity metadata.
- Updated `app/rate_limit.py` and `app/main.py` for bounded
  concurrent/queued runs, actual received-byte limits, the version
  config endpoint, consistent resolved configuration and HTTP 429/413/
  503 handling.
- Updated frontend HTML/CSS/JavaScript for version selection, resolved
  model assignment display, version metadata, diversity and
  missing/mismatch states without hardcoded model IDs or `innerHTML`.
- Updated documentation (`.env.example`, `SPECIFICATION.md`, `README.md`,
  `AGENTS.md`, `docs/DESIGN.md`, `docs/VERIFICATION.md`) and added/
  updated regression tests and fixtures.

### Verification

- `pytest -q`: 166 passed, 2 pre-existing dependency warnings in 6.69s.
- Same suite with private course assets temporarily absent: 166 passed,
  2 warnings in 6.54s.
- `python3 -m compileall -q app tests`: successful, no output.
- `node --check frontend/app.js`: successful, no output.
- `git diff --check`: successful, no output.
- `python3 scripts/validate_assets.py --check-source`: passed with 211
  source-derived strings found verbatim.
- No real provider request was made; tests use synthetic assets and
  simulated provider responses. Genuine live model execution, manual
  browser verification, deployment and commit/push remain pending.

### Independent verification of Task 005C

- 166 automated tests passed in 7.16 seconds.
- Two existing dependency deprecation warnings.
- Asset validation and 211 source-fidelity checks passed.
- Python compilation, JavaScript syntax and Git whitespace checks passed.
- Reviewed configuration, orchestration, provider client and API changes.
- Both Tribunal versions completed manual browser tests in mock mode.

Version 1 mock run:
27d928bd-2d0a-4148-8856-dd535a2118bb

Version 2 mock run:
28aed9f6-2057-4e5f-8671-100dff268ff0

Both runs returned four validated advocate outputs and three
independent judge verdicts.

Version 1 displayed one configured model.
Version 2 displayed seven distinct configured models.
Actual model identities remained unknown in mock mode.

The six remaining Task 005B findings were addressed in the
reviewed implementation.

Genuine OpenRouter execution and deployment remain pending.


## Task 005D — Bounded validation recovery (2026-12-29)

### Intent

Implement bounded same-model validation recovery for the observed
genuine live execution validation failures without changing strict
validation, participant independence, stage barriers or both Tribunal
version requirements. No credential access, real provider calls,
commit, push or deployment.

### Decisions and Assumptions

- Recovery applies only after output validation failure (including
  malformed/empty model JSON output), with a hard maximum of two
  correction attempts per participant in addition to the initial
  request. Provider execution failures such as exhausted HTTP 429
  retries are not converted into corrections.
- Every correction reuses the participant's frozen server-side model
  assignment and the existing orchestration, concurrency, provider
  retry and deliberation-deadline machinery. Failed model outputs are
  never silently truncated, rewritten, substituted with another model
  or replaced by mock output.
- Correction messages preserve the participant's original allowed
  context and add sanitized validation feedback requesting one
  complete corrected JSON response. Rejected response text is not
  replayed.
- Observability extends the existing per-agent `LLMObservation` with
  `correction_attempts` and cumulative attempts, latency, tokens and
  cost across attempts. Missing metrics stay unknown (`null`), not
  zero; legacy records default `correction_attempts` to zero.
- Shared prompts are strengthened for one-sentence positions, closing
  target/maximum length, fact/prediction/assumption separation and
  unsupported factual claims.

### Actions

- Updated `app/llm_client.py` with `LLMMalformedOutputError` and
  retention of parsed usage/model metadata on malformed completions.
- Updated `app/prompts.py` with strengthened shared/advocate prompt
  instructions and `build_correction_messages`.
- Updated `app/schemas.py` with `LLMObservation.correction_attempts`.
- Updated `app/orchestrator.py` with one shared bounded
  validation-recovery loop for advocates and judges in both versions,
  deadline guard, sanitized feedback and cumulative observation
  aggregation.
- Added `tests/test_validation_recovery.py` and updated existing
  persistent-invalid-output expectations in `tests/test_orchestrator.py`
  and `tests/test_live_orchestrator.py`.
- Updated `AGENTS.md`, `README.md`, `docs/DESIGN.md`,
  `docs/VERIFICATION.md` and this audit trail.

### Verification

- `.venv/bin/pytest -q`: 179 passed, 2 pre-existing dependency
  deprecation warnings in 7.69s.
- `python3 -m compileall -q app tests`: successful, no output.
- `node --check frontend/app.js`: successful, no output.
- `git diff --check`: successful, no output.
- No real OpenRouter request, real credential access, `.env` read,
  commit, push or deployment occurred. Tests use synthetic assets and
  simulated provider responses.

### Remaining Limitations

- Genuine live re-execution after recovery changes remains pending
  independent human verification.
- Semantic factual grounding and prompt-injection resistance are not
  proven by structural validation or simulated tests.
- Bounded recovery adds at most two correction requests per participant
  within the existing overall deadline; live provider behavior under
  correction remains to be observed by a human.

### Task 005D — Independent verification (2026-12-29)

Coding agent: OpenCode / DeepSeek V4.1 Flash Free.

Independent verification:
- 179 tests passed, 2 existing dependency warnings.
- 211 source-derived strings verified.
- Python compilation and JavaScript syntax passed.
- Git diff checks passed.
- Credentials and private assets remain untracked.

Reviewed bounded same-model correction, participant
independence, stage barriers, shared deadlines and
cumulative observability.

Remaining limitations:
- Semantic factual grounding is not guaranteed.
- Actual model metadata reflects the last reported attempt.
- Provider usage may be incomplete.
- Correction counts are available through the API but
  are not explicitly displayed in the frontend.

Genuine live verification of the recovery implementation
remains pending.

### Final genuine live verification (2026-12-29)

Both Tribunal versions completed on the latest build.

Version 1:
7f4f5f0e-c41b-46b2-a3a5-86186d2bd0a6

Version 2:
7986a535-a6df-4df6-a7d3-f9c1a6b6ec93

Verified all seven participant outputs in each version.
Verified actual model diversity of one and seven respectively.

Version 2 demonstrated genuine validation recovery:
Judges A and C each completed after one same-model correction.

Compared provider-reported usage, costs, attempts,
execution duration and independent verdicts.

Full results: docs/LIVE_EVALUATION.md.

Local implementation and live verification complete.
Public deployment and submission remain pending.


## Task 006 — Secure deployment preparation (2026-12-29)

### Intent

Prepare the existing FastAPI application for deployment as a single
Render web service with secure private asset provisioning, synthetic
regression tests and deployment documentation, without changing the
core deliberation workflow or accessing real credentials/assets.

### Decisions and Assumptions

- Render configuration is a Blueprint (`render.yaml`) for one free
  Python 3.10.13 web service. It installs `requirements.txt`, starts one
  Uvicorn worker bound to `0.0.0.0:$PORT`, checks `/health`, and marks
  `OPENROUTER_API_KEY` and `TRIBUNAL_LIVE_ACCESS_TOKEN` as `sync: false`.
- Private JSON assets are supplied through a Render secret file
  configured by `TRIBUNAL_ASSET_ARCHIVE_FILE`, containing a
  base64-encoded ZIP archive. When unset (local development), existing
  `TRIBUNAL_ASSET_DIR` loading is unchanged. Explicit `asset_dir` or
  `asset_loader` overrides skip provisioning.
- Provisioning is fail-closed and bounded: strict base64, secret/archive
  /entry/total size and entry-count limits, relative allowed JSON paths,
  regular entries with stored/deflated compression, no encryption,
  symlinks or duplicates, required layout checks before extraction,
  UTF-8 JSON parsing, staging validation through existing
  `AssetLoader`/Pydantic schemas and atomic target replacement. Failures
  abort startup with sanitized `AssetProvisioningError` messages and
  leave existing assets untouched.
- `*.zip` and `*.b64` are added to `.gitignore`; no private archive,
  credential, token or local database is committed.

### Actions

- Added `app/provision_assets.py`.
- Updated `app/config.py` for optional `TRIBUNAL_ASSET_ARCHIVE_FILE` and
  `app/main.py` for startup provisioning before asset loading.
- Added `render.yaml` and updated `.gitignore` and `.env.example`.
- Added `tests/test_deployment_provisioning.py` with 38 synthetic
  provisioning, startup integration and deployment configuration tests.
- Updated `README.md`, `AGENTS.md`, `docs/DESIGN.md`,
  `docs/VERIFICATION.md` and this audit trail with Task 006 status,
  exact Render configuration instructions and free hosting limitations.

### Verification

- `.venv/bin/pytest -q`: 217 passed, 2 pre-existing dependency
  deprecation warnings in 8.14s.
- `.venv/bin/python -m compileall -q app tests scripts`: successful, no
  output.
- `node --check frontend/app.js`: successful, no output.
- `git diff --check`: successful, no output.
- No real `.env` read, real credential access, private asset upload,
  external API call, Render deployment, commit or push occurred. Tests
  used synthetic assets and archives only.

### Remaining Limitations

- The service was not deployed to Render; a human must configure secret
  environment variables, upload the private asset secret file and verify
  the deployed URL.
- Render free hosting limitations remain: cold starts, ephemeral SQLite
  run history, limited resources and single-worker operation, plus
  OpenRouter model availability and rate limits.
- The shared live access token and in-process rate/capacity limits are
  coarse protections, not multi-user authentication or distributed rate
  limiting.


## Task 006B — Final deployment configuration (2026-12-29)

### Intent

Preserve the exact model assignments and reliability settings from the
successful genuine live evaluations in `render.yaml`, update deployment
tests and documentation, and review backup restoration safety in private
asset provisioning without touching the deliberation workflow, secrets
or external services.

### Decisions and Assumptions

- Successful live evaluations in `docs/LIVE_EVALUATION.md` define the
  deployment model assignments: Version 1 uses
  `deepseek/deepseek-v4.1-flash` for all participants; Version 2 uses
  seven distinct models including `nvidia/nemotron-3.5-lightning` for
  Grey Worm (which intentionally overrides the built-in default in
  deployment).
- Reliability and capacity settings from those evaluations are pinned in
  `render.yaml`: timeout 180, retries 1, concurrency 1, total time budget
  900, maximum completion tokens 8192, maximum concurrent runs 1 and
  maximum queued runs 0.
- Existing secret declarations (`sync: false` for `OPENROUTER_API_KEY`
  and `TRIBUNAL_LIVE_ACCESS_TOKEN`) and startup provisioning remain
  unchanged.
- Backup restoration is fail-safe: the previous target backup is removed
  only after a successful new installation. If install rename fails, the
  backup is restored; if that restoration also fails, the backup is
  retained for recovery instead of being deleted during cleanup. Backup
  or install rename failures are reported as sanitized
  `AssetProvisioningError` messages.

### Actions

- Updated `render.yaml` with exact Version 1/Version 2 model assignments
  and reliability/capacity settings.
- Hardened `app/provision_assets.py` backup and restore error paths.
- Updated `tests/test_deployment_provisioning.py` to assert exact
  deployment values, resolved configuration and secret declarations, and
  added synthetic filesystem failure regressions for successful restore,
  failed restore preserving the backup, and failed backup move preserving
  the existing target.
- Updated `README.md`, `AGENTS.md`, `docs/DESIGN.md`,
  `docs/VERIFICATION.md` and this audit trail.

### Verification

- `.venv/bin/pytest -q`: 222 passed, 2 pre-existing dependency
  deprecation warnings in 7.92s.
- `.venv/bin/python -m compileall -q app tests scripts`: successful, no
  output.
- `node --check frontend/app.js`: successful, no output.
- `git diff --check`: successful, no output.
- No real `.env` read, real credential access, private asset upload,
  external API call, Render deployment, commit or push occurred. Tests
  used synthetic assets and simulated filesystem failures only.

### Remaining Limitations

- Public deployment and independent verification of the deployed service
  remain pending human action.
- Genuine live execution in the deployed Render environment remains
  unverified; the pinned settings reflect the local successful live
  evaluations recorded in `docs/LIVE_EVALUATION.md`.
- If restoration of a previous asset backup fails, the backup remains on
  disk beside the target for manual recovery; the error is surfaced and
  startup still fails closed.


## Task 007 — Final deployment reliability and documentation (2026-12-29)

### Intent

Resolve two observed deployed reliability issues without changing the
verified model assignments or deliberation invariants, and finalize the
project README and supporting documentation.

### Context and Specification

Task 007 instructions are in
`docs/agent_tasks/007_final_reliability_and_documentation.md`. Baseline
was commit `0d4f0fe` with 222 passed tests and a Render deployment at
`https://tribunal-a6sz.onrender.com`.

Observed deployed issues:

- A browser blocked `GET /health`, leaving the frontend execution mode
  unknown and the live access token field hidden even though
  `/api/tribunal-config` was available.
- Deployed runs failed with `finish_reason` not equal to `stop`
  (Version 1 Judge C, Version 2 Grey Worm). Exact finish reasons had not
  been recorded; token-limit truncation was suspected but unconfirmed.

### Decisions and Assumptions

- Frontend mode resolution accepts only `mock` and `live`. `/health`
  remains primary; when `/health` is unavailable the validated
  `execution_mode` from `/api/tribunal-config` is the safe fallback.
  Conflicting, unsupported or entirely unavailable modes resolve to an
  explicit unknown state that disables run submission and hides the live
  token field. Backend token authentication is unchanged.
- Provider `finish_reason` is sanitized to a bounded token and stored in
  `LLMObservation.finish_reason` (default null for legacy records).
- Incomplete provider responses are classified: `length` produces
  `LLMTruncatedOutputError` / `truncated_response`; other incomplete
  finish reasons produce `LLMIncompleteResponseError` /
  `incomplete_response`; other provider response failures remain
  `malformed_response`.
- Only `finish_reason=length` reuses the Task 005D bounded same-model
  validation-recovery loop (maximum two corrections). Content-filter or
  safety-related and other incomplete responses are not retried as
  validation corrections. Truncated content is never accepted,
  concatenated or replayed.
- Provider metadata is captured before rejecting an incomplete response so
  available actual model, usage and cost values remain observable; missing
  values stay unknown.
- Correction requests ask for one fresh, complete and concise JSON
  response while preserving participant independence, stage barriers,
  deadlines, concurrency and retry limits.
- README.md is a concise final project document; development history
  remains in this audit trail and detailed verification in
  `docs/VERIFICATION.md`.

### Actions

- Updated `app/schemas.py` with optional `finish_reason` observability.
- Updated `app/llm_client.py` with sanitized finish reasons, distinct
  incomplete/truncated response exceptions and failure categories,
  metadata capture before rejection, and finish-reason observability.
- Updated `app/orchestrator.py` with bounded recovery only for token-limit
  truncation and cumulative finish-reason observability.
- Updated `app/prompts.py` correction wording to request a fresh, complete
  and concise JSON response.
- Updated `frontend/app.js` with validated execution-mode resolution,
  `/api/tribunal-config` fallback, explicit conflict/unknown handling,
  token visibility rules and submission guards; exposed pure resolution
  helpers for Node-based regression tests.
- Updated/added tests in `tests/test_frontend.py`,
  `tests/test_validation_recovery.py` and
  `tests/test_live_integration_hardening.py`.
- Rewrote `README.md` and updated `AGENTS.md`, `docs/DESIGN.md`,
  `docs/LIVE_EVALUATION.md`, `docs/VERIFICATION.md` and this audit trail.

### Verification

- `.venv/bin/pytest -q`: 230 passed, 2 pre-existing dependency
  deprecation warnings in 10.21s.
- Targeted regression run (`test_validation_recovery.py`,
  `test_live_integration_hardening.py`, `test_frontend.py`,
  `test_openrouter_client.py`): 60 passed, 2 warnings in 3.94s.
- `.venv/bin/python -m compileall -q app tests scripts`: successful, no
  output.
- `node --check frontend/app.js`: successful, no output.
- `git diff --check`: successful, no output.
- No real `.env` values or credentials were accessed, no private assets
  were transmitted, no real provider calls were made, and no commit, push
  or deployment occurred.

### Remaining Limitations

- Task 007 changes are in the working tree and await human review and
  approval to commit.
- The Render service must be redeployed with these changes and both
  Tribunal versions genuinely re-executed by a human; successful deployed
  deliberations remain unverified and are not claimed.
- The earlier deployed failed runs did not record exact finish reasons;
  token-limit truncation remains suspected rather than confirmed for
  those runs.
- Manual browser visual verification remains pending; automated frontend
  regressions cover mode resolution and source-level guards using Node.
- Structural validation still does not guarantee semantic factual
  grounding or philosophical reasoning quality.

## Task 008 — Final evaluation and submission documentation (2026-12-29)

### Intent

Record the actual human deployed live evaluations of both Tribunal
versions from 29 December 2026 and finalize submission documentation.
This was strictly a documentation-only task; no application code, tests,
model assignments, configuration or assets were modified.

### Independent Task 007 verification

Independent verification of Task 007 reported:

- 230 automated tests passed, with two pre-existing dependency warnings.
- Python compilation passed.
- JavaScript syntax validation passed.
- Asset validation passed.
- No credentials or private course assets were exposed, and no real
  provider calls, commit, push or deployment occurred during that
  verification.

### Human deployed verification

A human redeployed the Task 007 changes to Render and executed genuine
live deliberations for both Tribunal versions on
`https://tribunal-a6sz.onrender.com`.

- Version 1, run `25618b0e-9ee9-437c-b77c-3ba30b2fe2ea`: completed, live,
  4/4 validated advocates, 3/3 validated judges, 1 actual distinct model,
  0 model mismatches, all participants using
  `deepseek/deepseek-v4.1-flash`. Judge C recovered after one bounded
  same-model correction. Verdicts: Judge A NOT JUSTIFIED, Judge B
  JUSTIFIED, Judge C NOT JUSTIFIED.
- Version 2, run `7b590b41-7f48-45db-826d-a822853b6ab6`: completed, live,
  4/4 validated advocates, 3/3 validated judges, 7 actual distinct
  models, 0 model mismatches. Grey Worm recovered after one correction;
  Judge A and Judge C each recovered after two corrections. Verdicts:
  Judge A NOT JUSTIFIED, Judge B JUSTIFIED, Judge C NOT JUSTIFIED.
- Version 2 incomplete run, run
  `87a1c0e7-b693-4705-a952-8906a8012a7d`: incomplete, live, 4/4
  validated advocates, 2/3 validated judges, 7 actual distinct models, 0
  model mismatches. Grey Worm recovered after two corrections; Judge A
  exhausted two corrections and failed with `invalid_output` due to
  incorrect string field types for `main_principle`, `reasons` and
  `doubt`. Valid outputs were preserved and no verdict was fabricated or
  aggregated.

All final finish reasons in these runs were `stop`, and there were no
missing participant-level aggregate metrics. Detailed metrics, assignments
and comparative findings are recorded in `docs/LIVE_EVALUATION.md`.

Earlier deployed failures (`c052a761-800a-4582-bc2e-7b22c672effb` and
`d400e103-4942-4f96-95f1-544eef9d4419`) and earlier local failures remain
preserved and were not replaced by later successful runs.

### Actions

- Updated `README.md` with the concise successful deployed comparison,
  retained local evaluation summary, live access token explanation and
  honest limitations.
- Updated `docs/LIVE_EVALUATION.md` with all three recent deployed runs,
  comparative findings, reliability analysis, semantic limitations and
  preserved historical results.
- Updated `docs/VERIFICATION.md` with independent Task 007 verification
  and actual human deployed verification.
- Updated `AGENTS.md` current project status and Task 008 record while
  preserving workflow invariants.
- Appended this Task 008 audit history entry.

### Verification and remaining limitations

- `git diff --check` passed.
- Changed files are documentation-only: `README.md`, `AGENTS.md`,
  `docs/LIVE_EVALUATION.md`, `docs/VERIFICATION.md` and
  `docs/AUDIT_TRAIL.md`.
- No live provider calls, credentials exposure, private asset
  transmission, commit, push or deployment occurred during Task 008.
- Same-model correction recovery was demonstrated in deployed runs, but
  final `finish_reason=stop` does not establish the original reason for
  each correction; live token-limit truncation recovery was not
  specifically demonstrated without per-attempt evidence.
- Structural validation still does not establish factual correctness or
  philosophical quality. Observed semantic limitations include
  unsupported claims that Daenerys was unarmed (not established by F-06
  alone), overconfident predictions, insufficiently supported feasibility
  judgments and an ambiguously phrased judge doubt.
- Render free hosting retains cold-start and ephemeral-storage
  limitations, and the documented evaluations are a limited sample that
  does not guarantee future run success.
- No browser-extension tests were performed or claimed.
