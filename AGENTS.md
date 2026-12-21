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
- Task 003 mock-mode FastAPI backend implemented and locally
  verified: strict Pydantic v2 models, configurable asset loader,
  independent prompts, deterministic mock LLM client, asynchronous
  seven-agent orchestration, SQLite persistence, API endpoints and
  automated tests.

Pending:

- Human review of Task 003 and approval to commit.
- Runtime live LLM configuration and OpenRouter integration.
- Frontend development.
- Deployment.

## Current Development Goal

Review and verify the mock-mode Task 003 backend before
introducing live model calls or frontend work.

## Task 003 — Backend Implementation

The structured assets from Task 002 have been independently
verified and approved.

The active implementation instructions are in:

docs/agent_tasks/003_backend_implementation.md

Task 003 implementation is complete in the working tree and awaits
human review. Mock mode requires no API credentials and makes no live
model calls. Live model integration, frontend development, deployment
and Git commit/push are outside the current task scope.

## Task 004 — Frontend and Backend Hardening

Task 003 has been independently verified and committed.

Verified baseline: 726fe55.

Independent verification:
- 52 automated tests passed.
- Complete mock seven-agent workflow succeeded.
- Run persistence and retrieval succeeded.

The active implementation instructions are:

docs/agent_tasks/004_frontend_and_hardening.md

Prioritize a functional, accessible frontend and
targeted backend corrections.

Preserve all existing workflow invariants.

Live LLM integration and deployment remain outside
the current task scope.
