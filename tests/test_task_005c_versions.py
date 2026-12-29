from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import ConfigError, load_config
from app.llm_client import LLMClientError, MockLLMClient
from app.main import create_app
from app.model_assignments import (
    DEFAULT_VERSION1_MODEL,
    DEFAULT_VERSION2_MODELS,
    ModelAssignmentError,
    default_version2_models,
    resolve_model_assignments,
)
from app.orchestrator import TribunalOrchestrator
from app.schemas import RunRecord
from app.storage import SQLiteStorage
from conftest import RecordingLLMClient


def _run(coro):
    return asyncio.run(coro)


def _agent_ids(case_assets) -> list[str]:
    return [p.agent_id for p in case_assets.advocates] + [
        p.agent_id for p in case_assets.judges
    ]


def _synthetic_v2_models(case_assets) -> dict[str, str]:
    ids = _agent_ids(case_assets)
    return {agent_id: f"synthetic/v2-model-{index}" for index, agent_id in enumerate(ids, 1)}


def _set_synthetic_v2_env(monkeypatch: pytest.MonkeyPatch, case_assets) -> None:
    for agent_id, model in _synthetic_v2_models(case_assets).items():
        monkeypatch.setenv(f"TRIBUNAL_VERSION2_MODEL_{agent_id.upper()}", model)


def test_version1_uses_one_shared_requested_model_for_all_seven(
    case_assets, storage: SQLiteStorage
) -> None:
    client = RecordingLLMClient(
        MockLLMClient(version1_model="synthetic/shared-model")
    )
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets, version="version_1"))

    assert record.version == "version_1"
    assert len(client.calls) == 7
    assert {call["model"] for call in client.calls} == {"synthetic/shared-model"}
    assert set(record.model_assignments.values()) == {"synthetic/shared-model"}
    assert record.observability is not None
    assert {obs.requested_model for obs in record.observability.values()} == {
        "synthetic/shared-model"
    }
    assert all(obs.execution_mode == "mock" for obs in record.observability.values())
    assert all(obs.actual_model is None for obs in record.observability.values())
    assert record.model_diversity is not None
    assert record.model_diversity.configured_all_distinct is False
    assert record.model_diversity.actual_all_distinct is None
    assert len(record.model_diversity.actual_metadata_missing_agents) == 7


def test_version2_uses_seven_distinct_requested_models(
    case_assets, storage: SQLiteStorage
) -> None:
    models = _synthetic_v2_models(case_assets)
    client = RecordingLLMClient(MockLLMClient(version2_models=models))
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets, version="version_2"))

    assert record.version == "version_2"
    assert len(client.calls) == 7
    assert {call["model"] for call in client.calls} == set(models.values())
    assert len({call["model"] for call in client.calls}) == 7
    assert record.model_assignments == models
    assert record.model_diversity is not None
    assert record.model_diversity.configured_distinct_model_count == 7
    assert record.model_diversity.configured_all_distinct is True
    assert record.observability is not None
    assert {
        obs.requested_model for obs in record.observability.values()
    } == set(models.values())
    assert {obs.actual_model for obs in record.observability.values()} == {None}


def test_version2_default_assignments_are_complete_and_distinct() -> None:
    models = default_version2_models()
    agent_ids = list(DEFAULT_VERSION2_MODELS)
    resolved = resolve_model_assignments(
        "version_2",
        agent_ids,
        version1_model=DEFAULT_VERSION1_MODEL,
        version2_models=models,
    )
    assert len(resolved) == 7
    assert len(set(resolved.values())) == 7


def test_invalid_or_duplicate_model_assignments_are_rejected() -> None:
    ids = list(DEFAULT_VERSION2_MODELS)
    models = default_version2_models()
    incomplete = dict(models)
    incomplete.pop(ids[0])
    with pytest.raises(ModelAssignmentError):
        resolve_model_assignments(
            "version_2",
            ids,
            version1_model=DEFAULT_VERSION1_MODEL,
            version2_models=incomplete,
        )
    duplicate = dict(models)
    duplicate[ids[1]] = duplicate[ids[0]]
    with pytest.raises(ModelAssignmentError):
        resolve_model_assignments(
            "version_2",
            ids,
            version1_model=DEFAULT_VERSION1_MODEL,
            version2_models=duplicate,
        )
    with pytest.raises(ModelAssignmentError):
        resolve_model_assignments(
            "version_3",
            ids,
            version1_model=DEFAULT_VERSION1_MODEL,
            version2_models=models,
        )


def test_both_versions_preserve_identical_prompts_and_workflow(
    case_assets, storage: SQLiteStorage
) -> None:
    v1_client = RecordingLLMClient(
        MockLLMClient(version1_model="synthetic/shared-model")
    )
    models = _synthetic_v2_models(case_assets)
    v2_client = RecordingLLMClient(MockLLMClient(version2_models=models))
    v1 = _run(
        TribunalOrchestrator(v1_client, storage).run(
            case_assets.charge_sheet, case_assets, version="version_1"
        )
    )
    v2 = _run(
        TribunalOrchestrator(v2_client, storage).run(
            case_assets.charge_sheet, case_assets, version="version_2"
        )
    )

    assert [call["agent_id"] for call in v1_client.calls] == [
        call["agent_id"] for call in v2_client.calls
    ] or sorted(
        call["agent_id"] for call in v1_client.calls
    ) == sorted(call["agent_id"] for call in v2_client.calls)
    v1_by_agent = {call["agent_id"]: call for call in v1_client.calls}
    v2_by_agent = {call["agent_id"]: call for call in v2_client.calls}
    assert set(v1_by_agent) == set(v2_by_agent)
    for agent_id in v1_by_agent:
        assert v1_by_agent[agent_id]["messages"] == v2_by_agent[agent_id]["messages"]
        assert v1_by_agent[agent_id]["role"] == v2_by_agent[agent_id]["role"]
    assert [agent.status for agent in v1.advocates] == [
        agent.status for agent in v2.advocates
    ]
    assert [agent.status for agent in v1.judges] == [
        agent.status for agent in v2.judges
    ]
    assert [agent.output.model_dump() if agent.output else None for agent in v1.judges] == [
        agent.output.model_dump() if agent.output else None for agent in v2.judges
    ]


