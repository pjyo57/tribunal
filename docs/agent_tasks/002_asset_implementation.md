# Agent Task 002 — Structured Case Assets

## Intent

Convert the official case materials into structured,
reusable and verifiable assets.

## Context

Read:

- AGENTS.md
- SPECIFICATION.md
- docs/AUDIT_TRAIL.md
- docs/agent_tasks/001_asset_preparation.md
- assets/source/case_asset_pack.txt
- assets/source/session4.txt

## Approved Decisions

- Use the official question wording.
- Use JSON for structured assets.
- Preserve the official case ID and version.
- Add stable fact IDs without inventing facts.
- Preserve all six open questions.
- Preserve the note to judges and evidence rules.
- Preserve all four complete advocate profiles.
- Preserve all three complete judge profiles.
- Include the three books and their takeaways for each judge.
- Keep internal field names consistent.
- Preserve the official evidence exception as documentation,
  but do not implement an override mechanism.
- Use Pydantic v2 as the eventual schema source of truth.
- Do not maintain duplicate handwritten JSON schemas.

## Implementation Scope

1. Update SPECIFICATION.md to resolve the identified
   source-related discrepancies.

2. Create structured JSON assets under:

   assets/private/cases/trb-js-001/charge_sheet.json
   assets/private/advocates/trb-js-001/
   assets/private/judges/trb-js-001/

3. Create exactly four advocate profiles and exactly
   three judge profiles.

4. Create separate advocate and judge output-format
   instructions under assets/private/formats/.

5. Create a standard-library Python validation script
   under scripts/validate_assets.py.

6. Validate asset completeness, JSON syntax, agent counts,
   side distribution, book counts, fact ID uniqueness
   and allowed verdicts.

7. Compare the generated assets against the official
   local source materials.

8. Document the asset structure and verification commands.

## Constraints

- Do not invent facts or philosophical principles.
- Do not add extra advocates or judges.
- Do not implement application code yet.
- Do not install dependencies.
- Do not access unrelated directories.
- Do not expose credentials.
- Do not commit or push changes.
- Do not claim semantic grounding has been verified merely
  because evidence IDs are structurally valid.
- Advocate arguments must reference charge-sheet facts.
- Original and derived course content must remain ignored
  by Git until redistribution permission is confirmed.

## Expected Output

- Files created or modified.
- Specification corrections.
- Validation commands executed.
- Actual validation results.
- Source fidelity findings.
- Remaining limitations.

Stop after asset preparation and verification.
Wait for human review before application implementation.
