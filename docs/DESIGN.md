# Tribunal — Asset Design

## Purpose

Structured case assets preserve the official course case record,
advocate profiles, judge profiles and required agent output formats
in reusable JSON form.

Original course materials under `assets/source/` and derived course
assets under `assets/private/` are excluded from Git until
redistribution permission is confirmed.

## Directory Structure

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

## Charge Sheet

`charge_sheet.json` preserves the official case ID `TRB-JS-001`,
version `1.0`, source, defendant, deceased, act, official question,
judgment type, agreed factual record, six open questions, note to
judges and evidence rules.

- Each agreed factual record entry has a stable fact ID from `F-01`
  through `F-08`, one per official agreed-fact paragraph. The fact IDs
  add traceability without adding or changing facts.
- Open questions have stable IDs: `urgency`, `necessity`, `authority`,
  `motive`, `proportion` and `responsibility`.
- Allowed verdicts are exactly `JUSTIFIED` and `NOT JUSTIFIED`.
- `not_allowed_as_evidence` records both the exclusion rule and the
  official exercise-leader exception. The field
  `override_mechanism_implemented` is `false`: the exception is
  documentation only and no application override is implemented.

## Advocate Profiles

Each profile preserves the official fields: task, background, values,
key evidence to stress, how to argue, must admit, blind spots, tone
and must not. Each also records `agent_id`, `name`, `side`,
`speaks_for`, `title` and `output_format`.

There are exactly four profiles: two defense (`jon_snow`,
`tyrion_lannister`) and two prosecution (`daenerys_targaryen`,
`grey_worm`).

## Judge Profiles

Each profile preserves the official main focus, three books with their
takeaways, questions this judge must ask, what matters most, limits
and ruling instructions. Each also records `agent_id`, `judge`,
`title`, `based_on` and `output_format`.

There are exactly three profiles: `judge_a` (Kant), `judge_b` (Mill)
and `judge_c` (Arendt), each with exactly three books.

## Output Format Instructions

The files under `assets/private/formats/` describe required agent
output fields and constraints. They are instructions, not duplicate
handwritten JSON schemas. Pydantic v2 models will be the eventual
single source of truth for structured validation.

- Advocate output: `position` (one sentence), `argument` (exactly
  three points, each with charge-sheet `fact_ids`),
  `strongest_point_against` (`point` and `response`), `doubt`, and
  `closing` (maximum 120 words).
- Judge output: `verdict` (`JUSTIFIED` or `NOT JUSTIFIED` only),
  `main_principle`, `reasons` (at least two fact-based reasons),
  `strongest_objection` (`objection` and `response`), and `doubt`.

## Validation

`scripts/validate_assets.py` uses only the Python standard library.
It validates JSON syntax, required fields, asset completeness, agent
counts, side distribution, judge book counts, fact ID uniqueness,
open questions, allowed verdicts and format constraints.

The optional `--check-source` flag compares source-derived strings
against the local official `assets/source/case_asset_pack.txt`.

Structural validation does not prove semantic grounding of future
agent arguments: a valid fact ID reference only proves that the
referenced charge-sheet fact exists.
