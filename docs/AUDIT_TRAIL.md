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
