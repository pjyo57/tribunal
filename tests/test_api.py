from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.llm_client import LLMClientError, MockLLMClient, UnsupportedExecutionModeError
from app.main import create_app
from conftest import CASE_ID, RecordingLLMClient

AGGREGATION_KEYS = {
    "aggregated_verdict",
    "consensus",
    "final_judgment",
    "final_verdict",
    "majority_verdict",
    "ranking",
    "vote_tally",
    "votes",
}


def _client(synthetic_asset_dir: Path, tmp_path: Path, llm_client=None) -> TestClient:
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "api_test.db",
        llm_client=llm_client,
    )
    return TestClient(app)


def test_health_and_case_endpoints(synthetic_asset_dir: Path, tmp_path: Path) -> None:
    with _client(synthetic_asset_dir, tmp_path) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "execution_mode": "mock"}

        response = client.get("/api/cases")
        assert response.status_code == 200
        cases = response.json()
        assert len(cases) == 1
        assert cases[0]["case_id"] == CASE_ID

        response = client.get(f"/api/cases/{CASE_ID}")
        assert response.status_code == 200
        assert response.json()["case_id"] == CASE_ID
        assert response.json()["allowed_verdicts"] == [
            "JUSTIFIED",
            "NOT JUSTIFIED",
        ]

        assert client.get("/api/cases/UNKNOWN").status_code == 404


def test_openapi_docs_exposed(synthetic_asset_dir: Path, tmp_path: Path) -> None:
    with _client(synthetic_asset_dir, tmp_path) as client:
        assert client.get("/docs").status_code == 200
        openapi = client.get("/openapi.json")
        assert openapi.status_code == 200
        assert "/api/runs" in openapi.json()["paths"]


