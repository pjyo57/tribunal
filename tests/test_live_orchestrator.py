from __future__ import annotations

import asyncio
import json
import re
from typing import Any

import httpx
import pytest

from app.config import LLMSettings
from app.llm_client import OpenRouterConfig, OpenRouterLLMClient
from app.orchestrator import TribunalOrchestrator
from app.schemas import LLMObservation
from app.storage import SQLiteStorage

CASE_ID = "SYNTH-CASE-001"


def make_settings(**overrides: Any) -> LLMSettings:
    values: dict[str, Any] = {
        "mode": "openrouter",
        "api_key": "synthetic-openrouter-key",
        "model": "synthetic/openrouter-model",
        "base_url": "https://openrouter.ai/api/v1",
        "timeout": 5.0,
        "max_retries": 0,
        "max_concurrency": 1,
        "backoff_base_delay": 0.01,
        "backoff_multiplier": 2.0,
        "total_time_budget": 30.0,
    }
    values.update(overrides)
    return LLMSettings(**values)


def make_config() -> OpenRouterConfig:
    return OpenRouterConfig(
        api_key="synthetic-openrouter-key",
        model="synthetic/openrouter-model",
        base_url="https://openrouter.ai/api/v1",
    )


def synthetic_advocate_payload(
    agent_id: str, side: str, fact_ids: list[str]
) -> dict[str, Any]:
    return {
        "position": f"{agent_id} argues the killing was justified from the facts.",
        "argument": [
            {"point": f"Argument {index} cites fact {fact_id}.", "fact_ids": [fact_id]}
            for index, fact_id in enumerate(fact_ids[:3], start=1)
        ],
        "strongest_point_against": {
            "point": "No opposing point.",
            "response": "The cited facts support the argument.",
        },
        "doubt": "One unclear fact.",
        "closing": "Closing statement.",
    }


def synthetic_judge_payload() -> dict[str, Any]:
    return {
        "verdict": "JUSTIFIED",
        "main_principle": "Synthetic principle",
        "reasons": [
            "Reason one is supported by the fact record.",
            "Reason two is supported by the fact record.",
        ],
        "strongest_objection": {
            "objection": "No objection.",
            "response": "The record supports the reasons.",
        },
        "doubt": "One unclear assumption.",
    }


def _payload_for_request(request: httpx.Request) -> dict[str, Any]:
    body = json.loads(request.content)
    text = "\n".join(message["content"] for message in body["messages"])
    fact_ids = re.findall(r'"fact_id"\s*:\s*"([^"]+)"', text)
    if "independent advocate in the Tribunal" in text:
        side = "prosecution" if '"side": "prosecution"' in text else "defense"
        return synthetic_advocate_payload("synthetic_advocate", side, fact_ids)
    return synthetic_judge_payload()


def _chat_completion_response(content: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "chatcmpl-test",
            "model": "synthetic/returned-model",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 9,
                "completion_tokens": 4,
                "total_tokens": 13,
                "cost": "0.0001",
            },
        },
    )


def _error_response(status: int) -> httpx.Response:
    return httpx.Response(status, json={"error": {"message": f"HTTP {status}"}})


class FakeOpenRouterTransport(httpx.BaseTransport):
    def __init__(self, payloads: list[dict[str, Any]] | None = None) -> None:
        self.payloads = list(payloads or [])
        self.requests: list[httpx.Request] = []
        self.fail_count = 0

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.payloads:
            payload = self.payloads.pop(0)
            content = json.dumps(payload)
        else:
            content = json.dumps(_payload_for_request(request))
        return _chat_completion_response(content)

    def fail_next(self, count: int) -> None:
        self.fail_count = count


class AlwaysFailTransport(FakeOpenRouterTransport):
    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return _error_response(500)


class BrokenTransport(FakeOpenRouterTransport):
    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("synthetic network failure")


class JudgeFailureTransport(FakeOpenRouterTransport):
    def __init__(self) -> None:
        super().__init__()
        self.count = 0

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.count += 1
        if self.count == 5:
            return _error_response(500)
        return await super().handle_async_request(request)




class PersistentInvalidAgentTransport(FakeOpenRouterTransport):
    def __init__(self, agent_id: str, payload: dict[str, Any]) -> None:
        super().__init__()
        self.invalid_agent_id = agent_id
        self.invalid_payload = payload

    def _request_agent_id(self, request: httpx.Request) -> str | None:
        body = json.loads(request.content)
        text = "\n".join(message["content"] for message in body["messages"])
        match = re.search(r'"agent_id"\s*:\s*"([^"]+)"', text)
        return match.group(1) if match else None

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self._request_agent_id(request) == self.invalid_agent_id:
            return _chat_completion_response(json.dumps(self.invalid_payload))
        return _chat_completion_response(
            json.dumps(_payload_for_request(request))
        )

def make_live_client(
    transport: Any, **settings_overrides: Any
) -> OpenRouterLLMClient:
    settings = make_settings(**settings_overrides)
    return OpenRouterLLMClient(
        config=make_config(),
        transport=transport,
        settings=settings,
    )


def run(coro):
    return asyncio.run(coro)


