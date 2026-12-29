from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.llm_client import LLMClientError, MockLLMClient
from app.main import create_app
from conftest import CASE_ID

HEADER = {"X-Tribunal-Live-Access": "synthetic-access-token"}


def _live_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "synthetic-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "synthetic/model")
    monkeypatch.setenv("TRIBUNAL_LIVE_ACCESS_TOKEN", "synthetic-access-token")


def test_live_mode_without_access_token_is_rejected(
    synthetic_asset_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.config.env_file_path", lambda: None)
    _live_env(monkeypatch)
    monkeypatch.delenv("TRIBUNAL_LIVE_ACCESS_TOKEN", raising=False)
    with pytest.raises(LLMClientError):
        create_app(
            asset_dir=synthetic_asset_dir,
            db_path=tmp_path / "live_missing.db",
        )


def test_live_api_access_token_gate(
    synthetic_asset_dir: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _live_env(monkeypatch)
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "live_gate.db",
        llm_client=MockLLMClient(),
    )
    with TestClient(app) as client:
        response = client.post("/api/runs", json={"case_id": CASE_ID})
        assert response.status_code == 403
        response = client.post(
            "/api/runs", json={"case_id": CASE_ID}, headers={"X-Tribunal-Live-Access": "wrong"}
        )
        assert response.status_code == 403
        response = client.post(
            "/api/runs", json={"case_id": CASE_ID}, headers=HEADER
        )
        assert response.status_code == 201
        assert response.json()["status"] == "completed"


def test_live_api_rate_limit(
    synthetic_asset_dir: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _live_env(monkeypatch)
    monkeypatch.setenv("TRIBUNAL_API_MAX_RUNS_PER_WINDOW", "1")
    monkeypatch.setenv("TRIBUNAL_API_RATE_WINDOW_SECONDS", "1")
    monkeypatch.setattr("app.config.env_file_path", lambda: None)
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "live_rate.db",
        llm_client=MockLLMClient(),
    )
    with TestClient(app) as client:
        first = client.post(
            "/api/runs", json={"case_id": CASE_ID}, headers=HEADER
        )
        assert first.status_code == 201
        second = client.post(
            "/api/runs", json={"case_id": CASE_ID}, headers=HEADER
        )
        assert second.status_code == 429


def test_request_body_size_is_bounded(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "size.db",
    )
    with TestClient(app) as client:
        response = client.post(
            "/api/runs",
            json={"case_id": CASE_ID, "padding": "x" * 1_100_000},
        )
        assert response.status_code == 413


def test_live_access_token_is_not_embedded_in_frontend_or_responses(
    synthetic_asset_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _live_env(monkeypatch)
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "token.db",
        llm_client=MockLLMClient(),
    )
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert "synthetic-access-token" not in response.text
        frontend = client.get("/app.js")
        assert frontend.status_code == 200
        assert "synthetic-access-token" not in frontend.text
