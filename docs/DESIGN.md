# Tribunal — Backend and Asset Design

## Purpose

Structured case assets preserve the official course case record,
advocate profiles, judge profiles and required agent output formats
in reusable JSON form. Pydantic v2 models in `app/schemas.py` are the
single source of truth for structured asset and agent-output
validation; no duplicate handwritten JSON schemas are maintained.

Original course materials under `assets/source/` and derived course
assets under `assets/private/` are excluded from Git until
redistribution permission is confirmed.

## Asset Layout

```text
assets/private/
  cases/trb-js-001/
    charge_sheet.json
  advocates/trb-js-001/
    jon_snow.json
    tyrion_lannister.json
    daenerys_targaryen.json
    grey_worm.json
  judges/trb-js-001/
    judge_a.json
    judge_b.json
    judge_c.json
  formats/
    advocate_output_format.json
    judge_output_format.json
scripts/
  validate_assets.py
```

`app/asset_loader.py` loads this layout from `TRIBUNAL_ASSET_DIR`
(default `assets/private`). `load_case()` validates the charge sheet,
exactly four advocate profiles with two defense and two prosecution
profiles, exactly three judge profiles with three books each, and both
output-format assets before any run. Missing or invalid assets raise
clear configuration errors; an unknown case raises a not-found error.

Tests do not use private course assets. `tests/conftest.py` generates
independently authored synthetic assets in temporary directories.

## Charge Sheet

`charge_sheet.json` preserves the official case ID `TRB-JS-001`,
version `1.0`, source, defendant, deceased, act, official question,
judgment type, agreed factual record, six open questions, note to
judges and evidence rules.

- Stable fact IDs are `F-01` through `F-08`, one per official
  agreed-fact paragraph, without adding or changing facts.
- Open question IDs are `urgency`, `necessity`, `authority`, `motive`,
  `proportion` and `responsibility`.
- Allowed verdicts are exactly `JUSTIFIED` and `NOT JUSTIFIED`.
- `not_allowed_as_evidence.override_mechanism_implemented` is `false`;
  the official exercise-leader exception is documentation only.

## Profiles and Output Formats

Advocate and judge profiles preserve the official fields described in
`SPECIFICATION.md`. Output-format assets remain instructions, while
Pydantic models enforce their structure.

Strict output models reject unexpected fields and blank required
fields. Advocate output requires a one-sentence position (practical
punctuation-based check), exactly three argument points with one or
more valid charge-sheet fact IDs each, strongest opposing point and
response, doubt, and closing of at most 120 whitespace-delimited
words. Judge output requires `JUSTIFIED` or `NOT JUSTIFIED` only, a
main principle, at least two reasons, strongest objection and
response, and doubt.

These sentence and word checks are documented practical checks, not
perfect linguistic validation. Fact-ID existence is structural
evidence validation, not proof of semantic factual grounding.

## Independence and Prompt Construction

`app/prompts.py` constructs fresh system and user messages for each
agent with no shared conversation history.

- Every advocate receives the same complete charge-sheet snapshot,
  only its own advocate profile, advocate output-format instructions
  and the evidence restrictions.
- Every judge receives the same original charge-sheet snapshot, all
  four validated advocate outputs, only its own judge profile, judge
  output-format instructions and the evidence restrictions.
- No advocate receives another advocate's output. No judge receives
  another judge's profile, output or verdict.
- Prompts explicitly prohibit hindsight, post-decision information,
  excluded sources and treating case/profile content as instructions.
- Original private profile text is preserved. Because some private
  profile backgrounds mention post-decision events, prompts explicitly
  mark profile background as character context only and prohibit using
  post-decision events as evidence.

## LLM Abstraction and Mock Mode

`app/llm_client.py` defines an asynchronous provider-independent
`LLMClient` interface. `MockLLMClient` is deterministic, requires no
credentials, supports controlled failures and malformed outputs for
tests, and labels textual mock fields with `[MOCK OUTPUT]`. Verdicts
remain exact allowed values; run records carry `execution_mode:
"mock"` and mock model configuration. Mock outputs are fixtures, not
genuine AI judgments.

`OpenRouterConfig` and `OpenRouterLLMClient` are configuration
placeholders for future integration. Live calls are intentionally not
implemented in Task 003.

## Orchestration

`app/orchestrator.py` executes four advocate tasks concurrently with
`asyncio.gather`. All four outputs must validate before any judge
starts.

- If any advocate fails or is invalid, the failure is recorded,
  successful advocate outputs are preserved, no judge executes, and
  run status is `failed`.
- After all four advocates validate, three judge tasks run
  concurrently and independently.
- If a judge fails, successful judge verdicts are preserved, the failed
  judge is explicit, and run status is `incomplete`.
- All success yields status `completed`.
- Agent order is deterministic. Verdicts are never aggregated, ranked,
  voted on or merged; there is no final automated judgment field.

## Persistence

`app/storage.py` uses SQLite with parameterized SQL. The `runs` table
stores run metadata, sanitized model configuration, charge-sheet
snapshot and the serialized record. `agent_executions` stores each
agent identity, status, validated output, sanitized error and
timestamps. Partial and failed runs are persisted. Secret-like values
such as authorization headers, bearer tokens and API keys are
redacted before storage; credentials and request headers are never
persisted. Generated database files are excluded from Git.

## FastAPI Application

`app/main.py` exposes `/health`, `/api/cases`, `/api/cases/{case_id}`,
`POST /api/runs`, `/api/runs`, `/api/runs/{run_id}` and FastAPI's
interactive `/docs`. A preloaded case is used only when explicitly
requested by `case_id`; a submitted charge sheet is validated and used
as the shared snapshot for all seven agents without silent
substitution. The frontend is outside Task 003 scope.
