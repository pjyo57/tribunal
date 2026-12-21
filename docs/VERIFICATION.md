# Tribunal — Verification Log

## Task 002 — Structured Case Assets

Date: 2026-12-21

### Commands and Actual Results

1. Structural and source-fidelity validation:

   Command:

   ```bash
   python3 scripts/validate_assets.py --check-source
   ```

   Actual result:

   ```text
   PASS: Tribunal asset validation succeeded.
     Charge sheet: 8 facts, 6 open questions
     Advocates: 4 profiles (2 defense, 2 prosecution)
     Judges: 3 profiles, books per judge {'judge_a': 3, 'judge_b': 3, 'judge_c': 3}
     Formats: 5 advocate fields, 5 judge fields
     Source fidelity: 211 source-derived strings found verbatim
   ```

2. Structural validation without local source comparison:

   Command:

   ```bash
   python3 scripts/validate_assets.py
   ```

   Actual result:

   ```text
   PASS: Tribunal asset validation succeeded.
     Charge sheet: 8 facts, 6 open questions
     Advocates: 4 profiles (2 defense, 2 prosecution)
     Judges: 3 profiles, books per judge {'judge_a': 3, 'judge_b': 3, 'judge_c': 3}
     Formats: 5 advocate fields, 5 judge fields
   ```

3. Python syntax check for the validation script:

   Command:

   ```bash
   python3 -m py_compile scripts/validate_assets.py
   ```

   Actual result: command exited successfully with no output.

4. Git exclusion check for original and derived course materials:

   Command:

   ```bash
   git check-ignore -v \
     assets/source/case_asset_pack.txt \
     assets/source/session4.txt \
     assets/private/cases/trb-js-001/charge_sheet.json \
     assets/private/advocates/trb-js-001/jon_snow.json \
     assets/private/advocates/trb-js-001/tyrion_lannister.json \
     assets/private/advocates/trb-js-001/daenerys_targaryen.json \
     assets/private/advocates/trb-js-001/grey_worm.json \
     assets/private/judges/trb-js-001/judge_a.json \
     assets/private/judges/trb-js-001/judge_b.json \
     assets/private/judges/trb-js-001/judge_c.json \
     assets/private/formats/advocate_output_format.json \
     assets/private/formats/judge_output_format.json
   ```

   Actual result: every listed path matched `.gitignore:36:assets/source/`
   or `.gitignore:39:assets/private/`.

5. Git working tree status:

   Command:

   ```bash
   git status --short
   ```

   Actual result before Task 002 documentation updates:

   ```text
    M SPECIFICATION.md
   ?? scripts/
   ```

### What Was and Was Not Verified

- Verified: JSON syntax, asset completeness, agent counts, side
  distribution, judge book counts, fact ID uniqueness, open-question
  count, allowed verdicts, output-format constraints and source
  fidelity against the local text source.
- Not verified: semantic grounding of any advocate or judge output,
  because no agents were executed in this task.
- Not verified: runtime model behaviour or live API calls; no
  dependencies were installed and no application code was implemented.

## Task 003 — Mock-Mode Backend

Date: 2026-12-21

### Environment Setup Commands and Actual Results

1. Created local virtual environment and installed only required
   dependencies:

   ```bash
   python3 -m venv .venv
   .venv/bin/python -m pip install --upgrade pip
   .venv/bin/pip install -r requirements.txt
   ```

   Actual result: installation succeeded in `.venv`. Installed direct
   packages included FastAPI 0.162.5, Uvicorn 0.54.0, Pydantic 2.14.4,
   HTTPX 0.29.0 and Pytest 8.4.2. No API credentials were configured
   or required.

2. Automated test suite:

   ```bash
   .venv/bin/pytest -q
   ```

   Actual result:

   ```text
   52 passed, 2 warnings in 2.32s
   ```

   The two warnings were dependency deprecation warnings from FastAPI's
   OpenTelemetry import and Starlette's TestClient/httpx compatibility
   notice; they did not affect test results.

