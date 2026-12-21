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

Pending:

- Human review of Task 004 working-tree changes and
  approval to commit.
- Manual browser verification of visual layout and
  interactive states (browser automation unavailable in
  this environment; checklist is in `docs/VERIFICATION.md`).
- Runtime live LLM configuration and OpenRouter integration.
- Deployment.

## Current Development Goal

Review and verify the mock-mode Task 004 frontend and backend
hardening before introducing live model calls or deployment.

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

Mock mode is the only supported execution mode. Live LLM
integration, deployment, Git commit and push remain outside
the current task scope. Browser automation was unavailable;
no browser visual verification is claimed. Tests use
independent synthetic assets and mocked model responses.
Manual browser verification steps and remaining limitations
are documented in `docs/VERIFICATION.md`.
