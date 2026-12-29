# Task 006 — Public deployment preparation

## Baseline

Both Tribunal versions have completed genuine live execution.
179 automated tests passed.
Evaluation results are documented in docs/LIVE_EVALUATION.md.

## Objective

Prepare the existing FastAPI application for deployment
as a single Render web service.

## Requirements

1. Preserve both Tribunal versions and existing workflows.

2. Add Render-compatible deployment configuration:
   - Python runtime.
   - Install requirements.txt.
   - Bind Uvicorn to 0.0.0.0 and PORT.
   - Single worker.
   - Health check endpoint /health.
   - Free instance configuration.

3. Implement secure startup provisioning of private JSON
   assets from a Render secret file containing a
   base64-encoded ZIP archive.

4. Validate archive paths, file types, size limits and
   required assets before extraction.
   Reject path traversal and unsafe archive entries.

5. Never commit private assets, original course documents,
   API credentials, access tokens or local databases.

6. Preserve the existing live access token protection,
   model assignments, execution limits and failure handling.

7. Document exact Render setup instructions, including
   secret configuration and private asset provisioning.

8. Document free hosting limitations:
   - Cold starts.
   - Ephemeral SQLite history.
   - Provider availability and rate limits.

9. Add deployment provisioning regression tests using
   synthetic assets only.

10. Update README.md, AGENTS.md, DESIGN.md,
    VERIFICATION.md and AUDIT_TRAIL.md.

Do not access the real .env or API credentials.
Do not upload private assets.
Do not make genuine external API calls.
Do not deploy, commit or push.
Do not modify the core deliberation workflow.
