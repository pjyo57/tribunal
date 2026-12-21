from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException

from app.asset_loader import (
    AssetConfigurationError,
    AssetLoader,
    CaseAssets,
    CaseNotFoundError,
)
from app.llm_client import LLMClient, LLMClientError, MockLLMClient
from app.orchestrator import TribunalOrchestrator
from app.schemas import CaseSummary, ChargeSheet, RunCreateRequest, RunRecord
from app.storage import SQLiteStorage

ROOT_DIR = Path(__file__).resolve().parents[1]


def create_app(
    asset_dir: Path | str | None = None,
    db_path: Path | str | None = None,
    llm_client: LLMClient | None = None,
    asset_loader: AssetLoader | None = None,
) -> FastAPI:
    mode = os.getenv("TRIBUNAL_LLM_MODE", "mock").strip().lower()
    if mode != "mock":
        raise LLMClientError(
            f"Unsupported TRIBUNAL_LLM_MODE {mode!r}; Task 003 supports mock mode only"
        )
    if db_path is None:
        db_path = os.getenv("TRIBUNAL_DB_PATH") or (ROOT_DIR / "data" / "tribunal.db")
    loader = asset_loader or AssetLoader(asset_dir)
    storage = SQLiteStorage(db_path)
    orchestrator = TribunalOrchestrator(
        llm_client=llm_client or MockLLMClient(),
        storage=storage,
        execution_mode="mock",
        model_configuration={
            "provider": "mock",
            "mode": "mock",
            "model": "deterministic-mock",
        },
    )

    app = FastAPI(
        title="Tribunal API",
        version="0.1.0",
        description=(
            "Backend for independent multi-perspective moral and political "
            "judgment. Mock mode is used in Task 003; verdicts are never "
            "aggregated or replaced by an automated final judgment."
        ),
    )
    app.state.asset_loader = loader
    app.state.storage = storage
    app.state.orchestrator = orchestrator
    app.state.execution_mode = mode

    def load_assets(case_id: str) -> CaseAssets:
        try:
            return loader.load_case(case_id)
        except CaseNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except AssetConfigurationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "execution_mode": mode}

    @app.get("/api/cases", response_model=list[CaseSummary])
    async def list_cases() -> list[CaseSummary]:
        try:
            return loader.list_cases()
        except AssetConfigurationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @app.get("/api/cases/{case_id}", response_model=ChargeSheet)
    async def get_case(case_id: str) -> ChargeSheet:
        assets = load_assets(case_id)
        return assets.charge_sheet

    @app.post("/api/runs", response_model=RunRecord, status_code=201)
    async def create_run(request: RunCreateRequest) -> RunRecord:
        if request.charge_sheet is not None:
            submitted = request.charge_sheet
            assets = load_assets(submitted.case_id)
            charge_sheet = submitted.model_copy(deep=True)
        else:
            assert request.case_id is not None
            assets = load_assets(request.case_id)
            charge_sheet = assets.charge_sheet.model_copy(deep=True)
        return await orchestrator.run(charge_sheet, assets)

    @app.get("/api/runs", response_model=list[RunRecord])
    async def list_runs() -> list[RunRecord]:
        return storage.list_runs()

    @app.get("/api/runs/{run_id}", response_model=RunRecord)
    async def get_run(run_id: str) -> RunRecord:
        record = storage.get_run(run_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Run not found")
        return record

    return app


app = create_app()
