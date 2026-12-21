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
