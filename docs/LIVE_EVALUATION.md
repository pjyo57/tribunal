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

## Limitations

- One successful run per version is insufficient for
  general conclusions about comparative reliability.
- Earlier failed runs and connectivity tests are excluded
  from the successful-run cost comparison.
- Structural validation does not guarantee factual grounding
  or philosophical reasoning quality.
- Provider-reported usage may be incomplete in failed runs.
- Matching verdicts do not imply equivalent reasoning.
- The final moral judgment remains with the human user.

## Deployed evaluation status (29 December 2026)

The application was deployed to Render at
`https://tribunal-a6sz.onrender.com`. Public health, case and
configuration endpoints were verified. Successful live deliberations in
the deployed environment have **not** been verified.

Two deployed runs exposed provider failures:

- Version 1, run `c052a761-800a-4582-bc2e-7b22c672effb`: four advocates
  and two judges validated. Judge C failed because `finish_reason` was
  not `stop`. Run status: `incomplete`.
- Version 2, run `d400e103-4942-4f96-95f1-544eef9d4419`: three advocates
  validated. Grey Worm failed because `finish_reason` was not `stop`.
  Judges were correctly not convened. Run status: `failed`.

The exact provider finish reasons were not recorded in those deployed
runs, so token-limit truncation is suspected but not confirmed.

Task 007 adds sanitized `finish_reason` observability, bounded same-model
recovery specifically for `finish_reason=length`, explicit non-retry of
content-filter/safety termination, and a frontend execution-mode fallback
to `/api/tribunal-config` when `/health` is blocked. Model assignments,
validators, independence, authentication, stage barriers and execution
limits are unchanged. The deployed service must be redeployed and both
versions genuinely re-executed by a human before claiming successful
deployed deliberations.
