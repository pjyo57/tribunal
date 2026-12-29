# Tribunal — Genuine Live Evaluation

Date: 29 December 2026

## Evaluation setup

Both versions were evaluated using the same implementation,
charge sheet, participant profiles, prompts, validators,
execution sequence and bounded validation recovery policy.

Version 1 uses DeepSeek V4.1 Flash for all seven participants.

Version 2 uses seven distinct models:
- Jon Snow: deepseek/deepseek-v4.1-flash
- Tyrion: qwen/qwen3.7-flash
- Daenerys: google/gemma-4-31b-it
- Grey Worm: nvidia/nemotron-3.5-lightning
- Judge A: openai/gpt-oss-20b
- Judge B: mistralai/mistral-small-3.2-24b-instruct
- Judge C: z-ai/glm-5.3-flash

## Verified run records

Version 1:
7f4f5f0e-c41b-46b2-a3a5-86186d2bd0a6

Version 2:
7986a535-a6df-4df6-a7d3-f9c1a6b6ec93

Both runs completed with four validated advocates
and three validated independent judges.

## Results

| Metric | Version 1 | Version 2 |
|---|---:|---:|
| Actual distinct models | 1 | 7 |
| Validated participants | 7/7 | 7/7 |
| API attempts | 7 | 9 |
| Validation corrections | 0 | 2 |
| First-attempt success | 100% | 71.43% |
| Final participant success | 100% | 100% |
| Input tokens | 30055 | 39876 |
| Output tokens | 34731 | 18927 |
| Total tokens | 64786 | 58803 |
| Duration (seconds) | 152.98 | 138.52 |
| Reported cost (USD) | 0.0252127662 | 0.008428506 |

Duration is calculated from created_at and completed_at.
Individual participant latencies are not summed.

## Independent verdicts

| Judge | Version 1 | Version 2 |
|---|---|---|
| Duty and Right | NOT JUSTIFIED | NOT JUSTIFIED |
| Harm and Liberty | JUSTIFIED | JUSTIFIED |
| Power and Responsibility | JUSTIFIED | JUSTIFIED |

No collective verdict is generated.

## Reliability improvement

Earlier genuine runs encountered incomplete provider responses,
HTTP 429 errors, multi-sentence positions and overlength
closing statements.

These failures motivated configuration adjustments and
bounded same-model validation recovery.

In the successful Version 2 run, Judges A and C each
required one validation correction. Both subsequently
returned valid outputs using their assigned models.

First-attempt participant success was 5/7.
Final participant success was 7/7.

No validator was relaxed and no mock fallback was used.

## Findings

In these observed runs, Version 2 had:
- 66.57% lower reported API cost.
- 9.45% shorter end-to-end duration.
- 9.23% fewer total tokens.

Version 1 required no validation corrections.

The combined reported cost of these two runs was
approximately USD 0.033641.

## Local evaluation limitations

- One successful run per version is insufficient for
  general conclusions about comparative reliability.
- Earlier failed runs and connectivity tests are excluded
  from the successful-run cost comparison.
- Structural validation does not guarantee factual grounding
  or philosophical reasoning quality.
- Provider-reported usage may be incomplete in failed runs.
- Matching verdicts do not imply equivalent reasoning.
- The final moral judgment remains with the human user.

## Earlier deployed runs before Task 007

The application was deployed to Render at
`https://tribunal-a6sz.onrender.com`. Public health, case and
configuration endpoints were verified. Two early deployed runs exposed
provider failures:

- Version 1, run `c052a761-800a-4582-bc2e-7b22c672effb`: four advocates
  and two judges validated. Judge C failed because `finish_reason` was
  not `stop`. Run status: `incomplete`.
- Version 2, run `d400e103-4942-4f96-95f1-544eef9d4419`: three advocates
  validated. Grey Worm failed because `finish_reason` was not `stop`.
  Judges were correctly not convened. Run status: `failed`.

The exact provider finish reasons were not recorded in those deployed
runs, so token-limit truncation remains suspected but not confirmed for
them. These historical failures are preserved and are not replaced by the
later successful deployed runs below.

Task 007 added sanitized `finish_reason` observability, bounded same-model
recovery specifically for `finish_reason=length`, explicit non-retry of
content-filter/safety termination, and a frontend execution-mode fallback
to `/api/tribunal-config` when `/health` is blocked. Model assignments,
validators, independence, authentication, stage barriers and execution
limits were unchanged.

## Successful deployed evaluations (29 December 2026)

After redeployment of Task 007, both Tribunal versions completed genuine
live executions on the same public application:
`https://tribunal-a6sz.onrender.com`.

### Deployed Version 1 — completed

Run ID: `25618b0e-9ee9-437c-b77c-3ba30b2fe2ea`

- Status: completed
- Execution mode: live
- Validated advocates: 4/4
- Validated judges: 3/3
- Actual distinct models: 1
- Model mismatches: 0
- Duration: 179.47 seconds
- API attempts: 8
- Correction attempts: 1
- First-attempt success: 6/7 (85.71%)
- Final participant success: 7/7 (100%)
- Prompt tokens: 35482
- Completion tokens: 37409
- Total tokens: 72891
- Reported cost: USD 0.02869128

