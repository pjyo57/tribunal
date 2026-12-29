from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest

from app.config import LLMSettings
from app.llm_client import (
    LLMClient,
    LLMRequest,
    OpenRouterConfig,
    OpenRouterLLMClient,
)
from app.orchestrator import TribunalOrchestrator
from app.storage import SQLiteStorage


_AGENT_ID_PATTERN = re.compile(r'"agent_id"\s*:\s*"([^"]+)"')


def valid_advocate_payload() -> dict[str, Any]:
    return {
        "position": "The killing was justified based on the agreed facts.",
        "argument": [
            {
                "point": "The defendant held authority under the agreed facts.",
                "fact_ids": ["F-01"],
            },
            {
                "point": "The city faced an immediate threat.",
                "fact_ids": ["F-02"],
            },
            {
                "point": "Non-lethal options were uncertain.",
                "fact_ids": ["F-03"],
            },
        ],
        "strongest_point_against": {
            "point": "Some facts suggest the threat was not immediate.",
            "response": "The agreed record still supports a reasonable concern.",
        },
        "doubt": "Whether a non-lethal alternative was realistically available.",
        "closing": (
            "The agreed facts support this advocate position and the verdict "
            "remains with the independent judges."
        ),
    }


def valid_judge_payload() -> dict[str, Any]:
    return {
        "verdict": "JUSTIFIED",
        "main_principle": "Synthetic principle applied to the agreed facts.",
        "reasons": [
            "Reason one is supported by the agreed facts.",
            "Reason two is supported by the agreed facts.",
        ],
        "strongest_objection": {
            "objection": "The record also supports a different reading.",
            "response": "The assigned principle gives greater weight to the record.",
        },
        "doubt": "Whether another factual assumption could flip the verdict.",
    }


@dataclass
class ScriptedResponse:
    content: str
    usage: dict[str, Any] | None = field(
        default_factory=lambda: {
            "prompt_tokens": 5,
            "completion_tokens": 3,
            "total_tokens": 8,
            "cost": "0.0005",
        }
    )
    model: str | None = "synthetic/returned-model"
    delay: float = 0.0
    finish_reason: str | None = "stop"


class ScriptedAgentTransport(httpx.BaseTransport):
    def __init__(
        self,
        scripts: dict[str, list[ScriptedResponse | str]] | None = None,
    ) -> None:
        self.scripts = {
            agent_id: list(items) for agent_id, items in (scripts or {}).items()
        }
        self.requests: list[httpx.Request] = []
        self.calls: list[dict[str, Any]] = []

    def calls_for(self, agent_id: str) -> list[dict[str, Any]]:
        return [call for call in self.calls if call["agent_id"] == agent_id]

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        messages = body.get("messages", [])
        text = "\n".join(str(message.get("content", "")) for message in messages)
        match = _AGENT_ID_PATTERN.search(text)
        agent_id = match.group(1) if match else "unknown"
        if "independent advocate in the Tribunal" in text:
            role = "advocate"
        else:
            role = "judge"
        self.requests.append(request)
        self.calls.append(
            {
                "agent_id": agent_id,
                "role": role,
                "model": body.get("model"),
                "messages": messages,
                "text": text,
            }
        )
        queue = self.scripts.get(agent_id)
        spec: ScriptedResponse | str | None = queue.pop(0) if queue else None
        if spec is None:
            if role == "advocate":
                spec = ScriptedResponse(json.dumps(valid_advocate_payload()))
            else:
                spec = ScriptedResponse(json.dumps(valid_judge_payload()))
        elif isinstance(spec, str):
            spec = ScriptedResponse(spec)
        if spec.delay:
            await asyncio.sleep(spec.delay)
        payload: dict[str, Any] = {
            "id": "chatcmpl-scripted",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": spec.content},
                    "finish_reason": spec.finish_reason,
                }
            ],
        }
        if spec.model is not None:
            payload["model"] = spec.model
        if spec.usage is not None:
            payload["usage"] = spec.usage
        return httpx.Response(200, json=payload)


