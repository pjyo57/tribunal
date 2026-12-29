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

## Task 004 — Backend Hardening and Tribunal Frontend

Date: 2026-12-21

### Commands and Actual Results

1. Full automated suite after hardening and frontend work:

   ```bash
   .venv/bin/pytest -q
   ```

   Actual result:

   ```text
   81 passed, 2 warnings in 2.87s
   ```

   The warnings remain the two non-blocking dependency deprecation
   warnings from Task 003 (FastAPI OpenTelemetry import and Starlette
   TestClient/httpx compatibility).

2. Same suite with private assets temporarily moved aside:

   ```bash
   # assets/private moved aside; restored after the command
   .venv/bin/pytest -q
   ```

   Actual result:

   ```text
   81 passed, 2 warnings in 2.93s
   ```

   All tests run against synthetic fixtures and temporary databases;
   private course assets are not required.

3. Python and frontend JavaScript syntax checks:

   ```bash
   .venv/bin/python -m compileall -q app tests
   node --check frontend/app.js
   ```

   Actual result: both commands exited successfully with no output.

4. Runtime prompt/hindsight inspection against private profiles:

   A Python script loaded `TRB-JS-001` through `AssetLoader` and built
   the actual runtime advocate messages for `grey_worm` without making
   any model call. Observed results:

   ```text
   grey_worm post-decision sentence excluded: True
   grey_worm pre-decision background preserved: True
   grey_worm role instructions preserved: True
   original asset still unchanged: True
   trusted hierarchy label present: True
   untrusted charge sheet section present: True
   ```

   The original private asset was read only and not modified.

5. Local real-server end-to-end smoke test (mock mode):

   Started Uvicorn on `127.0.0.1:8124` with private assets and a
   temporary SQLite database at
   `/tmp/opencode/tribunal_task004_smoke.db`, then used HTTP requests:

   ```bash
   TRIBUNAL_ASSET_DIR="$PWD/assets/private" \
   TRIBUNAL_DB_PATH=/tmp/opencode/tribunal_task004_smoke.db \
   TRIBUNAL_LLM_MODE=mock \
   .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8124
   ```

   Observed results:

   - `GET /` returned HTTP 200 `text/html`; body included the Tribunal
     title, subtitle, `/styles.css` and `/app.js` references.
   - `GET /styles.css` returned HTTP 200 `text/css` (24,770 bytes);
     `GET /app.js` returned HTTP 200 `application/javascript` (54,665
     bytes).
   - `GET /health` returned HTTP 200
     `{"status":"ok","execution_mode":"mock"}`.
   - `GET /api/cases` returned HTTP 200 with `TRB-JS-001`.
   - `GET /api/cases/TRB-JS-001` returned HTTP 200 with 8 agreed facts
     and 6 open questions.
   - A charge-sheet copy with `note_to_judges` edited to append
     ` [SMOKE EDIT]` was submitted to `POST /api/runs`. It returned
     HTTP 201 with run ID
     `c7bd42c2-018a-4120-a19b-18cad87f3f07`, status `completed`,
     execution mode `mock`, 4 succeeded advocates (2 defense, 2
     prosecution) and 3 succeeded judges:
     - `judge_a` — `Duty and Right`, based on `Kant`, verdict
       `JUSTIFIED`
     - `judge_b` — `Harm and Liberty`, based on `Mill`, verdict
       `NOT JUSTIFIED`
     - `judge_c` — `Power and Responsibility`, based on `Arendt`,
       verdict `JUSTIFIED`
   - The stored charge-sheet snapshot contained the submitted edit,
     confirming the edited snapshot was actually used as the shared
     record. No aggregation/consensus/ranking/final-verdict keys were
     present.
   - Timestamps recorded for the smoke run:
     `2026-12-21T09:38:39.436018+00:00` to
     `2026-12-21T09:38:39.484668+00:00`.
   - `GET /api/runs/{run_id}` returned the persisted completed run;
     `GET /api/runs` returned 1 run containing that ID.
   - `GET /docs` and `GET /openapi.json` returned HTTP 200 and the
     OpenAPI paths included `/api/runs`.
   - Private and unintended paths all returned HTTP 404:
     `/assets/private/cases/trb-js-001/charge_sheet.json`,
     `/assets/private/advocates/trb-js-001/grey_worm.json`,
     `/assets/source/case_asset_pack.txt`, `/data/tribunal.db`, and
     static-traversal variants.

   The smoke run was deterministic mock mode. No live LLM call or API
   credential was used.

6. Browser automation availability check:

   Commands searched for Chromium/Chrome/Firefox executables and for
   Playwright/Selenium in Node and the virtual environment. Actual
   result: no browser executable, Playwright, or Selenium was
   available. Therefore no automated browser interaction or visual
   verification was performed and none is claimed.

### Automated Coverage Added in Task 004

Tests now additionally cover:

- Case-ID format validation, traversal attempts, and symlink escape
  rejection in asset loading.
- Client-derived execution mode and model metadata, without hardcoded
  orchestrator mode labels.
- Redaction of secret-like model configuration values.
- Rejection of unsupported execution modes before run creation.
- Explicit trusted/untrusted prompt hierarchy sections.
- Runtime removal of post-decision profile sentences while preserving
  pre-decision background, role instructions and original assets.
