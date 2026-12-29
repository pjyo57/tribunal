from __future__ import annotations

import hmac
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Receive, Scope, Send

from app.rate_limit import SlidingWindowRateLimiter

from app.asset_loader import (
    AssetConfigurationError,
    AssetLoader,
    CaseAssets,
    CaseNotFoundError,
    InvalidCaseIdError,
)
from app.config import ConfigError, load_config
from app.llm_client import LLMClient, LLMClientError
from app.orchestrator import TribunalOrchestrator
from app.schemas import CaseSummary, ChargeSheet, RunCreateRequest, RunRecord
from app.storage import SQLiteStorage, sanitize_error

ROOT_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT_DIR / "frontend"

MAX_REQUEST_BYTES = 1_000_000

LIVE_ACCESS_HEADER = "X-Tribunal-Live-Access"

_BODY_METHODS = ("POST", "PUT", "PATCH", "DELETE")


class _RequestSizeLimitMiddleware:
    """Reject requests whose declared body size exceeds the limit."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self, scope: Scope, receive: Receive, send: Send
    ) -> None:
        if scope["type"] == "http" and scope["method"] in _BODY_METHODS:
            declared_size: int | None = None
            for name, value in scope.get("headers", []):
                if name == b"content-length":
                    try:
                        declared_size = int(value.decode("ascii", "replace"))
                    except ValueError:
                        declared_size = None
                    break
            if declared_size is not None and declared_size > MAX_REQUEST_BYTES:
                response = JSONResponse(
                    status_code=413,
                    content={"detail": "Request body too large."},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


def create_app(
    asset_dir: Path | str | None = None,
    db_path: Path | str | None = None,
    llm_client: LLMClient | None = None,
    asset_loader: AssetLoader | None = None,
    config: Any | None = None,
) -> FastAPI:
    if config is None:
        try:
            config = load_config()
        except ConfigError as exc:
            raise LLMClientError(str(exc)) from exc
    mode = config.llm_mode
    live_access_token = (getattr(config, "live_access_token", None) or "").strip() or None
    if mode == "openrouter" and live_access_token is None:
        raise LLMClientError(
            "OpenRouter mode requires TRIBUNAL_LIVE_ACCESS_TOKEN; "
            "public live execution is gated by an access token."
        )
    if db_path is None:
        db_path = str(config.db_path)
    loader = asset_loader or AssetLoader(asset_dir)
    storage = SQLiteStorage(db_path)
    if llm_client is None:
        from app.llm_client import build_llm_client

        resolved_client = build_llm_client(mode=mode)
    else:
        resolved_client = llm_client
    orchestrator = TribunalOrchestrator(
        llm_client=resolved_client,
        storage=storage,
    )

    app = FastAPI(
        title="Tribunal API",
        version="0.2.0",
        description=(
            "Backend for independent multi-perspective moral and political "
            "judgment. Supported execution modes are mock and live "
            "(OpenRouter); verdicts are never aggregated or replaced by an "
            "automated final judgment."
        ),
    )
    app.state.asset_loader = loader
    app.state.storage = storage
    app.state.orchestrator = orchestrator
    app.state.execution_mode = orchestrator.execution_mode
    app.state.llm_client = resolved_client
    app.state.live_access_token = live_access_token if mode == "openrouter" else None
    app.state.run_rate_limiter = None
    if mode == "openrouter":
        app.state.run_rate_limiter = SlidingWindowRateLimiter(
            getattr(config, "api_max_runs_per_window", 1),
            getattr(config, "api_rate_window_seconds", 1.0),
        )

    app.add_middleware(_RequestSizeLimitMiddleware)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request, exc: RequestValidationError
    ) -> JSONResponse:
        del request
        errors = []
        for error in exc.errors():
            location = ".".join(str(part) for part in error.get("loc", ())) or "<request>"
            errors.append(
                {
                    "loc": location,
                    "msg": sanitize_error(str(error.get("msg", "invalid value"))),
                    "type": str(error.get("type", "value_error")),
                }
            )
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid request data", "errors": errors},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request, exc: StarletteHTTPException
    ) -> JSONResponse:
        del request
        detail = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": sanitize_error(detail)},
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request, exc: Exception) -> JSONResponse:
        del request, exc
        return JSONResponse(
            status_code=500,
            content={
                "detail": (
                    "Internal server error. The request could not be completed; "
                    "check server logs and configuration."
                )
            },
        )

    def load_assets(case_id: str) -> CaseAssets:
        try:
            return loader.load_case(case_id)
        except InvalidCaseIdError as exc:
            raise HTTPException(
                status_code=400, detail="Invalid case identifier."
            ) from exc
        except CaseNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Case not found.") from exc
        except AssetConfigurationError as exc:
            raise HTTPException(
                status_code=503, detail=asset_error_detail(exc)
            ) from exc

    def asset_error_detail(exc: AssetConfigurationError) -> str:
        if "does not exist" in str(exc):
            return "The asset directory does not exist or case assets are unavailable."
        return "Case asset configuration is invalid or incomplete."

    @app.get("/")
    async def frontend_index() -> FileResponse:
        return FileResponse(
            FRONTEND_DIR / "index.html",
            media_type="text/html; charset=utf-8",
        )

    @app.get("/styles.css", include_in_schema=False)
    async def frontend_styles() -> FileResponse:
        return FileResponse(
            FRONTEND_DIR / "styles.css",
            media_type="text/css; charset=utf-8",
        )

    @app.get("/app.js", include_in_schema=False)
    async def frontend_script() -> FileResponse:
        return FileResponse(
            FRONTEND_DIR / "app.js",
            media_type="application/javascript; charset=utf-8",
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "execution_mode": orchestrator.execution_mode}

    @app.get("/api/cases", response_model=list[CaseSummary])
    async def list_cases() -> list[CaseSummary]:
        try:
            return loader.list_cases()
        except AssetConfigurationError as exc:
            raise HTTPException(
                status_code=503, detail=asset_error_detail(exc)
            ) from exc

    @app.get("/api/cases/{case_id}", response_model=ChargeSheet)
    async def get_case(case_id: str) -> ChargeSheet:
        assets = load_assets(case_id)
        return assets.charge_sheet

    @app.post("/api/runs", response_model=RunRecord, status_code=201)
    async def create_run(
        http_request: Request, request: RunCreateRequest
    ) -> RunRecord:
        expected_token = app.state.live_access_token
        if expected_token is not None:
            provided_token = http_request.headers.get(LIVE_ACCESS_HEADER)
            if provided_token is None or not hmac.compare_digest(
                expected_token, provided_token
            ):
                raise HTTPException(
                    status_code=403,
                    detail="Live access token required.",
                )
        rate_limiter = app.state.run_rate_limiter
        if rate_limiter is not None and not rate_limiter.allow():
            raise HTTPException(
                status_code=429,
                detail="Too many run creation requests; retry later.",
            )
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
