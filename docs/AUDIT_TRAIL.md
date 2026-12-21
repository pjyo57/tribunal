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