- Sanitized invalid-request, case-ID, missing-asset and unexpected
  error responses without path/credential leakage.
- Frontend root, CSS and JavaScript content types and required
  controls.
- Frontend source avoiding case-specific embedded facts/names and
  avoiding `innerHTML`.
- Availability of core API/docs routes and HTTP 404 for private assets,
  source assets, database, server source, and traversal paths.

### Manual Browser Verification Checklist (Not Yet Performed)

Automated tests verify backend behavior, routes and static-source
properties, but not visual rendering or browser interactions. A human
should run the following after starting the mock-mode app:

```bash
TRIBUNAL_ASSET_DIR=assets/private \
TRIBUNAL_DB_PATH=/tmp/opencode/tribunal_browser_check.db \
TRIBUNAL_LLM_MODE=mock \
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/`.

#### Desktop Layout (width approximately 1280–1440 px)

1. Confirm the charcoal, warm-ivory and antique-gold judicial theme,
   serif headings, clear mock-mode badge/note, case selector showing
   `TRB-JS-001`, and visible editor/action panels.
2. Confirm the charge-sheet panel is beside or above the main stage
   without overlap, horizontal scrolling or clipped controls. Check
   defense/fact controls use blue accents and prosecution uses red;
   color is not the only label.
3. Toggle edit mode: edit the note, a fact, an open question and an
   evidence restriction; verify changes remain visible across toggles.
   Use **Reset to original** and confirm the original values return.
   Refresh and confirm reset loads original assets again.
4. Click **Convene the Tribunal** with blank required charge-sheet
   content to exercise validation errors: expect a visible safe error
   banner with structured detail, a visible **Review charge sheet**
   recovery action, edited text preserved, and no results section
   rendered as success.
5. Restore valid content and convene. Observe the action disabled and
   the loading panel explaining the two backend stages without fake
   per-agent progress. When complete, confirm results appear with run
   ID, `mock` mode label and completed status.
6. Confirm exactly four advocate cards grouped under **Defense** (two)
   and **Prosecution** (two). Each should show position, three argument
   points, opposing point/response, doubt, closing, and an expandable
   reasoning/evidence area.
7. Click several fact-ID controls in advocate cards. Confirm each
   opens a dialog showing the fact text from the **submitted run
   snapshot**, and that Escape and the close control dismiss it. Then
   edit the current charge sheet and click the older run's fact IDs
   again: the dialog must still show the run-snapshot value.
8. Confirm exactly three separate judge panels with equal visual
   prominence: verdict, main principle, reasons, objection/response and
   doubt. Verify there is no tally, majority, consensus, ranking,
   combined verdict, recommendation or final automatic judgment.
9. Confirm the human-judgment section labels the decision as the
   user's. Type into the reflection field; verify via browser network
   tools that no request is sent and that reloading does not restore
   the reflection text.
10. Open **Run history**, reopen a run, and confirm its original charge
    sheet snapshot/results reload. Confirm an empty history shows an
    explicit empty state rather than a blank panel.
11. To view a partial/failed run state in the browser, optionally start
    a temporary local harness with a controlled judge failure (not part
    of committed app configuration):

    ```bash
    TRIBUNAL_LLM_MODE=mock .venv/bin/python - <<'PY'
    import uvicorn
    from app.llm_client import MockLLMClient
    from app.main import create_app
    app = create_app(llm_client=MockLLMClient(fail_agents={"judge_c"}))
    uvicorn.run(app, host="127.0.0.1", port=8000)
    PY
    ```

    Run the workflow and confirm the successful judge verdicts remain
    visible, `judge_c` is shown as failed with a sanitized error, the
    results summary marks the run failed/incomplete rather than
    complete, and no combined verdict is generated.

#### Mobile Layout (width approximately 320–430 px)

1. Confirm no horizontal page overflow; panels stack, controls become
   full width where appropriate, text wraps, and buttons remain tappable.
2. Confirm the header, mock-mode notice, charge-sheet editor, action
   buttons, loading panel and result summaries remain readable.
3. Confirm advocate cards stack into one column; judge panels stack
   into one column without implying ranking; fact dialogs and history
   dialogs fit within the viewport and scroll internally if needed.
4. Test fact-dialog open/close, edit/reset, convene, history reopen and
   reflection input at mobile width.

#### Error and Accessibility States

1. Stop the backend while the page is open and click **Convene the
   Tribunal**. Confirm a clear network error banner appears with a
   recovery action instead of an endless spinner. Restart the backend
   and confirm **Try again** retains the edited charge sheet and works.
2. Use keyboard-only navigation (Tab/Shift+Tab, Enter/Space, Escape)
   through charge-sheet fields, editor toggle, reset, convene, fact
   buttons, expandable reasoning and dialogs. Confirm visible focus
   outlines and logical focus order.
3. Confirm dialogs have accessible names and close buttons; confirm
   form labels are associated; confirm status/error regions are
   announced; confirm reduced-motion preference removes or reduces
   animations.
4. Confirm success/failure/verdict text is understandable without
   relying on color alone, and contrast is legible for body text,
   labels, buttons and badges.

### Limitations and Distinctions

- Task 004 execution and smoke runs are deterministic **mock mode**
  only. No live model output was produced or evaluated.
- Automated tests validate structure, API behavior, file serving,
  static-source safety properties and backend invariants. They do not
  establish visual quality or real browser interaction; the manual
  checklist above remains outstanding.
