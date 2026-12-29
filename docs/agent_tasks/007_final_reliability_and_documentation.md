# Task 007 — Final deployment reliability and documentation

## Baseline

Commit: 0d4f0fe
Automated tests: 222 passed.
Public deployment:
https://tribunal-a6sz.onrender.com

Both Tribunal versions completed genuine local live
evaluations documented in docs/LIVE_EVALUATION.md.

Render deployment succeeded on 29 December 2026.
Public health, case and configuration endpoints were verified.

## Observed deployment issues

1. A browser blocked GET /health with ERR_BLOCKED_BY_CLIENT.
   The frontend still loaded cases and version configuration,
   but execution mode remained unknown and the live access
   token field stayed hidden.

2. Deployed Version 1:
   Run c052a761-800a-4582-bc2e-7b22c672effb.
   Four advocates and two judges validated.
   Judge C failed because finish_reason was not stop.
   Run status: incomplete.

3. Deployed Version 2:
   Run d400e103-4942-4f96-95f1-544eef9d4419.
   Three advocates validated.
   Grey Worm failed because finish_reason was not stop.
   Judges were correctly not convened.
   Run status: failed.

The exact provider finish reasons were not recorded.
Token-limit truncation is suspected but not confirmed.

## Required frontend correction

- Use the validated execution_mode from /api/tribunal-config
  when /health is unavailable.
- Accept only supported execution modes.
- Handle conflicting or unknown modes explicitly and safely.
- Ensure the live token field appears in live mode.
- Hide the token field in mock or unknown mode.
- Prevent run submission when execution mode is unknown.
- Preserve backend token authentication.
- Add regression tests for blocked health requests,
  valid fallback, conflicting modes and unknown modes.

## Required provider reliability correction

- Record sanitized provider finish_reason in observability.
- Distinguish token-limit truncation from other incomplete
  provider responses.
- Allow bounded same-model recovery for finish_reason=length.
- Reuse the existing maximum of two correction attempts.
- Request a fresh, complete and concise JSON response.
- Do not accept truncated content or concatenate fragments.
- Do not retry content-filter or safety-related termination
  as a validation correction.
- Preserve available usage and cost metadata for failed
  attempts without inventing missing values.
- Preserve the shared deadline, concurrency and retry limits.
- Never substitute models or fall back to mock.
- Preserve strict validation and participant independence.
- Preserve the advocate-before-judge stage barrier.
- Add synthetic regression tests covering these behaviours.

## Documentation

Reorganize README.md into a concise final project README.

Include:
- Public deployed application URL near the top.
- Project objective and course context.
- Both Tribunal versions.
- Architecture and independent seven-agent workflow.
- Key features and reliability safeguards.
- Actual local live evaluation comparison.
- Honest deployed evaluation status.
- Live access token instructions without secret values.
- Local setup, testing and deployment instructions.
- Free hosting and semantic validation limitations.
- Links to SPECIFICATION.md, AGENTS.md, DESIGN.md,
  AUDIT_TRAIL.md, VERIFICATION.md and LIVE_EVALUATION.md.

Remove outdated simulated-only and mock-only descriptions.
Preserve detailed development history in the audit trail.
Do not claim successful deployed deliberations yet.

Update AGENTS.md and relevant verification, evaluation,
design and audit documents.

## Constraints

Do not change the seven verified model assignments.
Do not weaken output validation or authentication.
Do not access actual .env values or credentials.
Do not transmit private assets or make real provider calls.
Do not commit, push or deploy.
Use synthetic assets and simulated provider responses.

## Verification

Run the complete automated test suite.
Run Python compilation and JavaScript syntax checks.
Run git diff --check.
Report changed files, tests and remaining limitations.
