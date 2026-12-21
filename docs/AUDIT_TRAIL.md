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