- Prompt hindsight removal is a sentence-level heuristic applied to
  runtime profile context; original private files remain unchanged.
  It does not replace semantic review of profile content.
- Responsive layout, focus order, contrast and loading/error visual
  states require human browser verification.
- The manual harness for a failed judge is a testing aid; the committed
  app remains mock-only and does not expose an execution-mode switch.
- Live OpenRouter integration, deployment, Git commit and push remain
  outside Task 004 scope.

## Task 005 — Live LLM Integration

Date: 2026-12-22

### Commands and Actual Results

1. Full automated suite:

   Command:

   ```bash
   .venv/bin/pytest -q
   ```

   Actual result:

   ```text
   113 passed, 2 warnings in 5.11s
   ```

   The two warnings are the pre-existing non-blocking dependency
   deprecation warnings from Task 003 (FastAPI OpenTelemetry import
   and Starlette TestClient/httpx compatibility).

2. Same suite with private course assets temporarily moved aside:

   ```bash
   mv assets/private /tmp/opencode/private_backup_task005
   .venv/bin/pytest -q
   mv /tmp/opencode/private_backup_task005 assets/private
   ```

   Actual result:

   ```text
   113 passed, 2 warnings in 4.84s
   ```

   Tests use independently authored synthetic assets and
   temporary databases; private course assets are not required.

3. Python compilation check:

   Command:

   ```bash
   .venv/bin/python -m compileall -q app tests
   ```

   Actual result: command exited successfully with no output.

4. JavaScript syntax validation:

   Command:

   ```bash
   node --check frontend/app.js
   ```

   Actual result: command exited successfully with no output.

5. Git whitespace check:

   Command:

   ```bash
   git diff --check
   ```

   Actual result: command exited successfully with no output.

### Automated Coverage Added in Task 005

Tests were added for:

- OpenRouter request structure (chat completions endpoint,
  `Authorization: Bearer <key>` header, configured model,
  existing prompt messages and `response_format:
  {"type": "json_object"}`).
- Successful seven-agent OpenRouter execution with synthetic
  credentials and simulated HTTP responses.
- Configuration precedence (environment variables over the
  ignored `.env` file) and missing configuration errors.
- JSON parsing, malformed/empty/truncated completion handling.
- Schema validation of live outputs through the existing Pydantic
  validators, unknown fact IDs and explicit validation failures.
- Rate-limit retry (HTTP 429 with `Retry-After`), retry
  exhaustion, authentication failure without retry, network
  failure retry and total execution time budget enforcement.
- Usage and cost capture where reported, and unknown (not
  zero) metrics when omitted.
- Concurrency limit (default one live request at a time).
- Credential redaction in run records.
- Advocate failure preventing judge execution.
- Partial judge failures preserving successful judge outputs.
- Live-mode API behavior through `create_app` and `/health`.
- Mock-mode record compatibility (legacy records without
  `observability` remain loadable).

All pre-existing mock-mode tests continue to pass.

### Manual Frontend Re-verification Notes

Task 005 frontend changes are limited to:

- A live-mode note in the mode banner.
- Run summary display of the configured model and the returned
  model (from run observability).
- Removal of the redundant open-question identifiers in the
  charge-sheet display and the editor.

These frontend changes were not browser-verified; the manual
checklist in the Task 004 section still applies.

### Limitations and Distinctions

- All Task 005 provider testing used HTTPX `MockTransport`
  with synthetic credentials and simulated responses. No real
  OpenRouter API calls were made and no API key was used.
- Genuine live model execution remains unverified and must be
  performed by an independent human with real credentials.
- Simulated provider responses are not genuine AI judgments;
  agent outputs produced by live models still require
  structural validation and semantic review.
- Prompt injection and semantic factual grounding of live
  model outputs are not verified; the trusted/untrusted prompt
  hierarchy and hindsight boundaries are unchanged.
- Live mode will transmit the submitted charge-sheet snapshot
  and the agent context (own profile and validated advocate
  arguments) to the configured OpenRouter endpoint when a real
  request is made. This task made no real requests; no private
  course asset content was transmitted externally.
- The ignored `.env` file is loaded by the application as
  required by the specification; its contents were never read
  or displayed during implementation.
- Missing provider metrics remain unknown, not fabricated as
  zero.
- Live OpenRouter execution, deployment and Git commit/push
  remain outside Task 005 scope.

## Task 005B — Live Integration Hardening

Date: 2026-12-23

The Task 005B implementation was interrupted when the laptop was
closed on 2026-12-22. Partial uncommitted changes existed in
`app/config.py` and `app/llm_client.py`. Recovery preserved the
useful partial work (official endpoint validation, run-scoped
observation helpers, deadline enforcement, response/usage
validation, configuration validation) and completed the remaining
requirements in configuration, orchestrator, API, frontend and
tests. No real API calls, credential access or Git commit/push
occurred.

### Commands and Actual Results

1. Full automated suite:

   Command:

   ```bash
   .venv/bin/pytest -q
   ```

   Actual result:

   ```text
   145 passed, 2 warnings in 6.46s
   ```

   The two warnings are the pre-existing non-blocking dependency
   deprecation warnings from Task 003 (FastAPI OpenTelemetry
   import and Starlette TestClient/httpx compatibility).

