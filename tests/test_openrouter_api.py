from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.llm_client import LLMClientError
from app.main import create_app
from test_live_orchestrator import FakeOpenRouterTransport, make_live_client

CASE_ID = "SYNTH-CASE-001"


def test_live_mode_api_run(
    synthetic_asset_dir: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "synthetic-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "synthetic/model")
    monkeypatch.setenv("TRIBUNAL_LIVE_ACCESS_TOKEN", "synthetic-access-token")
    transport = FakeOpenRouterTransport()
    client = make_live_client(transport)
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "live_api.db",
        llm_client=client,
    )
    with TestClient(app) as api_client:
        health = api_client.get("/health")
        assert health.status_code == 200
        assert health.json()["execution_mode"] == "live"

        response = api_client.post(
            "/api/runs",
            json={"case_id": CASE_ID},
            headers={"X-Tribunal-Live-Access": "synthetic-access-token"},
        )
        assert response.status_code == 201
        body = response.json()
        assert body["execution_mode"] == "live"
        assert body["status"] == "completed"
        assert body["observability"] is not None
        assert len(body["observability"]) == 7
        for observation in body["observability"].values():
            assert observation["execution_mode"] == "live"
            assert observation["failure_category"] is None
        assert len(transport.requests) == 7


def test_openrouter_mode_without_credentials_is_rejected(
    synthetic_asset_dir: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "openrouter")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)
    monkeypatch.setattr("app.config.env_file_path", lambda: None)
    with pytest.raises(LLMClientError):
        create_app(
            asset_dir=synthetic_asset_dir,
            db_path=tmp_path / "live_missing.db",
        )
