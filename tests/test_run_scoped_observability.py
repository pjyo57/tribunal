from __future__ import annotations

import asyncio

import pytest

from app.asset_loader import AssetLoader
from app.llm_client import MockLLMClient
from app.orchestrator import TribunalOrchestrator
from app.schemas import LLMObservation
from app.storage import SQLiteStorage
from conftest import CASE_ID


def _run(coro):
    return asyncio.run(coro)


def test_orchestrator_records_run_scoped_observability(
    case_assets, storage: SQLiteStorage
) -> None:
    client = MockLLMClient()
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "completed"
    assert record.observability is not None
    for agent in list(record.advocates) + list(record.judges):
        observation = record.observability[agent.agent_id]
        assert isinstance(observation, LLMObservation)
        assert observation.run_id == record.run_id
        assert observation.agent_id == agent.agent_id
        assert observation.failure_category is None
        assert client.get_observation(agent.agent_id, run_id=record.run_id) is None
        assert client.get_observation(agent.agent_id, run_id="another-run") is None
    assert client.get_observation(record.advocates[0].agent_id) is None


def test_stale_observations_are_not_returned_for_another_run(
    case_assets, storage: SQLiteStorage
) -> None:
    client = MockLLMClient()
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets))
    client.set_run_scope("another-run")
    for agent in list(record.advocates) + list(record.judges):
        assert client.get_observation(agent.agent_id, run_id=record.run_id) is None


def test_failed_run_does_not_leak_pending_agent_observations(
    case_assets, storage: SQLiteStorage
) -> None:
    client = MockLLMClient(fail_agents={case_assets.advocates[0].agent_id})
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "failed"
    assert all(agent.status == "pending" for agent in record.judges)
    assert record.observability is not None
    for agent in record.judges:
        observation = record.observability[agent.agent_id]
        assert observation is not None
        assert observation.run_id == record.run_id
        assert observation.attempts == 0
        assert observation.failure_category is None
    failed_id = case_assets.advocates[0].agent_id
    failed_observation = record.observability[failed_id]
    assert failed_observation is not None
    assert failed_observation.run_id == record.run_id
    assert failed_observation.failure_category is not None


def test_two_sequential_runs_do_not_share_observations(
    case_assets, storage: SQLiteStorage
) -> None:
    client = MockLLMClient()
    orchestrator = TribunalOrchestrator(client, storage)
    first = _run(orchestrator.run(case_assets.charge_sheet, case_assets))
    second = _run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert first.run_id != second.run_id
    for record in (first, second):
        assert record.observability is not None
        for agent in list(record.advocates) + list(record.judges):
            observation = record.observability[agent.agent_id]
            assert observation is not None
            assert observation.run_id == record.run_id
    # The orchestrator cleans up each run's client-side observations.
    for record in (first, second):
        assert client.get_observation(
            list(record.observability.keys())[0], run_id=record.run_id
        ) is None