def test_full_live_workflow_records_observability(
    case_assets, storage: SQLiteStorage
) -> None:
    transport = FakeOpenRouterTransport()
    client = make_live_client(transport)
    orchestrator = TribunalOrchestrator(client, storage)
    record = run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "completed"
    assert record.execution_mode == "live"
    assert len(transport.requests) == 7
    for request in transport.requests:
        assert request.headers["Authorization"] == "Bearer synthetic-openrouter-key"
        body = json.loads(request.content)
        assert body["model"] == "synthetic/openrouter-model"
        assert body["response_format"] == {"type": "json_object"}
    assert record.observability is not None
    expected_ids = {profile.agent_id for profile in case_assets.advocates + case_assets.judges}
    assert set(record.observability.keys()) == expected_ids
    for agent_id, observation in record.observability.items():
        assert isinstance(observation, LLMObservation)
        assert observation.execution_mode == "live"
        assert observation.requested_model == "synthetic/openrouter-model"
        assert observation.actual_model == "synthetic/returned-model"
        assert observation.attempts >= 1
        assert observation.failure_category is None
        assert observation.prompt_tokens == 9
        assert observation.completion_tokens == 4
        assert observation.total_tokens == 13
        assert observation.cost is not None
        assert observation.latency_seconds is not None
    assert "api_key" not in record.model_configuration
    stored = storage.get_run(record.run_id)
    assert stored is not None
    assert stored.observability is not None
    assert set(stored.observability.keys()) == expected_ids


def test_live_failure_of_all_advocates_prevents_judges(
    case_assets, storage: SQLiteStorage
) -> None:
    transport = AlwaysFailTransport()
    client = make_live_client(transport, max_retries=0)
    orchestrator = TribunalOrchestrator(client, storage)
    record = run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "failed"
    assert all(agent.status == "failed" for agent in record.advocates)
    assert all(agent.status == "pending" for agent in record.judges)
    assert len(transport.requests) == 4


def test_advocate_failure_prevents_judge_execution(
    case_assets, storage: SQLiteStorage
) -> None:
    bad_agent_id = case_assets.advocates[0].agent_id
    bad = {
        "position": "bad argues the killing was justified from the facts.",
        "argument": [
            {"point": "Argument 1 cites fact F-99.", "fact_ids": ["F-99"]},
            {"point": "Argument 2 cites fact F-01.", "fact_ids": ["F-01"]},
            {"point": "Argument 3 cites fact F-02.", "fact_ids": ["F-02"]},
        ],
        "strongest_point_against": {
            "point": "No opposing point.",
            "response": "The cited facts support the argument.",
        },
        "doubt": "One unclear fact.",
        "closing": "Closing statement.",
    }
    transport = PersistentInvalidAgentTransport(bad_agent_id, bad)
    client = make_live_client(transport)
    orchestrator = TribunalOrchestrator(client, storage)
    record = run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "failed"
    failed = [agent for agent in record.advocates if agent.status == "failed"]
    assert len(failed) == 1
    assert failed[0].agent_id == bad_agent_id
    assert failed[0].error is not None
    assert "unknown charge-sheet fact ID" in failed[0].error
    assert all(agent.status == "pending" for agent in record.judges)
    assert len(transport.requests) == 6
    observation = record.observability[bad_agent_id]
    assert observation.attempts == 3
    assert observation.correction_attempts == 2


def test_partial_judge_failure_preserves_successful_verdicts(
    case_assets, storage: SQLiteStorage
) -> None:
    transport = JudgeFailureTransport()
    client = make_live_client(transport)
    orchestrator = TribunalOrchestrator(client, storage)
    record = run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "incomplete"
    assert sum(agent.status == "succeeded" for agent in record.advocates) == 4
    assert sum(agent.status == "succeeded" for agent in record.judges) == 2
    failed = [agent for agent in record.judges if agent.status == "failed"]
    assert len(failed) == 1
    assert failed[0].error is not None


def test_malformed_live_output_is_explicit_failure(
    case_assets, storage: SQLiteStorage
) -> None:
    bad_agent_id = case_assets.advocates[0].agent_id
    transport = PersistentInvalidAgentTransport(
        bad_agent_id, {"unexpected": True}
    )
    client = make_live_client(transport)
    orchestrator = TribunalOrchestrator(client, storage)
    record = run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "failed"
    failed = [agent for agent in record.advocates if agent.status == "failed"]
    assert len(failed) == 1
    assert failed[0].error is not None
    assert "validation failed" in failed[0].error
    assert len(transport.requests) == 6
    observation = record.observability[bad_agent_id]
    assert observation.attempts == 3
    assert observation.correction_attempts == 2


def test_no_silent_fallback_to_mock_on_live_transport_error(
    case_assets, storage: SQLiteStorage
) -> None:
    transport = BrokenTransport()
    client = make_live_client(transport, max_retries=0)
    orchestrator = TribunalOrchestrator(client, storage)
    record = run(orchestrator.run(case_assets.charge_sheet, case_assets))

    assert record.status == "failed"
    assert record.execution_mode == "live"
    for agent in record.advocates:
        assert agent.status == "failed"
        assert agent.output is None
    assert all(agent.status == "pending" for agent in record.judges)
    assert record.observability is not None
    failed_ids = [agent.agent_id for agent in record.advocates if agent.status == "failed"]
    assert len(failed_ids) == 4
    for agent_id in failed_ids:
        observation = record.observability.get(agent_id)
        assert observation is not None
        assert observation.failure_category is not None
