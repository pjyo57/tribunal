# Task 005 - Live LLM Integration

## Objective

Extend the verified mock-mode Tribunal application
with genuine OpenRouter LLM execution while preserving
the existing seven-agent architecture and all safeguards.

## Baseline

Commit: 7841866
Automated tests: 81 passing.
Private asset source-fidelity checks: 211 passing.
Frontend and desktop browser verification completed.
Charge-sheet editing/reset and mobile layout checks
were subsequently confirmed by the developer.

## Observed external dependency

The developer configured an OpenRouter API key in
the ignored local .env file.

Synthetic connectivity tests returned HTTP 429 for:

- z-ai/glm-5.3:free
- prime-intellect/intellect-4:free

The second response reported "Provider returned error"
with Retry-After: 1.

The cause has not been conclusively established.
Live connectivity remains unverified.

## Functional requirements

1. Implement an asynchronous OpenRouter client using
   the existing provider abstraction and HTTPX.

2. Support mock and openrouter execution modes.
   Mock must remain the default.

3. Load configuration from environment variables and
   the ignored local .env file. Explicit environment
   variables must take precedence.

4. Require a valid API key and model configuration
   when OpenRouter mode is selected.

5. Use separate chat completion requests for each
   advocate and judge.

6. Preserve advocate independence, the four-advocate
   validation barrier, judge independence and the
   immutable submitted charge-sheet snapshot.

7. Request structured JSON output. Validate responses
   using the existing Pydantic schemas and validators.

8. Never silently substitute mock results for failed
   live requests.

9. Preserve separate judge verdicts. Never aggregate,
   vote, rank or merge them.

## Reliability requirements

- Configurable request timeout.
- Configurable concurrency, defaulting to one live
  request at a time.
- Bounded retries, default maximum two retries.
- Exponential backoff with jitter.
- Respect Retry-After within a documented bounded
  retry and total execution time budget.
- Retry temporary rate limits, network failures and
  appropriate transient server errors.
- Do not repeatedly retry authentication failures
  or invalid configuration.
- Handle empty responses, malformed JSON, invalid
  schemas, truncated output and unknown fact IDs.
- Ensure partial failures remain visible and persisted.
- Prevent judges from running when any advocate fails.
- Preserve successful independent judge results
  when another judge fails.
- No automatic model switching or paid fallback.

## Observability requirements

Capture where available:

- Requested model.
- Actual returned model.
- Execution mode.
- Request attempts.
- Latency.
- Prompt and completion token usage.
- Total token usage.
- Provider-reported cost, if available.
- Sanitized failure category.

Missing provider metrics must remain unknown,
not fabricated as zero.

Maintain backward compatibility with existing
mock-mode records.

## Security and privacy requirements

- Never read, print or expose the developer's actual
  .env file or API key during agent execution.
- Never place credentials in prompts, logs, database
  records, frontend responses or tracked files.
- Do not make real external API requests in this task.
- Do not transmit private course assets externally.
- Preserve the separation between trusted instructions
  and untrusted charge-sheet/advocate content.
- Preserve existing evidence and hindsight boundaries.
- Use safe, sanitized provider error messages.
- Keep original and derived private assets untracked.
- Do not introduce unrestricted provider URLs.
- Document remaining prompt-injection and semantic
  grounding limitations.

## Frontend requirements

- Clearly distinguish mock and genuine OpenRouter runs.
- Display the configured model and actual returned
  model where available.
- Display real execution status and sanitized errors.
- Do not show fabricated progress.
- Preserve evidence traceability and run history.
- Preserve independent judge panels.
- Remove redundant open-question identifiers.
- Preserve the accepted visual design and responsive
  layout. Avoid unnecessary redesign.

## Automated verification

Use HTTPX MockTransport or equivalent deterministic
HTTP simulation. No actual API calls or credentials.

Add tests covering:

- Successful seven-agent OpenRouter execution.
- Correct request structure and authorization handling
  using synthetic credentials.
- Configuration precedence and missing configuration.
- JSON parsing and schema validation.
- Unknown fact references.
- Rate-limit recovery and retry exhaustion.
- Retry-After handling and bounded delays.
- Timeout and network failure handling.
- Authentication failures without repeated retries.
- Transient provider failures.
- Missing or malformed usage metadata.
- Credential redaction.
- Concurrency limits.
- Advocate failure preventing judge execution.
- Partial judge failures.
- Agent context independence.
- No silent fallback to mock.
- Existing database record compatibility.
- Frontend live/mock mode and failure rendering.

All existing tests must continue passing.

## Documentation requirements

Update:

- AGENTS.md
- README.md
- docs/DESIGN.md
- docs/VERIFICATION.md
- docs/AUDIT_TRAIL.md
- .env.example

Document configuration, reliability decisions,
test evidence, known limitations and the distinction
between simulated provider testing and genuine live
model execution.

## Definition of done

- OpenRouter client implemented.
- Mock and live modes supported.
- All existing and new automated tests pass.
- No credentials or private assets exposed.
- No real API calls made by the coding agent.
- Documentation and audit trail updated.
- Genuine live execution explicitly marked pending
  independent human verification.
- No Git commit or push performed by the coding agent.

Public deployment is outside Task 005.
