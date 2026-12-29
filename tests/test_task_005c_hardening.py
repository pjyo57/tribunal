from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import ConfigError, load_config
from app.main import (
    MAX_REQUEST_BYTES,
    _RequestSizeLimitMiddleware,
    create_app,
)
from app.llm_client import MockLLMClient
from app.orchestrator import TribunalOrchestrator
from app.rate_limit import BoundedConcurrencyLimiter, DeliberationCapacityError
from app.storage import SQLiteStorage
from conftest import CASE_ID, RecordingLLMClient
from test_live_orchestrator import (
    FakeOpenRouterTransport,
    _chat_completion_response,
    make_live_client,
    synthetic_advocate_payload,
    synthetic_judge_payload,
)


def _run(coro):
    return asyncio.run(coro)


class _SlowMockClient(MockLLMClient):
    async def complete(self, request):
        await asyncio.sleep(0.01)
        return await super().complete(request)


def test_overlapping_runs_do_not_mix_observations_and_clean_up(
    case_assets, storage: SQLiteStorage
) -> None:
    client = _SlowMockClient()
    orchestrator = TribunalOrchestrator(client, storage)

    async def go():
        return await asyncio.gather(
            orchestrator.run(case_assets.charge_sheet, case_assets),
            orchestrator.run(case_assets.charge_sheet, case_assets),
        )

    first, second = _run(go())
    assert first.run_id != second.run_id
    for record in (first, second):
        assert record.observability is not None
        assert all(
            observation.run_id == record.run_id
            for observation in record.observability.values()
        )
        assert client.get_observation(
            next(iter(record.observability)), run_id=record.run_id
        ) is None
    assert client.get_observation(
        next(iter(first.observability)), run_id=second.run_id
    ) is None


class _OneSlowJudgeTransport(httpx.BaseTransport):
    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        text = "\n".join(message["content"] for message in body["messages"])
        if "UNIQUE_JUDGE_MARKER_judge_c" in text:
            await asyncio.sleep(1.0)
        fact_ids = re.findall(r'"fact_id"\s*:\s*"([^"]+)"', text)
        if "independent advocate in the Tribunal" in text:
            side = "prosecution" if '"side": "prosecution"' in text else "defense"
            payload = synthetic_advocate_payload("synthetic_advocate", side, fact_ids)
        else:
            payload = synthetic_judge_payload()
        return _chat_completion_response(json.dumps(payload))


def test_hard_deliberation_deadline_preserves_completed_judge_outputs(
    case_assets, storage: SQLiteStorage
) -> None:
    client = make_live_client(
        _OneSlowJudgeTransport(),
        max_concurrency=4,
        max_retries=0,
        timeout=5.0,
        total_time_budget=0.15,
    )
    record = _run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )
    assert record.status == "incomplete"
    failed = [judge for judge in record.judges if judge.status == "failed"]
    succeeded = [judge for judge in record.judges if judge.status == "succeeded"]
    assert len(failed) == 1
    assert len(succeeded) == 2
    assert all(judge.output is not None for judge in succeeded)
    assert failed[0].output is None
    assert "time budget" in (failed[0].error or "").lower()
    assert record.observability is not None
    failed_obs = record.observability[failed[0].agent_id]
    assert failed_obs.failure_category == "time_budget_exceeded"


class _MissingActualModelTransport(FakeOpenRouterTransport):
    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        response = await super().handle_async_request(request)
        payload = response.json()
        payload.pop("model", None)
        return httpx.Response(200, json=payload)


