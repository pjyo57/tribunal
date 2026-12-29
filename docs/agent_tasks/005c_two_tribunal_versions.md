# Task 005C — Two Tribunal Versions and Final Hardening

## Objective

Implement both Tribunal versions required by the instructor.
Both must exist in the same repository and application.

## Baseline

145 independently verified passing tests.
Existing FastAPI backend, frontend, SQLite persistence,
mock execution and OpenRouter integration.

## Official requirements

Version 1:
- The same LLM plays all seven participants.

Version 2:
- Each participant is played by a different LLM.
- Seven distinct LLMs must be used.

Both versions must share identical charge sheets, participant
profiles, prompts, execution sequence and output formats.

## Model configuration

Use server-side configurable model assignments.

Version 1 default:
deepseek/deepseek-v4.1-flash

Version 2 proposed defaults:

jon_snow: deepseek/deepseek-v4.1-flash
tyrion_lannister: qwen/qwen3.7-flash
daenerys_targaryen: google/gemma-4-31b-it
grey_worm: meta-llama/llama-3.1-8b-instruct
judge_a: openai/gpt-oss-20b
judge_b: mistralai/mistral-small-3.2-24b-instruct
judge_c: z-ai/glm-5.3-flash

These models are candidates retrieved from the OpenRouter catalogue.
Actual availability is not yet verified.

Validate that Version 2 has exactly seven distinct model IDs.
Reject incomplete or duplicate assignments.
Do not silently substitute models or fall back to mock.
Do not allow arbitrary client-supplied provider model IDs.

## Backend and orchestration

- Add a validated version field to run creation.
- Preserve backward compatibility with existing run records.
- Resolve and freeze the model assignment at run creation.
- Use one shared orchestrator for both versions.
- Preserve independent advocate contexts.
- Validate all four advocates before starting judges.
- Give each judge the same four arguments and charge sheet.
- Never expose another judge's ruling to a judge.
- Persist requested and provider-reported model IDs per participant.
- Distinguish configured model diversity from verified actual diversity.
- Missing actual model metadata must remain unknown.
- Never aggregate verdicts.

## Frontend

- Add Version 1 and Version 2 selection.
- Display the selected version and model assignments.
- Display requested and actual models in results.
- Preserve the existing visual design and evidence traceability.
- Display the version in run history.
- Clearly distinguish mock from genuine live execution.
- Preserve the live access gate.
- Never embed API credentials or access tokens in frontend source.

## Correct remaining Task 005B findings

1. Replace shared mutable run scope with explicit run-scoped
   observations and cleanup. Test overlapping runs.

2. Establish one hard deadline for the entire deliberation.
   Include semaphore waiting, HTTP calls and retry delays.
   Preserve completed outputs when the deadline expires.

3. Send max_tokens in provider requests.
   Do not compare character length with a token limit.
   Validate reported completion tokens where available.

4. Enforce actual request body size, including requests without
   Content-Length. Bound charge-sheet input sizes.

5. Apply one consistent resolved configuration, including
   configured asset and database paths.

6. Bound simultaneous deliberations and queued work.
   Reject excess requests without starting provider calls.

7. Bound retry configuration and sanitize configuration errors.

## Tests

Add regression tests for:
- Version 1 uses the same requested model in all seven calls.
- Version 2 uses exactly seven distinct requested models.
- Invalid or duplicate model assignments are rejected.
- Both versions preserve the same role prompts and workflow.
- Actual model mismatch and missing metadata are reported.
- Mock results are not represented as genuine model execution.
- Run version and assignments survive persistence and retrieval.
- Existing records remain readable.
- Overlapping runs do not mix observations.
- Hard deadlines preserve partial results.
- Request size and concurrency protections work.
- Existing advocate barrier and judge independence remain intact.

## Restrictions

Do not read the actual .env file or real credentials.
Do not make external API requests.
Do not transmit private course assets.
Use synthetic credentials and simulated provider responses.
Do not commit, push or deploy.
Do not claim genuine live execution.

## Documentation

Update SPECIFICATION.md, AGENTS.md, README.md,
docs/DESIGN.md, docs/VERIFICATION.md, docs/AUDIT_TRAIL.md
and .env.example.

Report implementation decisions, actual test results,
remaining limitations and independent verification commands.