def make_live_client(
    case_assets: Any,
    transport: httpx.BaseTransport,
    **overrides: Any,
) -> OpenRouterLLMClient:
    agent_ids = [p.agent_id for p in case_assets.advocates] + [
        p.agent_id for p in case_assets.judges
    ]
    version2_models = {
        agent_id: f"synthetic/v2-model-{index}"
        for index, agent_id in enumerate(agent_ids, start=1)
    }
    values: dict[str, Any] = {
        "mode": "openrouter",
        "api_key": "synthetic-openrouter-key",
        "model": "synthetic/shared-model",
        "base_url": "https://openrouter.ai/api/v1",
        "timeout": 5.0,
        "max_retries": 0,
        "max_concurrency": 1,
        "backoff_base_delay": 0.01,
        "backoff_multiplier": 2.0,
        "total_time_budget": 30.0,
        "version1_model": "synthetic/shared-model",
        "version2_models": version2_models,
    }
    values.update(overrides)
    settings = LLMSettings(**values)
    config = OpenRouterConfig(
        api_key="synthetic-openrouter-key",
        model="synthetic/shared-model",
        base_url="https://openrouter.ai/api/v1",
    )
    return OpenRouterLLMClient(config=config, transport=transport, settings=settings)


def run(coro: Any) -> Any:
    return asyncio.run(coro)


@pytest.mark.parametrize("version", ["version_1", "version_2"])
def test_two_sentence_position_recovery_uses_same_model_for_both_versions(
    case_assets: Any,
    storage: SQLiteStorage,
    version: str,
) -> None:
    target = case_assets.advocates[0].agent_id
    bad = valid_advocate_payload()
    bad["position"] = "First sentence. Second sentence."
    transport = ScriptedAgentTransport(
        {target: [ScriptedResponse(json.dumps(bad))]}
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets, version=version
        )
    )

    assert record.status == "completed"
    assert record.execution_mode == "live"
    calls = transport.calls_for(target)
    assert len(calls) == 2
    expected_model = record.model_assignments[target]
    assert [call["model"] for call in calls] == [expected_model, expected_model]
    correction_text = calls[1]["text"]
    assert "VALIDATION_CORRECTION_REQUEST" in correction_text
    assert "one sentence" in correction_text
    assert "complete corrected JSON" in correction_text
    assert "[MOCK OUTPUT]" not in correction_text
    for other in case_assets.advocates[1:]:
        assert f"UNIQUE_PROFILE_MARKER_{other.agent_id}" not in correction_text
    for judge in case_assets.judges:
        assert f"UNIQUE_JUDGE_MARKER_{judge.agent_id}" not in correction_text
    observation = record.observability[target]
    assert observation is not None
    assert observation.correction_attempts == 1
    assert observation.attempts == 2
    assert observation.failure_category is None
    for agent in list(record.advocates) + list(record.judges):
        if agent.agent_id != target:
            assert record.observability[agent.agent_id].correction_attempts == 0