def test_actual_model_mismatch_and_missing_metadata_are_reported(
    case_assets, storage: SQLiteStorage
) -> None:
    mismatching = make_live_client(FakeOpenRouterTransport())
    record = _run(
        TribunalOrchestrator(mismatching, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )
    assert record.model_diversity is not None
    assert len(record.model_diversity.actual_model_mismatches) == 7
    assert record.model_diversity.actual_all_distinct is False
    assert all(
        observation.model_mismatch is True
        for observation in (record.observability or {}).values()
    )

    missing = make_live_client(_MissingActualModelTransport())
    missing_record = _run(
        TribunalOrchestrator(missing, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )
    assert missing_record.model_diversity is not None
    assert len(missing_record.model_diversity.actual_metadata_missing_agents) == 7
    assert missing_record.model_diversity.actual_model_mismatches == []
    assert missing_record.model_diversity.actual_all_distinct is None
    assert all(
        observation.actual_model is None
        and observation.model_mismatch is None
        for observation in (missing_record.observability or {}).values()
    )


def test_chunked_request_without_content_length_is_rejected_by_actual_size() -> None:
    called = False

    async def inner(scope, receive, send):
        nonlocal called
        called = True
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    app = _RequestSizeLimitMiddleware(inner)
    chunks = [b"x" * 400_000, b"y" * 400_000, b"z" * 400_000]
    index = 0

    async def receive():
        nonlocal index
        if index >= len(chunks):
            return {"type": "http.disconnect"}
        chunk = chunks[index]
        index += 1
        return {
            "type": "http.request",
            "body": chunk,
            "more_body": index < len(chunks),
        }

    sent = []

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/runs",
        "headers": [],
    }
    _run(app(scope, receive, send))
    assert not called
    assert sent[0]["status"] == 413
    body = b"".join(
        message.get("body", b"")
        for message in sent
        if message["type"] == "http.response.body"
    )
    assert b"Request body too large" in body
    assert sum(len(chunk) for chunk in chunks) > MAX_REQUEST_BYTES


def test_chunked_request_at_limit_is_replayed_to_application() -> None:
    received = []

    async def inner(scope, receive, send):
        body = b""
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                break
            body += message.get("body", b"")
            if not message.get("more_body", False):
                break
        received.append(body)
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    app = _RequestSizeLimitMiddleware(inner)
    first = b"a" * 100
    second = b"b" * 50
    messages = [
        {"type": "http.request", "body": first, "more_body": True},
        {"type": "http.request", "body": second, "more_body": False},
    ]

    async def receive():
        return messages.pop(0)

    async def send(message):
        return None

    scope = {"type": "http", "method": "POST", "path": "/api/runs", "headers": []}
    _run(app(scope, receive, send))
    assert received == [first + second]


def test_charge_sheet_input_sizes_are_bounded(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "bounds.db",
    )
    with TestClient(app) as client:
        sheet = client.get(f"/api/cases/{CASE_ID}").json()
        sheet["agreed_factual_record"] = [
            {"fact_id": f"F-{index}", "text": "bounded fact"}
            for index in range(101)
        ]
        response = client.post("/api/runs", json={"charge_sheet": sheet})
        assert response.status_code == 422
        sheet = client.get(f"/api/cases/{CASE_ID}").json()
        sheet["agreed_factual_record"][0]["text"] = "x" * 4001
        response = client.post("/api/runs", json={"charge_sheet": sheet})
        assert response.status_code == 422


def test_create_app_uses_one_consistent_configured_paths(
    synthetic_asset_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.config.env_file_path", lambda: None)
    db_path = tmp_path / "configured.db"
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "mock")
    monkeypatch.setenv("TRIBUNAL_ASSET_DIR", str(synthetic_asset_dir))
    monkeypatch.setenv("TRIBUNAL_DB_PATH", str(db_path))
    app = create_app()
    with TestClient(app) as client:
        response = client.post("/api/runs", json={"case_id": CASE_ID})
        assert response.status_code == 201
    assert db_path.is_file()


class _BlockingMockClient(MockLLMClient):
    def __init__(self, entered: asyncio.Event, release: asyncio.Event) -> None:
        super().__init__()
        self.entered = entered
        self.release = release
        self.call_count = 0

    async def complete(self, request):
        self.call_count += 1
        self.entered.set()
        await self.release.wait()
        return await super().complete(request)


def test_api_rejects_excess_simultaneous_runs_without_provider_calls(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    async def scenario() -> None:
        entered = asyncio.Event()
        release = asyncio.Event()
        client = _BlockingMockClient(entered, release)
        app = create_app(
            asset_dir=synthetic_asset_dir,
            db_path=tmp_path / "capacity.db",
            llm_client=client,
        )
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://tribunal.test"
        ) as api:
            first_task = asyncio.create_task(
                api.post("/api/runs", json={"case_id": CASE_ID})
            )
            await asyncio.wait_for(entered.wait(), timeout=2.0)
            second = await api.post("/api/runs", json={"case_id": CASE_ID})
            assert second.status_code == 429
            assert "simultaneous" in second.text.lower()
            release.set()
            first = await first_task
            assert first.status_code == 201
            assert client.call_count == 7

    _run(scenario())


def test_bounded_concurrency_limiter_bounds_queue() -> None:
    async def scenario() -> None:
        limiter = BoundedConcurrencyLimiter(max_active=1, max_queued=1)
        await limiter.acquire()
        queued = asyncio.create_task(limiter.acquire())
        await asyncio.sleep(0)
        assert limiter.active == 1
        assert limiter.waiting == 1
        with pytest.raises(DeliberationCapacityError):
            await limiter.acquire()
        await limiter.release()
        await queued
        assert limiter.active == 1
        await limiter.release()
        assert limiter.active == 0

    _run(scenario())


def test_retry_and_queue_configuration_bounds_and_error_sanitization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.config.env_file_path", lambda: None)
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "mock")
    cases = [
        ("TRIBUNAL_LLM_MAX_RETRIES", "11"),
        ("TRIBUNAL_LLM_BACKOFF_BASE_DELAY", "61"),
        ("TRIBUNAL_LLM_BACKOFF_MULTIPLIER", "11"),
        ("TRIBUNAL_LLM_TOTAL_TIME_BUDGET", "3601"),
        ("TRIBUNAL_LLM_MAX_COMPLETION_TOKENS", "1000001"),
        ("TRIBUNAL_API_MAX_CONCURRENT_RUNS", "129"),
        ("TRIBUNAL_API_MAX_QUEUED_RUNS", "1025"),
    ]
    for name, value in cases:
        with monkeypatch.context() as scoped:
            scoped.setenv(name, value)
            with pytest.raises(ConfigError) as exc:
                load_config()
            assert value not in str(exc.value)
    for name in ("TRIBUNAL_LLM_TIMEOUT", "TRIBUNAL_LLM_MAX_RETRIES"):
        raw = "raw-invalid-value-must-not-echo"
        with monkeypatch.context() as scoped:
            scoped.setenv(name, raw)
            with pytest.raises(ConfigError) as exc:
                load_config()
            assert raw not in str(exc.value)