2. Same suite with private course assets temporarily moved aside:

   ```bash
   mv assets/private /tmp/opencode/private_backup_task005b
   .venv/bin/pytest -q
   mv /tmp/opencode/private_backup_task005b assets/private
   ```

   Actual result:

   ```text
   145 passed, 2 warnings in 6.25s
   ```

3. Python compilation check:

   Command:

   ```bash
   .venv/bin/python -m compileall -q app tests
   ```

   Actual result: command exited successfully with no output.

4. JavaScript syntax validation:

   Command:

   ```bash
   node --check frontend/app.js
   ```

   Actual result: command exited successfully with no output.

5. Git whitespace check:

   Command:

   ```bash
   git diff --check
   ```

   Actual result: command exited successfully with no output.

6. Asset validation including source fidelity:

   Command:

   ```bash
   .venv/bin/python scripts/validate_assets.py --check-source
   ```

   Actual result: `PASS: Tribunal asset validation succeeded.`
   with `Source fidelity: 211 source-derived strings found
   verbatim`.

### Automated Coverage Added in Task 005B

Tests were added or updated for:

- Malicious and malformed provider base URLs (arbitrary host,
  HTTP, credentials in URL, explicit port, query, fragment,
  wrong path).
- Truncated completions (`finish_reason` other than `stop`),
  provider error payloads, unexpected HTTP statuses,
  redirects (never followed) and missing actual model metadata.
- Invalid usage metrics (negative, non-integer, non-finite) and
  missing usage remaining unknown.
- Configured maximum completion token limits for output length
  and reported completion tokens.
- Run-scoped observability: observations carry the run ID,
  pending agents never inherit another run's observations, and
  stale observations are not returned for another run.
- Hard deadlines during queueing (semaphore wait) and during
  retries.
- Invalid numeric configuration values and the required
  `TRIBUNAL_LIVE_ACCESS_TOKEN` in live mode.
- Live API access token gate (`X-Tribunal-Live-Access`), live
  run rate limit and the 1,000,000-byte request body bound.
- Frontend live access token input (user-entered, never embedded
  in frontend source code).

Existing simulated provider tests were updated to use the
official endpoint `https://openrouter.ai/api/v1` while keeping
HTTPX `MockTransport` injection; production endpoint validation
was not weakened.

### Remaining Limitations

- Genuine live model execution with real OpenRouter credentials
  remains unverified and must be performed by an independent
  human.
- Simulated provider responses are not genuine AI judgments.
- The live access token is a shared secret entered by the user in
  the browser; it is not a per-user authentication and must be
  protected by the deployment environment.
- The run rate limit is single-process and applies only in live
  mode.
- The request body limit in Task 005B was based on the declared
  `Content-Length`; chunked bodies without a declared length were not
  rejected by that check. This was corrected in Task 005C, which
  counts actual received bytes.


## Task 005C — Two Tribunal Versions and Final Hardening

Date: 2026-12-29

### Scope Verified

- Both versions exist in the same repository and application:
  `version_1` assigns one server-configured model to all seven
  participants; `version_2` assigns seven distinct server-configured
  models. Both preserve the identical charge sheet, profiles, prompts,
  independence rules and output formats.
- Model assignments are server-side only. The client selects a version
  and cannot provide arbitrary model IDs. Version 2 rejects incomplete
  or duplicate assignments.
- `/api/tribunal-config` exposes the supported versions and resolved
  assignments to the frontend; the frontend selects a version and shows
  configured assignments and configured-versus-actual diversity.
- Observability is explicitly keyed by `(run_id, agent_id)` and cleaned
  up after the run, eliminating shared mutable run-scope interference.
- One deadline bounds a complete deliberation, including client
  concurrency waiting, provider requests and retry delays.
- Configured `max_tokens` is sent to the provider; character length is
  no longer compared with a token limit.
- Actual received request bytes are limited to 1,000,000, including
  chunked requests without a declared `Content-Length`.
- Concurrent and queued deliberations are bounded; excess run
  creations return HTTP 429 before provider calls.
- Charge-sheet fields have bounded lengths and collection sizes while
  all official case values remain accepted.
- One resolved configuration is used consistently for asset paths,
  database path, LLM limits and deliberation capacity.

### Commands and Actual Results

1. Full automated suite:

   Command:

   ```bash
   pytest -q
   ```

   Actual result:

   ```text
   166 passed, 2 warnings in 6.69s
   ```

   The two warnings are the pre-existing non-blocking dependency
   deprecation warnings from Task 003 (FastAPI OpenTelemetry import and
   Starlette TestClient/httpx compatibility).

2. Same suite with private course assets temporarily moved aside:

   ```bash
   mv assets/private /tmp/opencode/private_backup_task005c
   pytest -q
   mv /tmp/opencode/private_backup_task005c assets/private
   ```

   Actual result:

   ```text
   166 passed, 2 warnings in 6.54s
   ```

3. Python compilation check:

   ```bash
   python3 -m compileall -q app tests
   ```

   Actual result: command exited successfully with no output.

4. JavaScript syntax validation:

   ```bash
   node --check frontend/app.js
   ```

   Actual result: command exited successfully with no output.

5. Git whitespace check:

   ```bash
   git diff --check
   ```

   Actual result: command exited successfully with no output.

6. Asset validation including source fidelity:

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

