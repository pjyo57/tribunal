# Task 008 — Final Evaluation and Submission Documentation

## Objective

Record the actual successful deployed live evaluations of both Tribunal
versions on 29 December 2026 and finalize submission documentation.

This is a documentation-only task.

## Public deployment

Repository:
https://github.com/pjyo57/tribunal

Application:
https://tribunal-a6sz.onrender.com

Both versions have successfully completed genuine live executions
on the same deployed application.

## Successful deployed Version 1

Run ID: 25618b0e-9ee9-437c-b77c-3ba30b2fe2ea

Status: completed
Execution mode: live
Validated advocates: 4/4
Validated judges: 3/3
Actual distinct models: 1
Model mismatches: 0
Duration: 179.47 seconds
API attempts: 8
Correction attempts: 1
First-attempt success: 6/7 (85.71%)
Final participant success: 7/7 (100%)
Prompt tokens: 35482
Completion tokens: 37409
Total tokens: 72891
Reported cost: USD 0.02869128

All seven participants used deepseek/deepseek-v4.1-flash.
Judge C required one correction and recovered successfully.
All final finish reasons were stop.
No missing participant-level aggregate metrics.

Verdicts:
Judge A: NOT JUSTIFIED
Judge B: JUSTIFIED
Judge C: NOT JUSTIFIED

## Incomplete deployed Version 2

Run ID: 87a1c0e7-b693-4705-a952-8906a8012a7d

Status: incomplete
Execution mode: live
Validated advocates: 4/4
Validated judges: 2/3
Actual distinct models: 7
Model mismatches: 0
Duration: 163.24 seconds
API attempts: 11
Correction attempts: 4
First-attempt success: 5/7 (71.43%)
Final participant success: 6/7 (85.71%)
Prompt tokens: 44751
Completion tokens: 27198
Total tokens: 71949
Reported cost: USD 0.005973712

Grey Worm recovered after two corrections.
Judge A exhausted two corrections and failed with invalid_output.

The validation failure involved incorrect string field types
for main_principle, reasons and doubt.

All final finish reasons were stop.
No missing participant-level aggregate metrics.

Judge A: failed, no verdict
Judge B: JUSTIFIED
Judge C: JUSTIFIED

The application correctly preserved valid outputs and did not
fabricate or aggregate a verdict.

## Successful deployed Version 2

Run ID: 7b590b41-7f48-45db-826d-a822853b6ab6

Status: completed
Execution mode: live
Validated advocates: 4/4
Validated judges: 3/3
Actual distinct models: 7
Model mismatches: 0
Duration: 162.33 seconds
API attempts: 12
Correction attempts: 5
First-attempt success: 4/7 (57.14%)
Final participant success: 7/7 (100%)
Prompt tokens: 53255
Completion tokens: 30519
Total tokens: 83774
Reported cost: USD 0.00957373

Verified actual model assignments:

Jon Snow: deepseek/deepseek-v4.1-flash
Tyrion: qwen/qwen3.7-flash
Daenerys: google/gemma-4-31b-it
Grey Worm: nvidia/nemotron-3.5-lightning
Judge A: openai/gpt-oss-20b
Judge B: mistralai/mistral-small-3.2-24b-instruct
Judge C: z-ai/glm-5.3-flash

Grey Worm recovered after one correction.
Judge A recovered after two corrections.
Judge C recovered after two corrections.

All final finish reasons were stop.
No missing participant-level aggregate metrics.

Verdicts:
Judge A: NOT JUSTIFIED
Judge B: JUSTIFIED
Judge C: NOT JUSTIFIED

## Comparative findings

Comparing the two successful deployed runs:

- Version 2 had approximately 66.63% lower reported API cost.
- Version 2 had approximately 9.55% shorter duration.
- Version 2 consumed approximately 14.93% more total tokens.
- Version 1 required fewer correction attempts.
- Both achieved 100% final participant validation.
- Both produced the same three independent verdicts.
- Matching verdicts do not imply identical reasoning.

Total reported cost of the three documented deployed runs:
USD 0.044238722.

This subtotal excludes earlier runs and connectivity tests.

These observations are from a limited sample and must not be
presented as statistically established general conclusions.

## Reliability and limitations

Preserve all previously documented local and deployed failures.
Do not replace historical evaluation results.

Same-model correction recovery is demonstrated in deployed runs.
However, final finish_reason=stop does not establish the original
reason for each correction. Do not claim that live truncation
recovery was specifically demonstrated without per-attempt evidence.

Structural validation does not establish factual correctness or
philosophical quality.

Examples of semantic limitations observed in successful runs:
- Claims that Daenerys was unarmed are not established by F-06 alone.
- Some arguments overstate the certainty of predictions.
- Some proposed alternatives are treated as feasible or impossible
  without sufficient evidence.
- Judge A's doubt in the successful Version 2 run is ambiguously
  phrased and does not clearly explain how its verdict would flip.

Retain free-hosting cold-start and ephemeral-storage limitations.

## Required documentation updates

1. README.md
   - Replace stale pending-deployment-verification statements.
   - Present concise successful deployed comparison.
   - Retain a concise local evaluation summary.
   - Keep deployment URL prominent.
   - Explain that live access requires an evaluator token supplied
     privately by the project owner.
   - Preserve honest limitations.

2. docs/LIVE_EVALUATION.md
   - Add all three recent deployed runs and their metrics.
   - Preserve earlier local and deployed results.
   - Include reliability and comparative analysis.

3. docs/VERIFICATION.md
   - Record actual human deployed verification.
   - Record independent Task 007 results: 230 tests passed,
     two pre-existing dependency warnings, Python compilation,
     JavaScript syntax and asset validation.
   - Do not claim unperformed browser-extension tests.

4. docs/AUDIT_TRAIL.md
   - Append the human verification and final evaluation history.
   - Preserve all earlier entries.

5. AGENTS.md
   - Update current project status.
   - Record successful deployment verification of both versions.
   - Preserve project invariants.

## Constraints

- Documentation changes only.
- Do not modify application code, tests, assets or configuration.
- Do not change model assignments.
- Do not weaken validation.
- Do not perform live provider calls.
- Do not expose credentials or private course assets.
- Do not commit, push or deploy.
- Do not claim that all future runs will succeed.
- Do not invent verification results.
- Run git diff --check.
- Report changed files and remaining limitations.