def test_api_mock_run_success_and_retrieval(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    with _client(synthetic_asset_dir, tmp_path) as client:
        response = client.post("/api/runs", json={"case_id": CASE_ID})
        assert response.status_code == 201
        body = response.json()
        assert body["status"] == "completed"
        assert body["execution_mode"] == "mock"
        assert len(body["advocates"]) == 4
        assert len(body["judges"]) == 3
        assert all(agent["status"] == "succeeded" for agent in body["advocates"])
        assert all(agent["status"] == "succeeded" for agent in body["judges"])
        assert AGGREGATION_KEYS.isdisjoint(body.keys())
        run_id = body["run_id"]

        response = client.get(f"/api/runs/{run_id}")
        assert response.status_code == 200
        assert response.json()["run_id"] == run_id
        assert response.json()["status"] == "completed"

        response = client.get("/api/runs")
        assert response.status_code == 200
        listed = response.json()
        assert len(listed) == 1
        assert listed[0]["run_id"] == run_id


def test_api_accepts_submitted_charge_sheet_snapshot(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    with _client(synthetic_asset_dir, tmp_path) as client:
        charge_sheet = client.get(f"/api/cases/{CASE_ID}").json()
        charge_sheet["agreed_factual_record"][0]["text"] = (
            "API_SUBMITTED_SNAPSHOT_MARKER: supplied by request."
        )
        recorder = RecordingLLMClient()
        app = create_app(
            asset_dir=synthetic_asset_dir,
            db_path=tmp_path / "api_snapshot.db",
            llm_client=recorder,
        )
    with TestClient(app) as client:
        response = client.post("/api/runs", json={"charge_sheet": charge_sheet})
        assert response.status_code == 201
        body = response.json()
        assert body["charge_sheet"]["agreed_factual_record"][0]["text"].startswith(
            "API_SUBMITTED_SNAPSHOT_MARKER"
        )
        assert len(recorder.calls) == 7
        assert all(
            "API_SUBMITTED_SNAPSHOT_MARKER" in call["text"]
            for call in recorder.calls
        )


def test_api_run_can_return_recorded_failures(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    from app.llm_client import MockLLMClient

    recorder = RecordingLLMClient(MockLLMClient(fail_agents={"judge_c"}))
    with _client(synthetic_asset_dir, tmp_path, recorder) as client:
        response = client.post("/api/runs", json={"case_id": CASE_ID})
        assert response.status_code == 201
        body = response.json()
        assert body["status"] == "incomplete"
        failed = [judge for judge in body["judges"] if judge["status"] == "failed"]
        assert len(failed) == 1
        assert failed[0]["agent_id"] == "judge_c"
        assert failed[0]["output"] is None
        assert failed[0]["error"]


def test_api_error_cases(synthetic_asset_dir: Path, tmp_path: Path) -> None:
    with _client(synthetic_asset_dir, tmp_path) as client:
        assert client.post("/api/runs", json={}).status_code == 422
        assert (
            client.post("/api/runs", json={"case_id": "UNKNOWN"}).status_code
            == 404
        )

        bad_sheet = client.get(f"/api/cases/{CASE_ID}").json()
        bad_sheet["allowed_verdicts"] = ["JUSTIFIED"]
        response = client.post("/api/runs", json={"charge_sheet": bad_sheet})
        assert response.status_code == 422

        bad_sheet = client.get(f"/api/cases/{CASE_ID}").json()
        bad_sheet["agreed_factual_record"] = []
        response = client.post("/api/runs", json={"charge_sheet": bad_sheet})
        assert response.status_code == 422

        sheet = client.get(f"/api/cases/{CASE_ID}").json()
        response = client.post(
            "/api/runs",
            json={"case_id": "OTHER-CASE", "charge_sheet": sheet},
        )
        assert response.status_code == 422

        assert client.get("/api/runs/does-not-exist").status_code == 404


def test_api_clear_configuration_error_for_missing_assets(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "missing_assets"
    app = create_app(
        asset_dir=missing,
        db_path=tmp_path / "missing_assets.db",
    )
    with TestClient(app) as client:
        response = client.get("/api/cases")
        assert response.status_code == 503
        assert "does not exist" in response.json()["detail"]
        response = client.get(f"/api/cases/{CASE_ID}")
        assert response.status_code == 503
        assert "does not exist" in response.json()["detail"]


def test_mock_mode_works_without_api_credentials(
    synthetic_asset_dir: Path,
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "mock")
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "no_credentials.db",
    )
    with TestClient(app) as client:
        response = client.post("/api/runs", json={"case_id": CASE_ID})
        assert response.status_code == 201
        assert response.json()["status"] == "completed"
        assert response.json()["execution_mode"] == "mock"


def test_api_persists_partial_failed_runs(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    recorder = RecordingLLMClient(
        MockLLMClient(fail_agents={"advocate_def_one"})
    )
    with _client(synthetic_asset_dir, tmp_path, recorder) as client:
        response = client.post("/api/runs", json={"case_id": CASE_ID})
        assert response.status_code == 201
        body = response.json()
        assert body["status"] == "failed"
        assert all(judge["status"] == "pending" for judge in body["judges"])
        run_id = body["run_id"]
        stored = client.get(f"/api/runs/{run_id}")
        assert stored.status_code == 200
        assert stored.json()["status"] == "failed"
        assert sum(
            agent["status"] == "succeeded"
            for agent in stored.json()["advocates"]
        ) == 3


def test_api_errors_do_not_expose_internal_asset_paths(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    missing = tmp_path / "private_secret_asset_directory"
    app = create_app(asset_dir=missing, db_path=tmp_path / "missing.db")
    with TestClient(app) as client:
        for path in ("/api/cases", f"/api/cases/{CASE_ID}"):
            response = client.get(path)
            assert response.status_code == 503
            detail = response.json()["detail"]
            assert "does not exist" in detail
            assert str(tmp_path) not in detail
            assert "private_secret_asset_directory" not in detail

    broken_dir = tmp_path / "broken_assets_private_location"
    broken_dir.mkdir()
    from conftest import write_synthetic_assets

    write_synthetic_assets(broken_dir)
    (broken_dir / "formats" / "judge_output_format.json").unlink()
    app = create_app(asset_dir=broken_dir, db_path=tmp_path / "broken.db")
    with TestClient(app) as client:
        response = client.get(f"/api/cases/{CASE_ID}")
        assert response.status_code == 503
        detail = response.json()["detail"]
        assert str(tmp_path) not in detail
        assert "broken_assets_private_location" not in detail
        assert "judge_output_format.json" not in detail


def test_api_invalid_case_identifier_is_graceful(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    with _client(synthetic_asset_dir, tmp_path) as client:
        for bad_id in ("BAD.ID", "BAD%20ID", "..%2Fsecret"):
            response = client.get(f"/api/cases/{bad_id}")
            assert response.status_code in {400, 404}
            detail = response.json()["detail"]
            assert str(synthetic_asset_dir) not in detail
            assert "Traceback" not in detail


def test_api_validation_errors_do_not_echo_secret_input(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    with _client(synthetic_asset_dir, tmp_path) as client:
        sheet = client.get(f"/api/cases/{CASE_ID}").json()
        sheet["extra_secret"] = "Authorization: Bearer SUPER_SECRET_VALUE"
        response = client.post("/api/runs", json={"charge_sheet": sheet})
        assert response.status_code == 422
        assert "SUPER_SECRET_VALUE" not in response.text
        assert response.json()["detail"] == "Invalid request data"
        assert response.json()["errors"]


def test_api_unexpected_error_is_sanitized(
    synthetic_asset_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "unexpected_error.db",
    )

    async def boom(*args, **kwargs):
        del args, kwargs
        raise RuntimeError(
            "Traceback /home/private/path Authorization: Bearer SUPER_SECRET_TOKEN"
        )

    monkeypatch.setattr(app.state.orchestrator, "run", boom)
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.post("/api/runs", json={"case_id": CASE_ID})
        assert response.status_code == 500
        detail = response.json()["detail"]
        assert "Traceback" not in detail
        assert "SUPER_SECRET_TOKEN" not in detail
        assert "/home/private/path" not in detail
        assert "Internal server error" in detail


def test_unsupported_modes_are_rejected_not_replaced_with_mock(
    synthetic_asset_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "live")
    with pytest.raises(LLMClientError):
        create_app(
            asset_dir=synthetic_asset_dir,
            db_path=tmp_path / "unsupported_mode.db",
        )

    class _UnsupportedModeClient(MockLLMClient):
        execution_mode = "unspecified"
        model_configuration = {"provider": "fake", "mode": "unspecified", "model": "x"}

    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "mock")
    with pytest.raises(UnsupportedExecutionModeError):
        create_app(
            asset_dir=synthetic_asset_dir,
            db_path=tmp_path / "unsupported_client.db",
            llm_client=_UnsupportedModeClient(),
        )