def test_overlength_closing_recovery_does_not_truncate_output(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    target = case_assets.advocates[1].agent_id
    bad = valid_advocate_payload()
    bad["closing"] = " ".join(["word"] * 122)
    transport = ScriptedAgentTransport(
        {target: [ScriptedResponse(json.dumps(bad))]}
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "completed"
    calls = transport.calls_for(target)
    assert len(calls) == 2
    correction_text = calls[1]["text"]
    assert "at most 120 words" in correction_text
    assert "complete corrected JSON" in correction_text
    assert "target 80-100 words" in calls[0]["text"]
    agent = next(agent for agent in record.advocates if agent.agent_id == target)
    assert agent.output is not None
    assert agent.output.closing == valid_advocate_payload()["closing"]
    observation = record.observability[target]
    assert observation is not None
    assert observation.correction_attempts == 1


def test_invalid_json_output_is_recovered_with_bounded_correction(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    target = case_assets.advocates[2].agent_id
    transport = ScriptedAgentTransport(
        {target: [ScriptedResponse("this is not valid json")]}
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "completed"
    calls = transport.calls_for(target)
    assert len(calls) == 2
    correction_text = calls[1]["text"]
    assert "not valid JSON" in correction_text
    assert "complete corrected JSON" in correction_text
    observation = record.observability[target]
    assert observation is not None
    assert observation.correction_attempts == 1
    assert observation.attempts == 2
    assert observation.failure_category is None


def test_judge_output_recovery_preserves_independence(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    target = case_assets.judges[0].agent_id
    bad = valid_judge_payload()
    bad["reasons"] = ["Only one reason is not enough."]
    transport = ScriptedAgentTransport(
        {target: [ScriptedResponse(json.dumps(bad))]}
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "completed"
    calls = transport.calls_for(target)
    assert len(calls) == 2
    correction_text = calls[1]["text"]
    assert "reasons" in correction_text
    assert "complete corrected JSON" in correction_text
    assert f"UNIQUE_JUDGE_MARKER_{target}" in correction_text
    for other in case_assets.judges[1:]:
        assert f"UNIQUE_JUDGE_MARKER_{other.agent_id}" not in correction_text
        assert other.agent_id not in correction_text
    assert correction_text.count('"argument_output"') == 4
    observation = record.observability[target]
    assert observation is not None
    assert observation.correction_attempts == 1
    assert observation.attempts == 2


def test_exhausted_advocate_corrections_fail_and_preserve_stage_barrier(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    target = case_assets.advocates[0].agent_id
    bad = valid_advocate_payload()
    bad["position"] = "First sentence. Second sentence."
    bad_response = json.dumps(bad)
    transport = ScriptedAgentTransport(
        {
            target: [
                ScriptedResponse(bad_response),
                ScriptedResponse(bad_response),
                ScriptedResponse(bad_response),
            ]
        }
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "failed"
    failed = [agent for agent in record.advocates if agent.status == "failed"]
    assert [agent.agent_id for agent in failed] == [target]
    assert failed[0].output is None
    assert failed[0].error is not None
    assert "validation failed" in failed[0].error
    assert "correction attempts exhausted" in failed[0].error
    assert all(agent.status == "pending" for agent in record.judges)
    calls = transport.calls_for(target)
    assert len(calls) == 3
    assert all(call["role"] == "advocate" for call in transport.calls)
    assert {call["model"] for call in calls} == {
        record.model_assignments[target]
    }
    observation = record.observability[target]
    assert observation is not None
    assert observation.correction_attempts == 2
    assert observation.attempts == 3
    assert observation.failure_category == "invalid_output"
    assert record.observability[case_assets.judges[0].agent_id].attempts == 0


def test_exhausted_judge_corrections_preserve_other_verdicts(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    target = case_assets.judges[1].agent_id
    bad = valid_judge_payload()
    bad["reasons"] = ["Only one reason is not enough."]
    bad_response = json.dumps(bad)
    transport = ScriptedAgentTransport(
        {
            target: [
                ScriptedResponse(bad_response),
                ScriptedResponse(bad_response),
                ScriptedResponse(bad_response),
            ]
        }
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "incomplete"
    assert sum(agent.status == "succeeded" for agent in record.judges) == 2
    failed = [agent for agent in record.judges if agent.status == "failed"]
    assert [agent.agent_id for agent in failed] == [target]
    assert failed[0].output is None
    assert failed[0].error is not None
    assert "validation failed" in failed[0].error
    assert len(transport.calls_for(target)) == 3
    observation = record.observability[target]
    assert observation is not None
    assert observation.correction_attempts == 2
    assert observation.attempts == 3
    assert observation.failure_category == "invalid_output"


def test_version2_corrections_never_substitute_another_model(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    advocate = case_assets.advocates[0].agent_id
    judge = case_assets.judges[2].agent_id
    bad_advocate = valid_advocate_payload()
    bad_advocate["position"] = "One sentence. Two sentences."
    bad_judge = valid_judge_payload()
    bad_judge["verdict"] = "MAYBE"
    transport = ScriptedAgentTransport(
        {
            advocate: [ScriptedResponse(json.dumps(bad_advocate))],
            judge: [ScriptedResponse(json.dumps(bad_judge))],
        }
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets, version="version_2"
        )
    )

    assert record.status == "completed"
    for target in (advocate, judge):
        calls = transport.calls_for(target)
        assert len(calls) == 2
        assert {call["model"] for call in calls} == {
            record.model_assignments[target]
        }
        assert record.observability[target].correction_attempts == 1
    for call in transport.calls:
        assert call["model"] == record.model_assignments[call["agent_id"]]
    assert "mock" not in {
        call["model"] for call in transport.calls
    }


def test_correction_attempts_respect_overall_execution_deadline(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    class SlowInvalidClient(LLMClient):
        execution_mode = "mock"
        model_configuration = {
            "provider": "synthetic-deadline",
            "mode": "mock",
            "model": "synthetic/deadline-model",
        }

        def __init__(self) -> None:
            super().__init__()
            self._version1_model = "synthetic/deadline-model"
            self.calls: list[LLMRequest] = []

        @property
        def deliberation_time_budget(self) -> float:
            return 0.02

        async def complete(self, request: LLMRequest) -> str:
            self.calls.append(request)
            await asyncio.sleep(0.04)
            payload = valid_advocate_payload()
            if request.role == "judge":
                payload = valid_judge_payload()
            else:
                payload["position"] = "First sentence. Second sentence."
            return json.dumps(payload)

    client = SlowInvalidClient()
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "failed"
    assert all(agent.status == "failed" for agent in record.advocates)
    assert all(agent.status == "pending" for agent in record.judges)
    assert len(client.calls) == 4
    assert all(call.role == "advocate" for call in client.calls)
    for agent in record.advocates:
        observation = record.observability[agent.agent_id]
        assert observation.correction_attempts == 0
        assert observation.attempts == 1
        assert observation.failure_category == "time_budget_exceeded"
        assert agent.error is not None
        assert "time budget exceeded" in agent.error


def test_cumulative_observability_sums_usage_latency_cost_and_attempts(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    target = case_assets.advocates[3].agent_id
    bad = valid_advocate_payload()
    bad["closing"] = " ".join(["word"] * 122)
    bad_usage = {
        "prompt_tokens": 10,
        "completion_tokens": 5,
        "total_tokens": 15,
        "cost": "0.001",
    }
    good_usage = {
        "prompt_tokens": 20,
        "completion_tokens": 7,
        "total_tokens": 27,
        "cost": "0.002",
    }
    transport = ScriptedAgentTransport(
        {
            target: [
                ScriptedResponse(json.dumps(bad), usage=bad_usage),
                ScriptedResponse(
                    json.dumps(valid_advocate_payload()), usage=good_usage
                ),
            ]
        }
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "completed"
    observation = record.observability[target]
    assert observation is not None
    assert observation.correction_attempts == 1
    assert observation.attempts == 2
    assert observation.prompt_tokens == 30
    assert observation.completion_tokens == 12
    assert observation.total_tokens == 42
    assert observation.cost == pytest.approx(0.003)
    assert observation.latency_seconds is not None
    assert observation.latency_seconds > 0
    assert observation.failure_category is None
    stored = storage.get_run(record.run_id)
    assert stored is not None
    assert stored.observability is not None
    assert stored.observability[target].prompt_tokens == 30
    assert stored.observability[target].cost == pytest.approx(0.003)


def test_missing_usage_across_attempts_remains_unknown_not_zero(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    target = case_assets.advocates[0].agent_id
    bad = valid_advocate_payload()
    bad["position"] = "First sentence. Second sentence."
    transport = ScriptedAgentTransport(
        {
            target: [
                ScriptedResponse(
                    json.dumps(bad),
                    usage={
                        "prompt_tokens": 10,
                        "completion_tokens": 5,
                        "total_tokens": 15,
                        "cost": "0.001",
                    },
                ),
                ScriptedResponse(
                    json.dumps(valid_advocate_payload()), usage=None
                ),
            ]
        }
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "completed"
    observation = record.observability[target]
    assert observation is not None
    assert observation.correction_attempts == 1
    assert observation.prompt_tokens is None
    assert observation.completion_tokens is None
    assert observation.total_tokens is None
    assert observation.cost is None
    assert observation.latency_seconds is not None


def test_validation_feedback_is_sanitized_before_correction(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    target = case_assets.advocates[0].agent_id
    bad = valid_advocate_payload()
    bad["argument"][0]["fact_ids"] = ["sk-abcdefgh12345678"]
    transport = ScriptedAgentTransport(
        {target: [ScriptedResponse(json.dumps(bad))]}
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "completed"
    correction_text = transport.calls_for(target)[1]["text"]
    assert "sk-abcdefgh12345678" not in correction_text
    assert "[REDACTED]" in correction_text
    assert "unknown charge-sheet fact ID" in correction_text
    assert "complete corrected JSON" in correction_text


def test_strengthened_prompts_apply_to_advocates_and_judges(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    transport = ScriptedAgentTransport()
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "completed"
    advocate_call = next(
        call for call in transport.calls if call["role"] == "advocate"
    )
    judge_call = next(call for call in transport.calls if call["role"] == "judge")
    for text in (advocate_call["text"], judge_call["text"]):
        assert "Distinguish established facts, predictions" in text
        assert "Do not introduce unsupported factual claims" in text
    assert "position must be exactly one sentence" in advocate_call["text"]
    assert "target 80-100 words" in advocate_call["text"]
    assert "never exceed 120 words" in advocate_call["text"]


@pytest.mark.parametrize(
    ("version", "target_kind"),
    [
        ("version_1", "advocate"),
        ("version_2", "judge"),
    ],
)
def test_length_truncation_recovers_with_bounded_same_model_correction(
    case_assets: Any,
    storage: SQLiteStorage,
    version: str,
    target_kind: str,
) -> None:
    if target_kind == "advocate":
        target = case_assets.advocates[0].agent_id
        valid_payload = valid_advocate_payload()
    else:
        target = case_assets.judges[2].agent_id
        valid_payload = valid_judge_payload()
    truncated_usage = {
        "prompt_tokens": 10,
        "completion_tokens": 4096,
        "total_tokens": 4106,
        "cost": "0.004",
    }
    corrected_usage = {
        "prompt_tokens": 20,
        "completion_tokens": 30,
        "total_tokens": 50,
        "cost": "0.001",
    }
    transport = ScriptedAgentTransport(
        {
            target: [
                ScriptedResponse(
                    '{"position": "truncated fragment',
                    finish_reason="length",
                    usage=truncated_usage,
                ),
                ScriptedResponse(
                    json.dumps(valid_payload),
                    usage=corrected_usage,
                ),
            ]
        }
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets, version=version
        )
    )

    assert record.status == "completed"
    calls = transport.calls_for(target)
    assert len(calls) == 2
    expected_model = record.model_assignments[target]
    assert [call["model"] for call in calls] == [expected_model, expected_model]
    correction_text = calls[1]["text"]
    assert "VALIDATION_CORRECTION_REQUEST" in correction_text
    assert "finish_reason=length" in correction_text
    assert "fresh, complete and concise JSON" in correction_text
    assert "do not rely on or continue" in correction_text
    assert "truncated fragment" not in correction_text
    agent = next(
        agent
        for agent in list(record.advocates) + list(record.judges)
        if agent.agent_id == target
    )
    assert agent.output is not None
    assert agent.output.model_dump() == valid_payload
    observation = record.observability[target]
    assert observation is not None
    assert observation.correction_attempts == 1
    assert observation.attempts == 2
    assert observation.finish_reason == "stop"
    assert observation.prompt_tokens == 30
    assert observation.completion_tokens == 4126
    assert observation.total_tokens == 4156
    assert observation.cost == pytest.approx(0.005)
    assert observation.failure_category is None
    for other in list(record.advocates) + list(record.judges):
        if other.agent_id != target:
            assert record.observability[other.agent_id].correction_attempts == 0


def test_exhausted_length_truncation_fails_and_preserves_metadata(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    target = case_assets.advocates[0].agent_id
    usage = {
        "prompt_tokens": 10,
        "completion_tokens": 4096,
        "total_tokens": 4106,
        "cost": "0.002",
    }
    truncation = ScriptedResponse(
        '{"position": "still truncated',
        finish_reason="length",
        usage=usage,
    )
    transport = ScriptedAgentTransport({target: [truncation, truncation, truncation]})
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "failed"
    failed = [agent for agent in record.advocates if agent.status == "failed"]
    assert [agent.agent_id for agent in failed] == [target]
    assert failed[0].output is None
    assert failed[0].error is not None
    assert "provider response truncated" in failed[0].error
    assert "finish_reason=length" in failed[0].error
    assert "correction attempts exhausted" in failed[0].error
    assert all(agent.status == "pending" for agent in record.judges)
    calls = transport.calls_for(target)
    assert len(calls) == 3
    assert {call["model"] for call in calls} == {
        record.model_assignments[target]
    }
    observation = record.observability[target]
    assert observation is not None
    assert observation.correction_attempts == 2
    assert observation.attempts == 3
    assert observation.finish_reason == "length"
    assert observation.failure_category == "truncated_response"
    assert observation.prompt_tokens == 30
    assert observation.completion_tokens == 12288
    assert observation.total_tokens == 12318
    assert observation.cost == pytest.approx(0.006)
    assert record.observability[case_assets.judges[0].agent_id].attempts == 0


def test_content_filter_termination_is_not_corrected_and_preserves_usage(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    target = case_assets.advocates[1].agent_id
    usage = {
        "prompt_tokens": 11,
        "completion_tokens": 4,
        "total_tokens": 15,
        "cost": "0.0007",
    }
    transport = ScriptedAgentTransport(
        {
            target: [
                ScriptedResponse(
                    json.dumps(valid_advocate_payload()),
                    finish_reason="content_filter",
                    usage=usage,
                )
            ]
        }
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "failed"
    calls = transport.calls_for(target)
    assert len(calls) == 1
    assert "VALIDATION_CORRECTION_REQUEST" not in calls[0]["text"]
    # Only the single failed advocate call occurred; no correction requests.
    assert len(transport.calls) == 4
    failed = [agent for agent in record.advocates if agent.status == "failed"]
    assert [agent.agent_id for agent in failed] == [target]
    assert failed[0].output is None
    assert all(agent.status == "pending" for agent in record.judges)
    observation = record.observability[target]
    assert observation is not None
    assert observation.finish_reason == "content_filter"
    assert observation.failure_category == "incomplete_response"
    assert observation.correction_attempts == 0
    assert observation.attempts == 1
    assert observation.prompt_tokens == 11
    assert observation.completion_tokens == 4
    assert observation.total_tokens == 15
    assert observation.cost == pytest.approx(0.0007)


def test_other_incomplete_finish_reason_is_distinct_and_not_corrected(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    target = case_assets.judges[0].agent_id
    transport = ScriptedAgentTransport(
        {
            target: [
                ScriptedResponse(
                    json.dumps(valid_judge_payload()),
                    finish_reason="error",
                    usage=None,
                )
            ]
        }
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "incomplete"
    calls = transport.calls_for(target)
    assert len(calls) == 1
    assert "VALIDATION_CORRECTION_REQUEST" not in calls[0]["text"]
    assert sum(agent.status == "succeeded" for agent in record.judges) == 2
    observation = record.observability[target]
    assert observation is not None
    assert observation.finish_reason == "error"
    assert observation.failure_category == "incomplete_response"
    assert observation.correction_attempts == 0
    assert observation.attempts == 1
    assert observation.prompt_tokens is None
    assert observation.completion_tokens is None
    assert observation.total_tokens is None
    assert observation.cost is None


def test_finish_reason_is_sanitized_in_observability(
    case_assets: Any, storage: SQLiteStorage
) -> None:
    target = case_assets.advocates[0].agent_id
    unsafe_reason = "length\nAuthorization: Bearer sk-secret1234567890"
    transport = ScriptedAgentTransport(
        {
            target: [
                ScriptedResponse(
                    json.dumps(valid_advocate_payload()),
                    finish_reason=unsafe_reason,
                )
            ]
        }
    )
    client = make_live_client(case_assets, transport)
    record = run(
        TribunalOrchestrator(client, storage).run(
            case_assets.charge_sheet, case_assets
        )
    )

    assert record.status == "failed"
    assert len(transport.calls_for(target)) == 1
    observation = record.observability[target]
    assert observation is not None
    assert observation.finish_reason == "unknown"
    assert observation.failure_category == "incomplete_response"
    serialized = record.model_dump_json()
    assert "sk-secret1234567890" not in serialized
    assert "Authorization" not in serialized
    stored = storage.get_run(record.run_id)
    assert stored is not None
    assert stored.observability is not None
    assert stored.observability[target].finish_reason == "unknown"