### Automated Coverage Added or Updated in Task 005C

- Version 1 model equality and Version 2 seven-model distinctness,
  including seven independently simulated model responses.
- Same charge sheet, profiles, prompts, evidence rules, workflow order
  and output schemas for both versions.
- Server-side assignment validation, default mappings, environment
  precedence, duplicate/incomplete Version 2 rejection and rejection of
  client-supplied model identifiers.
- Version/config API exposure and frontend version selection using
  server-resolved assignments without hardcoded model IDs.
- Persistence of version, frozen assignments and configured/actual
  diversity, with backward-compatible loading of legacy records.
- Mock mode keeping actual model metadata unknown and live mode
  reporting mismatches/missing metadata without fabricating diversity.
- Explicit run/agent observation keying and cleanup under overlapping
  runs.
- A single deadline spanning the entire deliberation, including
  semaphore waiting and retry backoff.
- Configured provider `max_tokens` and rejection of reported completion
  tokens above the limit, without character-length/token conflation.
- Actual-byte request limits for chunked bodies without
  `Content-Length`.
- Bounded active and queued deliberations returning HTTP 429.
- Charge-sheet text and collection bounds accepting official-sized
  data and rejecting oversized input.
- Consistent resolved asset, database and configuration settings.

### Limitations and Distinctions

- This verification used mock execution and simulated HTTP responses
  only. No real provider request was made, and simulated outputs are
  not genuine AI judgments.
- Default OpenRouter model availability, account access and provider
  behavior were not verified because no external calls were made.
- Genuine live execution with real credentials and actual provider
  model metadata remains for independent human verification.
- The shared `TRIBUNAL_LIVE_ACCESS_TOKEN`, single-process rate limit
  and bounded in-process capacity are deployment protections, not
  multi-user authentication or distributed rate limiting.
- Automated browser visual/interactive verification was unavailable.
  The manual checklist above remains unperformed and no visual claim is
  made.
- Work-tree changes were not committed or pushed.


## Task 005D — Bounded Same-Model Validation Recovery

Date: 2026-12-29

### Scope Implemented and Verified

- Bounded recovery: at most two correction attempts per participant
  after an advocate or judge output validation failure, for both
  `version_1` and `version_2`.
- Same-model enforcement: every correction request uses the same
  participant's frozen assigned model; no model substitution, mock
  substitution, truncation or silent rewriting occurs.
- Sanitized validation feedback requests a complete corrected JSON
  response. Previous rejected response text is not replayed, and
  credential-like feedback text is redacted.
- Strict validation, independence and stage barriers are preserved.
- Correction attempts pass through the existing client concurrency
  limit, provider retry policy and overall deliberation deadline. The
  orchestrator also rejects a correction after deadline expiry and
  records `time_budget_exceeded`.
- Observability records `correction_attempts` and cumulative provider
  attempts, latency, token usage and cost across attempts where
  reported; missing metrics remain `null`, not zero.
- Shared prompts strengthen one-sentence positions, 80-100 word target
  closing with 120 maximum, and separation of facts, predictions and
  assumptions without unsupported factual claims.

### Commands and Actual Results

1. Full automated suite:

   ```bash
   .venv/bin/pytest -q
   ```

   Actual result:

   ```text
   179 passed, 2 warnings in 7.69s
   ```

   The two warnings are the pre-existing non-blocking dependency
   deprecation warnings from Task 003 (FastAPI OpenTelemetry import
   and Starlette TestClient/httpx compatibility).

2. Python compilation:

   ```bash
   python3 -m compileall -q app tests
   ```

   Actual result: command exited successfully with no output.

3. JavaScript syntax:

   ```bash
   node --check frontend/app.js
   ```

   Actual result: command exited successfully with no output.

4. Git whitespace check:

   ```bash
   git diff --check
   ```

   Actual result: command exited successfully with no output.

### Automated Coverage Added in Task 005D

`tests/test_validation_recovery.py` adds 13 tests covering:

- Two-sentence position recovery in both `version_1` and `version_2`
  with same-model enforcement on every request.
- Overlength closing recovery for a 122-word closing without truncating
  or rewriting the accepted response.
- Invalid JSON completion recovery with sanitized feedback requesting a
  complete corrected JSON response.
- Judge output recovery while preserving judge independence and all
  four validated advocate arguments.
- Exhausted advocate correction attempts preserving the staging barrier
  so no judge runs.
- Exhausted judge correction attempts preserving other successful
  verdicts and marking the run incomplete.
- Same-model enforcement across two corrected participants under
  `version_2`.
- Overall deadline enforcement before issuing correction attempts.
- Cumulative attempts, token usage, latency and cost across attempts,
  including persistence.
- Missing usage across attempts remaining unknown rather than zero.
- Sanitized validation feedback redacting credential-like values.
- Strengthened prompt instructions for both advocates and judges.

Existing tests were updated only where bounded recovery intentionally
changed expectations: persistent invalid live/mock outputs now retry
two corrections before failing, and failed-validation observations
record three cumulative attempts and two correction attempts.

### Limitations and Distinctions

- All Task 005D verification uses synthetic assets, temporary SQLite
  databases and simulated HTTPX transport responses with synthetic
  credentials. No real OpenRouter request was made and no `.env` file
  or real credential was accessed.