All seven participants used `deepseek/deepseek-v4.1-flash`. Judge C
required one correction and recovered successfully. All final finish
reasons were `stop`. There were no missing participant-level aggregate
metrics.

Verdicts:

| Judge | Verdict |
|---|---|
| Duty and Right | NOT JUSTIFIED |
| Harm and Liberty | JUSTIFIED |
| Power and Responsibility | NOT JUSTIFIED |

### Deployed Version 2 — incomplete (historical reliability observation)

Run ID: `87a1c0e7-b693-4705-a952-8906a8012a7d`

- Status: incomplete
- Execution mode: live
- Validated advocates: 4/4
- Validated judges: 2/3
- Actual distinct models: 7
- Model mismatches: 0
- Duration: 163.24 seconds
- API attempts: 11
- Correction attempts: 4
- First-attempt success: 5/7 (71.43%)
- Final participant success: 6/7 (85.71%)
- Prompt tokens: 44751
- Completion tokens: 27198
- Total tokens: 71949
- Reported cost: USD 0.005973712

Grey Worm recovered after two corrections. Judge A exhausted two
corrections and failed with `invalid_output`. The validation failure
involved incorrect string field types for `main_principle`, `reasons` and
`doubt`. All final finish reasons were `stop`. There were no missing
participant-level aggregate metrics.

Judge A: failed, no verdict.
Judge B: JUSTIFIED.
Judge C: JUSTIFIED.

The application correctly preserved the valid outputs and did not
fabricate or aggregate a verdict. This incomplete run is retained as
evidence of failure handling and is excluded from the successful-run
comparison.

### Deployed Version 2 — completed

Run ID: `7b590b41-7f48-45db-826d-a822853b6ab6`

- Status: completed
- Execution mode: live
- Validated advocates: 4/4
- Validated judges: 3/3
- Actual distinct models: 7
- Model mismatches: 0
- Duration: 162.33 seconds
- API attempts: 12
- Correction attempts: 5
- First-attempt success: 4/7 (57.14%)
- Final participant success: 7/7 (100%)
- Prompt tokens: 53255
- Completion tokens: 30519
- Total tokens: 83774
- Reported cost: USD 0.00957373

Verified actual model assignments:

- Jon Snow: `deepseek/deepseek-v4.1-flash`
- Tyrion: `qwen/qwen3.7-flash`
- Daenerys: `google/gemma-4-31b-it`
- Grey Worm: `nvidia/nemotron-3.5-lightning`
- Judge A: `openai/gpt-oss-20b`
- Judge B: `mistralai/mistral-small-3.2-24b-instruct`
- Judge C: `z-ai/glm-5.3-flash`

Grey Worm recovered after one correction. Judge A recovered after two
corrections. Judge C recovered after two corrections. All final finish
reasons were `stop`. There were no missing participant-level aggregate
metrics.

Verdicts:

| Judge | Verdict |
|---|---|
| Duty and Right | NOT JUSTIFIED |
| Harm and Liberty | JUSTIFIED |
| Power and Responsibility | NOT JUSTIFIED |

### Deployed successful-run comparison

| Metric | Version 1 | Version 2 |
|---|---:|---:|
| Actual distinct models | 1 | 7 |
| Validated participants | 7/7 | 7/7 |
| API attempts | 8 | 12 |
| Correction attempts | 1 | 5 |
| First-attempt success | 85.71% | 57.14% |
| Final participant success | 100% | 100% |
| Total tokens | 72891 | 83774 |
| Duration (seconds) | 179.47 | 162.33 |
| Reported cost (USD) | 0.02869128 | 0.00957373 |

Comparing the two successful deployed runs:

- Version 2 had approximately 66.63% lower reported API cost.
- Version 2 had approximately 9.55% shorter duration.
- Version 2 consumed approximately 14.93% more total tokens.
- Version 1 required fewer correction attempts.
- Both achieved 100% final participant validation.
- Both produced the same three independent verdicts.
- Matching verdicts do not imply identical reasoning.

Total reported cost of the three documented deployed runs (one completed
Version 1, one incomplete Version 2 and one completed Version 2) was
USD 0.044238722. This subtotal excludes earlier runs and connectivity
tests.

These observations come from a limited sample and must not be presented
as statistically established general conclusions.

## Reliability and limitations

- All previously documented local and deployed failures are preserved in
  this document and were not replaced by the later successful runs.
- Same-model correction recovery is demonstrated in deployed runs.
  However, final `finish_reason=stop` does not establish the original
  reason for each correction. Live token-limit truncation recovery has not
  been specifically demonstrated without per-attempt evidence.
- Structural validation does not establish factual correctness or
  philosophical quality.
- Examples of semantic limitations observed in successful runs:
  - Claims that Daenerys was unarmed are not established by F-06 alone.
  - Some arguments overstate the certainty of predictions.
  - Some proposed alternatives are treated as feasible or impossible
    without sufficient evidence.
  - Judge A's doubt in the successful Version 2 run is ambiguously phrased
    and does not clearly explain how its verdict would flip.
- Render free hosting remains subject to cold-start delays and ephemeral
  SQLite storage.