def test_version_and_assignments_survive_persistence_and_retrieval(
    case_assets, storage: SQLiteStorage
) -> None:
    models = _synthetic_v2_models(case_assets)
    client = RecordingLLMClient(MockLLMClient(version2_models=models))
    record = _run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets, version="version_2"
        )
    )
    stored = storage.get_run(record.run_id)
    assert stored is not None
    assert stored.version == "version_2"
    assert stored.model_assignments == models
    assert stored.model_diversity == record.model_diversity
    assert stored.observability == record.observability


def test_legacy_records_without_version_fields_remain_readable(
    case_assets, storage: SQLiteStorage
) -> None:
    client = RecordingLLMClient()
    record = _run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )
    legacy_data = record.model_dump(mode="json")
    for key in (
        "version",
        "model_assignments",
        "model_diversity",
        "observability",
    ):
        legacy_data.pop(key, None)
    legacy = RunRecord.model_validate(json.loads(json.dumps(legacy_data)))
    assert legacy.version == "version_1"
    assert legacy.model_assignments == {}
    assert legacy.model_diversity is None
    assert legacy.observability is None


def test_env_model_overrides_reject_duplicate_official_assignments(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.config.env_file_path", lambda: None)
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "mock")
    monkeypatch.setenv("TRIBUNAL_VERSION1_MODEL", "synthetic/v1")
    monkeypatch.setenv("TRIBUNAL_VERSION2_MODEL_JON_SNOW", "synthetic/same")
    monkeypatch.setenv("TRIBUNAL_VERSION2_MODEL_TYRION_LANNISTER", "synthetic/same")
    with pytest.raises(ConfigError):
        load_config()


def test_api_version_selection_validation_and_persistence(
    synthetic_asset_dir: Path,
    tmp_path: Path,
    case_assets,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.config.env_file_path", lambda: None)
    _set_synthetic_v2_env(monkeypatch, case_assets)
    models = _synthetic_v2_models(case_assets)
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "versions.db",
    )
    with TestClient(app) as client:
        config_response = client.get("/api/tribunal-config")
        assert config_response.status_code == 200
        config_body = config_response.json()
        assert {v["version"] for v in config_body["versions"]} == {
            "version_1",
            "version_2",
        }
        v2_config = next(
            v for v in config_body["versions"] if v["version"] == "version_2"
        )
        assert len(set(v2_config["model_assignments"].values())) == 7

        invalid = client.post(
            "/api/runs",
            json={"version": "version_3", "case_id": "SYNTH-CASE-001"},
        )
        assert invalid.status_code == 422
        client_model = client.post(
            "/api/runs",
            json={
                "version": "version_2",
                "case_id": "SYNTH-CASE-001",
                "model_assignments": models,
            },
        )
        assert client_model.status_code == 422

        response = client.post(
            "/api/runs",
            json={"version": "version_2", "case_id": "SYNTH-CASE-001"},
        )
        assert response.status_code == 201
        body = response.json()
        assert body["version"] == "version_2"
        assert body["model_assignments"] == models
        assert len(set(body["model_assignments"].values())) == 7
        assert body["execution_mode"] == "mock"
        assert len(body["observability"]) == 7
        assert {
            obs["requested_model"] for obs in body["observability"].values()
        } == set(models.values())
        assert all(
            obs["actual_model"] is None
            for obs in body["observability"].values()
        )
        run_id = body["run_id"]
        fetched = client.get(f"/api/runs/{run_id}")
        assert fetched.status_code == 200
        assert fetched.json()["version"] == "version_2"
        assert fetched.json()["model_assignments"] == models


def test_api_rejects_synthetic_duplicate_assignments_without_provider_calls(
    synthetic_asset_dir: Path,
    tmp_path: Path,
    case_assets,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.config.env_file_path", lambda: None)
    _set_synthetic_v2_env(monkeypatch, case_assets)
    ids = _agent_ids(case_assets)
    duplicate = _synthetic_v2_models(case_assets)
    duplicate[ids[1]] = duplicate[ids[0]]
    monkeypatch.setenv(
        f"TRIBUNAL_VERSION2_MODEL_{ids[1].upper()}", duplicate[ids[1]]
    )
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "duplicate_v2.db",
    )
    with TestClient(app) as client:
        response = client.post(
            "/api/runs",
            json={"version": "version_2", "case_id": "SYNTH-CASE-001"},
        )
        assert response.status_code == 503
        assert client.get("/api/runs").json() == []


def test_frontend_has_version_selection_and_model_display() -> None:
    html = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_text(
        encoding="utf-8"
    )
    script = (
        Path(__file__).resolve().parents[1] / "frontend" / "app.js"
    ).read_text(encoding="utf-8")
    assert 'id="version-options"' in html
    assert 'id="version-models"' in html
    assert "/api/tribunal-config" in script
    assert "selectedVersion" in script
    assert "agent-model-info" in script
    assert "versionLabel" in script
    assert "innerHTML" not in script