- The observed live failures recorded in the task specification were
  addressed by implementation and simulated regression tests only.
  Genuine live re-execution after Task 005D remains pending independent
  human verification.
- Cumulative metrics remain unknown when any attempt lacks the metric,
  because the provider may omit usage or cost.
- The strengthened prompt instructions improve guidance but do not
  provide semantic factual-grounding verification.
- Work-tree changes were not committed or pushed and no deployment was
  performed.


## Task 006 — Secure Render Deployment Preparation

Date: 2026-12-29

### Scope Implemented and Verified

- `render.yaml` defines one free Python Render web service with Python
  3.10.13, `pip install -r requirements.txt`, a single Uvicorn worker on
  `0.0.0.0:$PORT`, `/health` health check, server-side live mode with the
  official OpenRouter endpoint, secret asset provisioning path and
  `sync: false` secret environment variables.
- `app/provision_assets.py` decodes a base64-encoded Render secret ZIP
  archive at startup, validates secret/archive/entry/total size limits,
  entry count, base64 strictness, relative allowed JSON paths, regular
  file/directory types, compression, encryption flags, duplicates and
  required layout before extraction, then validates assets through the
  existing `AssetLoader`/Pydantic schemas in staging and atomically
  installs into `TRIBUNAL_ASSET_DIR`.
- `app/config.py` resolves optional `TRIBUNAL_ASSET_ARCHIVE_FILE` and
  `app/main.py` invokes provisioning at startup when no explicit asset
  directory/loader override is supplied. The core deliberation workflow,
  both Tribunal versions, strict validators, bounded recovery,
  participant independence and live access protection were not changed.
- `.env.example` documents the provisioning setting and `.gitignore`
  excludes `*.zip` and `*.b64` in addition to existing `.env`, private
  asset and database exclusions.
- `README.md`, `AGENTS.md`, `docs/DESIGN.md`, `docs/VERIFICATION.md` and
  `docs/AUDIT_TRAIL.md` document exact Render setup, secret file
  configuration, provisioning limits and free hosting limitations.

### Commands and Actual Results

1. Full automated suite:

   ```bash
   .venv/bin/pytest -q
   ```

   Actual result:

   ```text
   217 passed, 2 warnings in 8.14s
   ```

   The two warnings are the pre-existing non-blocking dependency
   deprecation warnings from Task 003 (FastAPI OpenTelemetry import and
   Starlette TestClient/httpx compatibility).

2. Python compilation, JavaScript syntax and Git whitespace checks:

   ```bash
   .venv/bin/python -m compileall -q app tests scripts
   node --check frontend/app.js
   git diff --check
   ```

   Actual result: all commands exited successfully with no output.

### Automated Coverage Added in Task 006

`tests/test_deployment_provisioning.py` adds 38 tests using independently
authored synthetic assets and synthetic secret archives only:

- Successful base64 archive decoding (including wrapped base64),
  validation, installation and clean replacement of an existing target
  directory.
- Missing, empty, non-base64, non-ASCII and oversized secret files;
  oversized decoded archives and invalid ZIP data.
- Path traversal, absolute paths, backslash/drive/control characters,
  unusual top-level paths, non-JSON files and unexpected asset layouts.
- Symlink/device special entries, encrypted ZIP entries and duplicate
  entries.
- Per-entry and total uncompressed size limits and entry-count limits.
- Missing required formats, charge sheet, advocates or judges; invalid
  JSON content and invalid asset schemas.
- Existing target left untouched and staging cleanup after failure;
  unsafe file/symlink provisioning targets.
- Startup integration through `create_app()` with mock execution, health
  check, case listing, version configuration and a full seven-agent
  synthetic run; explicit asset directory override skips provisioning;
  provisioning failure prevents application startup.
- `render.yaml` secure free single-worker configuration and `.gitignore`
  exclusions for secrets, private assets and generated artifacts.

### Limitations and Distinctions

- All verification used synthetic assets, synthetic base64 archives,
  mock execution and temporary paths. No real `.env` file, credential,
  private course asset was read or uploaded, no external API call was
  made, and no Render deployment, commit or push occurred.
- The Render Blueprint and startup provisioning were not exercised on
  Render itself; deployment requires a human to configure secret
  environment variables, upload the private asset secret file and
  verify the live URL.
- Render free hosting remains subject to cold starts, ephemeral SQLite
  run history, limited CPU/memory and single-worker operation; live runs
  remain subject to OpenRouter availability and rate limits.


## Task 006B — Final Deployment Configuration

Date: 2026-12-29

### Scope Implemented and Verified

- `render.yaml` now pins the exact model assignments from the successful
  genuine live evaluations in `docs/LIVE_EVALUATION.md`:
  - `TRIBUNAL_VERSION1_MODEL=deepseek/deepseek-v4.1-flash`.
  - Version 2: Jon Snow `deepseek/deepseek-v4.1-flash`;
    Tyrion Lannister `qwen/qwen3.7-flash`;
    Daenerys Targaryen `google/gemma-4-31b-it`;
    Grey Worm `nvidia/nemotron-3.5-lightning`;
    Judge A `openai/gpt-oss-20b`;
    Judge B `mistralai/mistral-small-3.2-24b-instruct`;
    Judge C `z-ai/glm-5.3-flash`.
