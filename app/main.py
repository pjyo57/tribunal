from __future__ import annotations

import hmac
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import (
    DEFAULT_API_MAX_CONCURRENT_DELIBERATIONS,
    DEFAULT_API_MAX_QUEUED_DELIBERATIONS,
)
from app.model_assignments import (
    DEFAULT_VERSION1_MODEL,
    DEFAULT_VERSION2_MODELS,
    ModelAssignmentError,
    default_version2_models,
    resolve_model_assignments,
)
from app.rate_limit import (
    BoundedConcurrencyLimiter,
    DeliberationCapacityError,
    SlidingWindowRateLimiter,
)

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
from app.provision_assets import provision_assets_if_configured
from app.schemas import CaseSummary, ChargeSheet, RunCreateRequest, RunRecord
from app.storage import SQLiteStorage, sanitize_error

ROOT_DIR = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT_DIR / "frontend"

MAX_REQUEST_BYTES = 1_000_000

LIVE_ACCESS_HEADER = "X-Tribunal-Live-Access"

_BODY_METHODS = ("POST", "PUT", "PATCH", "DELETE")


class _RequestSizeLimitMiddleware:
    """Reject requests whose actual body size exceeds the limit.

    Buffered reading also covers chunked requests without a Content-Length
    header. The buffered body is replayed to the application.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self, scope: Scope, receive: Receive, send: Send
    ) -> None:
        if scope["type"] != "http" or scope["method"] not in _BODY_METHODS:
            await self.app(scope, receive, send)
            return
        for name, value in scope.get("headers", []):
            if name != b"content-length":
                continue
            try:
                declared_size = int(value.decode("ascii", "replace"))
            except ValueError:
                declared_size = None
            if declared_size is not None and declared_size > MAX_REQUEST_BYTES:
                response = JSONResponse(
                    status_code=413,
                    content={"detail": "Request body too large."},
                )
                await response(scope, receive, send)
                return
            break

        chunks: list[bytes] = []
        total = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            total += len(chunk)
            if total > MAX_REQUEST_BYTES:
                response = JSONResponse(
                    status_code=413,
                    content={"detail": "Request body too large."},
                )
                await response(scope, receive, send)
                return
            chunks.append(chunk)
            if not message.get("more_body", False):
                break

        full_body = b"".join(chunks)
        replayed = False

        async def replay_receive() -> dict[str, Any]:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {
                    "type": "http.request",
                    "body": full_body,
                    "more_body": False,
                }
            return {"type": "http.disconnect"}

        await self.app(scope, replay_receive, send)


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
    if asset_loader is None:
        resolved_asset_dir = (
            asset_dir
            if asset_dir is not None
            else getattr(config, "asset_dir", None)
        )
        if asset_dir is None:
            provision_assets_if_configured(
                getattr(config, "asset_archive_file", None),
                resolved_asset_dir,
            )
        loader = AssetLoader(resolved_asset_dir)
    else:
        loader = asset_loader
    storage = SQLiteStorage(db_path)
    if llm_client is None:
        from app.llm_client import build_llm_client

        resolved_client = build_llm_client(mode=mode, config=config)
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
    app.state.deliberation_limiter = BoundedConcurrencyLimiter(
        getattr(
            config,
            "api_max_concurrent_deliberations",
            DEFAULT_API_MAX_CONCURRENT_DELIBERATIONS,
        ),
        getattr(
            config,
            "api_max_queued_deliberations",
            DEFAULT_API_MAX_QUEUED_DELIBERATIONS,
        ),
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

    @app.get("/api/tribunal-config")
    async def tribunal_config() -> dict[str, Any]:
        settings = getattr(config, "llm_settings", None)
        version1_model = getattr(settings, "version1_model", None)
        if not isinstance(version1_model, str) or not version1_model.strip():
            version1_model = DEFAULT_VERSION1_MODEL
        version2_models = default_version2_models()
        configured_v2 = getattr(settings, "version2_models", None)
        if isinstance(configured_v2, dict):
            for agent_id in DEFAULT_VERSION2_MODELS:
                value = configured_v2.get(agent_id)
                if isinstance(value, str) and value.strip():
                    version2_models[agent_id] = value.strip()
        participant_ids = list(DEFAULT_VERSION2_MODELS)
        try:
            version1_assignments = resolve_model_assignments(
                "version_1",
                participant_ids,
                version1_model=version1_model,
                version2_models=version2_models,
            )
            version2_assignments = resolve_model_assignments(
                "version_2",
                participant_ids,
                version1_model=version1_model,
                version2_models=version2_models,
            )
        except ModelAssignmentError as exc:
            raise HTTPException(
                status_code=503,
                detail="Tribunal model configuration is invalid.",
            ) from exc
        return {
            "default_version": "version_1",
            "execution_mode": orchestrator.execution_mode,
            "versions": [
                {
                    "version": "version_1",
                    "label": "Version 1",
                    "description": "One LLM plays all seven participants.",
                    "model_assignments": version1_assignments,
                },
                {
                    "version": "version_2",
                    "label": "Version 2",
                    "description": "Each participant is played by a different LLM.",
                    "model_assignments": version2_assignments,
                },
            ],
        }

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
        limiter = app.state.deliberation_limiter
        try:
            await limiter.acquire()
        except DeliberationCapacityError as exc:
            raise HTTPException(
                status_code=429,
                detail="Too many simultaneous runs; retry later.",
            ) from exc
        try:
            return await orchestrator.run(
                charge_sheet, assets, version=request.version
            )
        except ModelAssignmentError as exc:
            raise HTTPException(
                status_code=503,
                detail="Tribunal model configuration is invalid.",
            ) from exc
        finally:
            await limiter.release()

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
