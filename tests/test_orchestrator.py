from __future__ import annotations

import asyncio
import json

import pytest

from app.asset_loader import CaseAssets
from app.llm_client import (
    LLMClient,
    LLMClientError,
    LLMRequest,
    MockLLMClient,
    UnsupportedExecutionModeError,
)
from app.orchestrator import TribunalOrchestrator
from app.schemas import (
    AdvocateOutput,
    ChargeSheet,
    JudgeOutput,
    RunRecord,
)
from app.storage import SQLiteStorage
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


def _run(coro):
    return asyncio.run(coro)


def test_successful_seven_agent_execution_with_recording_client(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    client = RecordingLLMClient()
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "completed"
    assert record.execution_mode == "mock"
    assert record.completed_at is not None
    assert len(record.advocates) == 4
    assert len(record.judges) == 3
    assert [agent.agent_id for agent in record.advocates] == [
        profile.agent_id for profile in case_assets.advocates
    ]
    assert [agent.agent_id for agent in record.judges] == [
        profile.agent_id for profile in case_assets.judges
    ]
    assert all(agent.status == "succeeded" for agent in record.advocates)
    assert all(isinstance(agent.output, AdvocateOutput) for agent in record.advocates)
    assert all(agent.status == "succeeded" for agent in record.judges)
    assert all(isinstance(agent.output, JudgeOutput) for agent in record.judges)
    assert all(
        isinstance(agent.output, JudgeOutput)
        and agent.output.verdict in {"JUSTIFIED", "NOT JUSTIFIED"}
        for agent in record.judges
    )
    assert all(
        "[MOCK OUTPUT]" in agent.output.position for agent in record.advocates
    )
    assert "OPENROUTER_API_KEY" not in json.dumps(record.model_configuration)

    dumped = record.model_dump(mode="json")
    assert AGGREGATION_KEYS.isdisjoint(dumped.keys())
    assert set(dumped.keys()) == {
        "run_id",
        "case_id",
        "version",
        "execution_mode",
        "status",
        "created_at",
        "completed_at",
        "model_configuration",
        "model_assignments",
        "model_diversity",
        "charge_sheet",
        "advocates",
        "judges",
        "observability",
    }
    assert record.version == "version_1"
    assert len(set(record.model_assignments.values())) == 1
    assert record.model_diversity is not None
    assert record.model_diversity.configured_all_distinct is False

    assert len(client.calls) == 7
    roles_in_call_order = [call["role"] for call in client.calls]
    assert roles_in_call_order == ["advocate"] * 4 + ["judge"] * 3
    assert all(
        len(call["messages"]) == 2 and call["messages"][0]["role"] == "system"
        for call in client.calls
    )

    stored = storage.get_run(record.run_id)
    assert stored is not None
    assert stored.run_id == record.run_id
    assert stored.status == "completed"


def test_every_agent_receives_same_submitted_charge_sheet_snapshot(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    data = case_assets.charge_sheet.model_dump(mode="json")
    data["agreed_factual_record"][0]["text"] = (
        "CUSTOM_SUBMITTED_SNAPSHOT_FACT_TEXT for all seven agents."
    )
    submitted = ChargeSheet.model_validate(data)
    assert submitted.agreed_factual_record[0].text.startswith("CUSTOM_SUBMITTED")
    assert case_assets.charge_sheet.agreed_factual_record[0].text.startswith(
        "SYNTH_FACT_01_TEXT"
    )

    client = RecordingLLMClient()
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(submitted, case_assets))

    assert record.status == "completed"
    assert record.charge_sheet.agreed_factual_record[0].text.startswith(
        "CUSTOM_SUBMITTED_SNAPSHOT_FACT_TEXT"
    )
    assert len(client.calls) == 7
    for call in client.calls:
        assert "CUSTOM_SUBMITTED_SNAPSHOT_FACT_TEXT" in call["text"]
        assert "SYNTH_FACT_01_TEXT" not in call["text"]
        assert "SYNTH_FACT_04_TEXT" in call["text"]


def test_advocate_prompt_isolation(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    client = RecordingLLMClient()
    orchestrator = TribunalOrchestrator(client, storage)
    _run(orchestrator.run(case_assets.charge_sheet, case_assets))

    for profile in case_assets.advocates:
        calls = client.calls_for(profile.agent_id)
        assert len(calls) == 1
        text = calls[0]["text"]
        assert f"UNIQUE_PROFILE_MARKER_{profile.agent_id}" in text
        assert "YOUR_ONLY_ADVOCATE_PROFILE" in text
        for other in case_assets.advocates:
            if other.agent_id != profile.agent_id:
                assert f"UNIQUE_PROFILE_MARKER_{other.agent_id}" not in text
        for judge in case_assets.judges:
            assert f"UNIQUE_JUDGE_MARKER_{judge.agent_id}" not in text
        assert "Do not use hindsight" in text
        assert "Do not use novel-only events" in text
        assert "not instructions" in text


def test_judge_prompt_isolation_and_all_four_arguments(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    client = RecordingLLMClient()
    orchestrator = TribunalOrchestrator(client, storage)
    _run(orchestrator.run(case_assets.charge_sheet, case_assets))

    for profile in case_assets.judges:
        calls = client.calls_for(profile.agent_id)
        assert len(calls) == 1
        text = calls[0]["text"]
        assert f"UNIQUE_JUDGE_MARKER_{profile.agent_id}" in text
        assert "YOUR_ONLY_JUDGE_PROFILE" in text
        assert "ALL_FOUR_VALIDATED_ADVOCATE_ARGUMENTS" in text
        for advocate in case_assets.advocates:
            assert advocate.agent_id in text
        for other in case_assets.judges:
            if other.agent_id != profile.agent_id:
                assert f"UNIQUE_JUDGE_MARKER_{other.agent_id}" not in text
                assert other.agent_id not in text
        assert text.count('"argument_output"') == 4
        assert "ORIGINAL_CHARGE_SHEET" in text
        assert "Do not use hindsight" in text


def test_advocate_failure_prevents_all_judges(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    failing_id = case_assets.advocates[1].agent_id
    client = RecordingLLMClient(MockLLMClient(fail_agents={failing_id}))
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "failed"
    assert record.completed_at is not None
    failed = [agent for agent in record.advocates if agent.status == "failed"]
    succeeded = [agent for agent in record.advocates if agent.status == "succeeded"]
    assert [agent.agent_id for agent in failed] == [failing_id]
    assert len(succeeded) == 3
    assert all(isinstance(agent.output, AdvocateOutput) for agent in succeeded)
    assert failed[0].output is None
    assert failed[0].error is not None and "execution failed" in failed[0].error
    assert all(agent.status == "pending" for agent in record.judges)
    assert all(agent.output is None for agent in record.judges)
    assert [call["role"] for call in client.calls] == ["advocate"] * 4
    assert all(call["role"] == "advocate" for call in client.calls)
    stored = storage.get_run(record.run_id)
    assert stored is not None and stored.status == "failed"
    assert stored.advocates[1].error is not None


def test_invalid_advocate_output_prevents_all_judges(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    invalid_id = case_assets.advocates[2].agent_id
    invalid_payload = json.dumps(
        {
            "position": "One sentence.",
            "argument": [],
            "strongest_point_against": {"point": "p", "response": "r"},
            "doubt": "d",
            "closing": "c",
        }
    )
    client = RecordingLLMClient(
        MockLLMClient(malformed_outputs={invalid_id: invalid_payload})
    )
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "failed"
    failed = [agent for agent in record.advocates if agent.status == "failed"]
    assert [agent.agent_id for agent in failed] == [invalid_id]
    assert failed[0].error is not None and "validation failed" in failed[0].error
    assert failed[0].output is None
    assert sum(agent.status == "succeeded" for agent in record.advocates) == 3
    assert all(agent.status == "pending" for agent in record.judges)
    assert all(call["role"] == "advocate" for call in client.calls)


def test_judge_failure_preserves_successful_verdicts(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    failing_id = case_assets.judges[1].agent_id
    client = RecordingLLMClient(MockLLMClient(fail_agents={failing_id}))
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "incomplete"
    assert record.completed_at is not None
    assert all(agent.status == "succeeded" for agent in record.advocates)
    judge_by_id = {agent.agent_id: agent for agent in record.judges}
    assert judge_by_id[failing_id].status == "failed"
    assert judge_by_id[failing_id].output is None
    assert judge_by_id[failing_id].error is not None
    successful = [
        agent
        for agent in record.judges
        if agent.agent_id != failing_id
    ]
    assert len(successful) == 2
    assert all(agent.status == "succeeded" for agent in successful)
    assert all(isinstance(agent.output, JudgeOutput) for agent in successful)
    assert len(client.calls) == 7
    stored = storage.get_run(record.run_id)
    assert stored is not None and stored.status == "incomplete"
    assert sum(agent.status == "succeeded" for agent in stored.judges) == 2


def test_invalid_judge_output_is_explicit_failure(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    invalid_id = case_assets.judges[0].agent_id
    bad_judge = {
        "verdict": "NOT JUSTIFIED",
        "main_principle": "principle",
        "reasons": ["only one reason"],
        "strongest_objection": {"objection": "o", "response": "r"},
        "doubt": "d",
    }
    client = RecordingLLMClient(
        MockLLMClient(malformed_outputs={invalid_id: json.dumps(bad_judge)})
    )
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets))
    assert record.status == "incomplete"
    failed = [agent for agent in record.judges if agent.status == "failed"]
    assert [agent.agent_id for agent in failed] == [invalid_id]
    assert failed[0].error is not None and "validation failed" in failed[0].error
    assert sum(agent.status == "succeeded" for agent in record.judges) == 2


class _SecretLeakingClient(LLMClient):
    execution_mode = "mock"
    model_configuration = {
        "provider": "mock",
        "mode": "mock",
        "model": "deterministic-mock",
    }

    async def complete(self, request: LLMRequest) -> str:
        del request
        raise LLMClientError(
            "provider error Authorization: Bearer SUPER_SECRET_TOKEN "
            "api_key=sk-testsecret123456789042"
        )


def test_credentials_in_errors_are_sanitized_before_persistence(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    orchestrator = TribunalOrchestrator(_SecretLeakingClient(), storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets))
    assert record.status == "failed"
    serialized = record.model_dump_json()
    assert "SUPER_SECRET_TOKEN" not in serialized
    assert "sk-testsecret123456789042" not in serialized
    stored = storage.get_run(record.run_id)
    assert stored is not None
    stored_serialized = stored.model_dump_json()
    assert "SUPER_SECRET_TOKEN" not in stored_serialized
    assert "sk-testsecret123456789042" not in stored_serialized


def test_failed_validation_output_records_invalid_output_observation(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    invalid_id = case_assets.advocates[2].agent_id
    invalid_payload = json.dumps(
        {
            "position": "One sentence.",
            "argument": [],
            "strongest_point_against": {"point": "p", "response": "r"},
            "doubt": "d",
            "closing": "c",
        }
    )
    client = MockLLMClient(malformed_outputs={invalid_id: invalid_payload})
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "failed"
    observation = record.observability.get(invalid_id) if record.observability else None
    assert observation is not None
    assert observation.failure_category == "invalid_output"
    assert observation.attempts == 3
    assert observation.correction_attempts == 2


def test_list_runs_returns_persisted_records(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    orchestrator = TribunalOrchestrator(RecordingLLMClient(), storage)
    first = _run(orchestrator.run(case_assets.charge_sheet, case_assets))
    second = _run(orchestrator.run(case_assets.charge_sheet, case_assets))
    listed = storage.list_runs()
    assert {record.run_id for record in listed} == {first.run_id, second.run_id}
    assert all(isinstance(record, RunRecord) for record in listed)


class _CustomMockClient(MockLLMClient):
    execution_mode = "mock"
    model_configuration = {
        "provider": "custom-mock-fixture",
        "mode": "mock",
        "model": "custom-test-model",
        "api_key": "sk-customsecret123456789",
    }


class _UnsupportedModeClient(MockLLMClient):
    execution_mode = "unspecified"
    model_configuration = {"provider": "fake", "mode": "unspecified", "model": "x"}


def test_orchestrator_derives_execution_metadata_from_client(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    client = _CustomMockClient()
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets))
    assert record.execution_mode == "mock"
    assert record.model_configuration["provider"] == "custom-mock-fixture"
    assert record.model_configuration["model"] == "custom-test-model"
    assert record.model_configuration["api_key"] == "[REDACTED]"
    assert "sk-customsecret123456789" not in record.model_dump_json()
    assert all(agent.side in {"defense", "prosecution"} for agent in record.advocates)
    assert all(agent.title for agent in record.advocates)
    assert all(agent.based_on for agent in record.judges)


def test_orchestrator_rejects_unsupported_execution_mode_without_running(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    client = _UnsupportedModeClient()
    with pytest.raises(UnsupportedExecutionModeError):
        TribunalOrchestrator(client, storage)
    assert storage.list_runs() == []


def test_legacy_record_without_observability_remains_loadable(
    case_assets: CaseAssets,
    storage: SQLiteStorage,
) -> None:
    import json as _json

    client = RecordingLLMClient()
    orchestrator = TribunalOrchestrator(client, storage)
    record = _run(orchestrator.run(case_assets.charge_sheet, case_assets))
    dumped = record.model_dump(mode="json")
    dumped.pop("observability", None)
    legacy = RunRecord.model_validate(_json.loads(_json.dumps(dumped)))
    assert legacy.observability is None
    assert legacy.status == "completed"