- Reliability and capacity settings pinned in `render.yaml`:
  `TRIBUNAL_LLM_TIMEOUT=180`, `TRIBUNAL_LLM_MAX_RETRIES=1`,
  `TRIBUNAL_LLM_MAX_CONCURRENCY=1`,
  `TRIBUNAL_LLM_TOTAL_TIME_BUDGET=900`,
  `TRIBUNAL_LLM_MAX_COMPLETION_TOKENS=8192`,
  `TRIBUNAL_API_MAX_CONCURRENT_RUNS=1` and
  `TRIBUNAL_API_MAX_QUEUED_RUNS=0`.
- Existing `sync: false` secret declarations for `OPENROUTER_API_KEY`
  and `TRIBUNAL_LIVE_ACCESS_TOKEN`, and startup provisioning, are
  preserved. No values are committed.
- `app/provision_assets.py` backup restoration was hardened. The
  previous target is removed only after successful installation. If the
  staged install rename fails, the previous target is restored. If that
  restoration fails, the backup directory is retained for recovery
  instead of being deleted by cleanup. Backup-move, install-move and
  restore failures surface as sanitized `AssetProvisioningError`
  messages. The core deliberation workflow was not modified.

### Commands and Actual Results

1. Full automated suite:

   ```bash
   .venv/bin/pytest -q
   ```

   Actual result:

   ```text
   222 passed, 2 warnings in 7.92s
   ```

   The two warnings are the pre-existing non-blocking dependency
   deprecation warnings from Task 003 (FastAPI OpenTelemetry import and
   Starlette TestClient/httpx compatibility).

2. Python compilation, JavaScript syntax and Git whitespace checks:

   ```bash
   .venv/bin/python -m compileall -q app tests scripts
   node --check frontend/app.js
   git diff --check
   ```

   Actual result: all commands exited successfully with no output.

### Automated Coverage Added or Updated in Task 006B

`tests/test_deployment_provisioning.py` was updated with 5 additional
tests (222 total):

- Existence of the exact verified deployment model assignments and
  reliability/capacity values in `render.yaml`, without `sync` values on
  pinned settings.
- Exact `sync: false` secret declarations for `OPENROUTER_API_KEY` and
  `TRIBUNAL_LIVE_ACCESS_TOKEN` with no committed values.
- Resolving the parsed `render.yaml` values through `load_config()` and
  verifying the Version 1 model, seven Version 2 participant models,
  timeout, retries, concurrency, total time budget, maximum completion
  tokens and concurrent/queued run limits.
- Provisioning failure during install restoring the previous target and
  cleaning staging/backup artifacts.
- Provisioning restoration failure preserving the backup directory with
  the previous assets while cleaning staging and failing closed.
- Provisioning backup-move failure preserving the existing target and
  cleaning staging.

### Limitations and Distinctions

- All verification used synthetic assets, synthetic temporary paths and
  simulated filesystem failures. No real `.env` file, credential or
  private course asset was read or uploaded, no external API call was
  made, and no Render deployment, commit or push occurred.
- The successful live evaluation settings are pinned, but genuine live
  re-execution on the deployed Render service remains pending
  independent human verification.
- If backup restoration itself fails, the previous assets remain in a
  hidden backup directory beside the target for manual recovery; startup
  fails closed and the failure is surfaced as a sanitized provisioning
  error.


## Task 007 — Final Reliability and Documentation

Date: 2026-12-29

### Requirements Addressed

- Frontend falls back to the validated `execution_mode` from
  `/api/tribunal-config` when `/health` is unavailable/blocked; accepts
  only `mock` and `live`; handles conflicting and unknown modes
  explicitly by disabling runs and hiding the live token field; shows
  the token field in live mode; preserves backend token authentication.
- Provider observability records a sanitized `finish_reason`.
- Token-limit truncation (`finish_reason=length`) is distinguished from
  other incomplete provider responses and uses the existing bounded
  same-model validation recovery (maximum two corrections) with a fresh,
  complete and concise JSON correction request.
- Truncated fragments are never accepted or concatenated; content-filter
  or safety-related and other incomplete responses are not retried as
  validation corrections.
- Available usage/cost metadata on failed attempts is preserved without
  inventing missing values; deadline, concurrency, retry limits, strict
  validators, independence, stage barriers, model assignments, both
  versions and authentication remain unchanged.
- README.md was reorganized into a concise final project README; design,
  verification, evaluation, audit and agent-context documents were
  updated.

### Files Changed

- `app/llm_client.py`
- `app/orchestrator.py`
- `app/prompts.py`
- `app/schemas.py`
- `frontend/app.js`
- `tests/test_frontend.py`
- `tests/test_live_integration_hardening.py`
- `tests/test_validation_recovery.py`
- `README.md`
- `AGENTS.md`
- `docs/DESIGN.md`
- `docs/AUDIT_TRAIL.md`
- `docs/VERIFICATION.md`
- `docs/LIVE_EVALUATION.md`

### Tests Added or Updated

- Frontend regression tests for blocked `/health` with valid
  `/api/tribunal-config` fallback (live and mock), conflicting modes,
  unknown/unsupported modes, both sources unavailable and explicit issue
  messages, plus source checks for token visibility and submission
  guards. The behavioral tests use Node if available.
- Updated truncated-response client test for `finish_reason=length`
  classification and metadata.