3. Automated test suite without private course assets:

   The `assets/private` directory was temporarily moved aside, then:

   ```bash
   .venv/bin/pytest -q
   ```

   Actual result:

   ```text
   52 passed, 2 warnings in 2.38s
   ```

   Tests use independently authored synthetic fixtures and temporary
   SQLite databases, and run without private assets or credentials.

4. Python compilation check:

   ```bash
   .venv/bin/python -m compileall -q app tests
   ```

   Actual result: command exited successfully with no output.

5. Existing structured asset validation after backend work:

   ```bash
   python3 scripts/validate_assets.py --check-source
   ```

   Actual result: passed with 8 facts, 6 open questions, 4 advocates
   (2 defense, 2 prosecution), 3 judges with 3 books each and 211
   source-derived strings matched. Private assets were not modified.

6. Git exclusion check:

   ```bash
   git check-ignore -v \
     assets/private/cases/trb-js-001/charge_sheet.json \
     data/tribunal.db .venv .env
   ```

   Actual result: all paths matched `.gitignore` rules for
   `assets/private/`, `*.db`, `.venv/` and `.env`.

### Local API Smoke Test (Mock Mode)

Started the real FastAPI app with Uvicorn using local private assets
and a temporary SQLite database:

```bash
TRIBUNAL_ASSET_DIR="$PWD/assets/private" \
TRIBUNAL_DB_PATH=/tmp/opencode/tribunal_smoke.db \
TRIBUNAL_LLM_MODE=mock \
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8123
```

Observed results:

- `GET /health` returned HTTP 200:
  `{"status":"ok","execution_mode":"mock"}`
- `GET /api/cases` returned HTTP 200 with case `TRB-JS-001`.
- `GET /api/cases/TRB-JS-001` returned HTTP 200 with 8 facts and
  6 open questions.
- `POST /api/runs` with `{"case_id":"TRB-JS-001"}` returned HTTP 201
  and run ID `cf766524-40ad-43b7-9832-384b21023fcc`, status
  `completed`, execution mode `mock`, 4 succeeded advocates and
  3 succeeded judges:
  - `judge_a`: `JUSTIFIED`
  - `judge_b`: `NOT JUSTIFIED`
  - `judge_c`: `JUSTIFIED`
  These are labeled deterministic mock outputs, not genuine AI
  judgments.
- `GET /api/runs/{run_id}` returned the persisted completed run.
- `GET /api/runs` returned 1 persisted run.
- `GET /docs` returned HTTP 200.

No live LLM API calls were made, no credentials were used, and no
frontend was implemented.

### Automated Coverage Implemented

Tests cover asset loading and configuration errors, synthetic
charge-sheet validation, exact agent counts and side distribution,
exactly three advocate argument points, missing and invalid fact IDs,
closing limits (120 accepted, 121 rejected), practical one-sentence
position check, verdict validation, judge reason minimum, unexpected
output fields, successful seven-agent execution, identical submitted
charge-sheet snapshots, advocate and judge prompt isolation, judge
receipt of all four validated advocate arguments, validation barrier
before judging, advocate failure and invalid advocate output
preventing judge execution, judge failure preserving successful
verdicts, no aggregation fields, persistence and partial-run
retrieval, API success/error cases, mock mode without credentials and
sanitization of credential-like error text.

### Limitations and Distinctions

- All execution in Task 003 is deterministic **mock mode**. No live
  model output has been produced or evaluated.
- Semantic factual grounding of agent reasoning is not verified;
  fact-ID checks are structural reference checks only.
- Sentence and word counts are practical heuristics, not full
  linguistic validation.
- Private profile backgrounds are preserved; runtime prompts instruct
  agents not to use post-decision events from profile background as
  evidence, but no semantic sanitizer rewrites private profile text.
- An automated test import initializes the default app and may create
  the Git-ignored `data/tribunal.db`; all tests themselves use temporary
  databases.
- Live OpenRouter execution, frontend, deployment and Git commit/push
  remain outside Task 003 scope.
