# The Tribunal

An agentic web application developed for the Agentic Software
Engineering course at Plaksha University.

## Objective

Examine a decision through four independent advocates and
three independent judges, each applying a distinct perspective.

The system presents three reasoned verdicts separately.
The final judgment remains with the human user.

## Initial Case

TRB-JS-001: Was Jon Snow justified in killing Daenerys Targaryen?

## Development Approach

The application is developed by directing OpenCode through
specification-driven, iterative and auditable engineering.

## Current Status

Task 002 structured case assets were prepared, independently
verified and approved.

Task 003 implemented and locally verified the backend in **mock
mode**: strict Pydantic v2 validation, asset loading, independent
prompt construction, deterministic mock LLM responses, asynchronous
seven-agent orchestration, SQLite persistence, FastAPI endpoints and
automated tests.

The frontend, live OpenRouter calls and deployment are not
implemented. Mock outputs are deterministic test fixtures, not
genuine AI judgments.

## Local Backend Setup

Use a local virtual environment and keep credentials out of Git:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Mock mode requires no API credentials. Private structured assets are
ignored by Git; configure their location with `TRIBUNAL_ASSET_DIR`
(see `.env.example`).

Start the API in mock mode:

```bash
TRIBUNAL_ASSET_DIR=assets/private \
TRIBUNAL_DB_PATH=data/tribunal.db \
TRIBUNAL_LLM_MODE=mock \
.venv/bin/uvicorn app.main:app --reload
```

Interactive API documentation is available at `/docs`.

## API Endpoints

- `GET /health`
- `GET /api/cases`
- `GET /api/cases/{case_id}`
- `POST /api/runs` with `{"case_id": "TRB-JS-001"}` for the
  preloaded case, or with a validated `{"charge_sheet": {...}}`
  submission
- `GET /api/runs`
- `GET /api/runs/{run_id}`

`POST /api/runs` executes the mock workflow synchronously and returns
the persisted run record. If any advocate fails or produces invalid
output, judges do not run and the run is marked `failed`. If a judge
fails, successful judge outputs remain visible and the run is marked
`incomplete`. Verdicts are never aggregated, ranked or merged.

## Automated Tests

```bash
.venv/bin/pytest
```

Tests use independently authored synthetic assets and temporary
databases, so they run from a fresh public clone without private
course assets or API credentials.

## Documentation

- `SPECIFICATION.md`
- `AGENTS.md`
- `docs/DESIGN.md`
- `docs/AUDIT_TRAIL.md`
- `docs/VERIFICATION.md`
