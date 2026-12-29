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

Pending:

- Human review of Task 005B, Task 005C and Task 005D
  working-tree changes and approval to commit.
- Manual browser verification of visual layout and
  interactive states (browser automation unavailable in
  this environment; checklist is in `docs/VERIFICATION.md`).
- Genuine live model execution with real OpenRouter
  credentials; remains unverified. Observed live validation
  failures motivated Task 005D, but genuine live re-execution
  after recovery changes remains pending independent human
  verification.
- Deployment.

## Current Development Goal

Review and verify Task 005D bounded same-model validation
recovery together with the previously completed Task 005B/
005C live hardening and both Tribunal versions, documentation,
and tests before deployment. Genuine live model execution
remains pending independent human verification.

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
