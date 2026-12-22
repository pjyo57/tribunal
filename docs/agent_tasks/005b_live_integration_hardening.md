# Task 005B — Live Integration Hardening

## Objective

Resolve independent review findings from Task 005 before
genuine live execution and public deployment.

Preserve the existing architecture, frontend design,
seven-agent workflow, independent judge contexts,
immutable charge-sheet snapshots and evidence traceability.

## Baseline

- 113 independently verified passing tests.
- Successful seven-agent mock browser execution.
- 211 source-fidelity checks passed.
- OpenRouter connectivity remains unverified due to HTTP 429.

## Required corrections

### 1. Provider endpoint security

- Restrict real OpenRouter requests to the official HTTPS
  endpoint https://openrouter.ai/api/v1.
- Reject arbitrary hosts, insecure HTTP, credentials in URLs,
  unexpected ports, query strings and fragments.
- Apply validation consistently to every construction path.
- Do not follow redirects to untrusted destinations.
- Do not expose credentials in exceptions, logs or metadata.
- Preserve synthetic HTTPX MockTransport testing.

### 2. Run-scoped observability

- Associate every observation with its specific run and agent.
- Prevent concurrent deliberations from overwriting metadata.
- Pending agents must never inherit earlier run observations.
- Avoid unbounded accumulation of observations in memory.
- Preserve compatibility with existing SQLite records.
- Add overlapping-run regression tests.

### 3. Hard execution deadlines

- Enforce a genuine end-to-end deliberation deadline.
- Include semaphore waiting, provider requests and retry delays.
- Bound individual HTTP calls by their remaining time budget.
- Preserve completed agent outputs when a deadline expires.
- Persist explicit timeout/failure states.
- Never start judges if any advocate fails validation.
- Never manufacture a verdict for a failed judge.
- Document deadline semantics clearly.

### 4. Provider response validation

- Reject every non-success HTTP status.
- Retry only documented transient failures.
- Reject provider error payloads and truncated completions.
- Validate finish_reason and reject incomplete outputs.
- Preserve unknown actual-model metadata as null.
- Reject malformed, negative or non-finite usage metrics,
  representing unavailable metrics as unknown.
- Preserve strict schema and fact-reference validation.

### 5. Configuration correctness

- Use one consistent resolved configuration throughout.
- Respect configured asset and database paths.
- Preserve explicit constructor and environment overrides.
- Reject NaN, infinity and invalid numeric settings.
- Require positive concurrency and bounded retry counts.
- Avoid exposing raw invalid configuration values in errors.
- Ensure explicit live mode cannot bypass endpoint validation.

### 6. Resource and deployment protection

- Add a configurable maximum completion-token limit.
- Bound incoming request and charge-sheet sizes.
- Bound simultaneous deliberations and queued work.
- Add configurable server-side protection for live execution,
  such as an access gate and request-rate limits.
- Keep secrets out of frontend JavaScript and responses.
- Ensure public live execution is not unrestricted by default.
- Document limitations of single-process rate limiting.
- Do not silently switch models or enable paid fallbacks.

### 7. Regression verification

Add tests covering all corrections, including:
- Malicious and malformed provider URLs.
- Unexpected HTTP statuses.
- Truncated completions.
- Missing actual-model metadata.
- Invalid usage metrics.
- Concurrent run isolation.
- Stale observation prevention.
- Hard deadlines during queueing, requests and retries.
- Configured asset paths and configuration precedence.
- Invalid numeric settings.
- Output-token limits.
- Request-size and live-execution protections.
- Existing seven-agent workflow and failure semantics.

Run the complete test suite and all existing validation
commands. Preserve existing tests unless a documented
contract correction requires updating their expectations.

## Restrictions

- Do not read or display the actual .env file.
- Do not access real API credentials.
- Do not make external API requests.
- Use synthetic credentials and simulated HTTP responses.
- Do not expose or transmit private course assets.
- Do not commit or push changes.
- Do not deploy the application.
- Do not claim genuine live execution.

## Documentation

Update AGENTS.md, README.md, docs/DESIGN.md,
docs/VERIFICATION.md, docs/AUDIT_TRAIL.md and .env.example
as appropriate.

Report implementation decisions, actual test results,
remaining limitations and independent verification commands.