- New synthetic regression tests for length-truncation recovery with the
  same assigned model in both versions, fresh complete concise correction
  requests without truncated content replay, exhausted recovery with
  preserved metadata and stage barrier, content-filter non-retry with
  preserved usage/cost metadata, other incomplete finish-reason
  distinction, and sanitized finish-reason persistence without secret
  leakage.

### Verification Commands and Actual Results

1. Full automated test suite:

   ```bash
   .venv/bin/pytest -q
   ```

   Actual result:

   ```text
   230 passed, 2 warnings in 10.21s
   ```

   The two warnings are the pre-existing non-blocking dependency
   deprecation warnings from Task 003 (FastAPI OpenTelemetry import and
   Starlette TestClient/httpx compatibility).

2. Python compilation, JavaScript syntax and Git whitespace checks:

   ```bash
   .venv/bin/python -m compileall -q app tests scripts
   node --check frontend/app.js
   git diff --check
   ```

   Actual result: all commands exited successfully with no output.

3. Targeted regression run before the full suite:

   ```bash
   .venv/bin/pytest -q tests/test_validation_recovery.py \
     tests/test_live_integration_hardening.py \
     tests/test_frontend.py tests/test_openrouter_client.py
   ```

   Actual result: `60 passed, 2 warnings in 3.94s`.

### Distinctions and Remaining Limitations

- All verification used synthetic assets and simulated HTTP responses.
  No real `.env` values or credentials were read, no private assets were
  transmitted, no real provider API calls were made, and no commit, push
  or deployment occurred.
- Successful deployed live deliberations remain unverified. The observed
  deployed failures motivated Task 007, but redeployment and genuine
  human re-execution of both versions on Render are still required.
- The exact finish reasons of the earlier deployed failed runs were not
  recorded; token-limit truncation was suspected but not confirmed.
- Manual browser visual verification remains pending; browser automation
  was unavailable. Frontend mode logic was verified with Node unit tests
  and source-level integration assertions.
- Structural validation still does not prove semantic factual grounding
  or philosophical reasoning quality.

## Task 008 — Final Evaluation and Submission Documentation

Date: 2026-12-29

### Independent Task 007 Verification

The independent verification of Task 007 reported:

- 230 automated tests passed, with two pre-existing dependency warnings.
- Python compilation passed.
- JavaScript syntax validation passed.
- Asset validation passed.
- No credentials or private course assets were exposed, and no real
  provider calls, commit, push or deployment occurred during that
  verification.

### Actual Human Deployed Verification

On 29 December 2026, a human executed genuine live deliberations for both
Tribunal versions against the public Render deployment at
`https://tribunal-a6sz.onrender.com`, after redeploying the Task 007
changes.

Verified deployed runs:

- **Version 1**, run `25618b0e-9ee9-437c-b77c-3ba30b2fe2ea`: status
  `completed`, execution mode `live`, 4/4 validated advocates, 3/3
  validated judges, 1 actual distinct model, 0 model mismatches, all seven
  participants using `deepseek/deepseek-v4.1-flash`. Judge C recovered
  after one bounded same-model correction. Verdicts: Judge A NOT
  JUSTIFIED, Judge B JUSTIFIED, Judge C NOT JUSTIFIED.
- **Version 2**, run `7b590b41-7f48-45db-826d-a822853b6ab6`: status
  `completed`, execution mode `live`, 4/4 validated advocates, 3/3
  validated judges, 7 actual distinct models, 0 model mismatches. Grey
  Worm recovered after one correction; Judge A and Judge C each recovered
  after two corrections. Verdicts: Judge A NOT JUSTIFIED, Judge B
  JUSTIFIED, Judge C NOT JUSTIFIED.
- **Version 2 incomplete run**, run
  `87a1c0e7-b693-4705-a952-8906a8012a7d`: status `incomplete`, 4/4
  validated advocates, 2/3 validated judges, 7 actual distinct models, 0
  model mismatches. Grey Worm recovered after two corrections; Judge A
  exhausted two corrections and failed with `invalid_output` due to
  incorrect string field types for `main_principle`, `reasons` and
  `doubt`. Valid outputs were preserved and no verdict was fabricated or
  aggregated.

All final finish reasons in these runs were `stop`, and there were no
missing participant-level aggregate metrics. Full metrics, assignments,
comparative findings and semantic limitations are recorded in
`docs/LIVE_EVALUATION.md`.

Earlier deployed failures (`c052a761-800a-4582-bc2e-7b22c672effb` and
`d400e103-4942-4f96-95f1-544eef9d4419`) and earlier local failures remain
preserved in `docs/LIVE_EVALUATION.md` and `docs/AUDIT_TRAIL.md`.

No browser-extension tests were performed or claimed in this verification.

### Remaining Limitations

- Same-model correction recovery was observed in deployed runs, but final
  `finish_reason=stop` does not establish the original reason for each
  correction. Live token-limit truncation recovery was not specifically
  demonstrated without per-attempt evidence.
- Structural validation does not establish factual correctness or
  philosophical quality. Observed semantic limitations include
  unsupported claims that Daenerys was unarmed (not established by F-06
  alone), overconfident predictions, insufficiently supported feasibility
  judgments and an ambiguously phrased judge doubt.
- Render free hosting retains cold-start and ephemeral SQLite storage
  limitations.
- The documented evaluations are a limited sample and do not establish
  general conclusions or guarantee future run success.
