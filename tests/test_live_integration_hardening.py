from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from app.config import ConfigError
from app.llm_client import (
    LLMClientError,
    LLMRequest,
    LLMResponseError,
    MockLLMClient,
    OpenRouterConfig,
)
from app.schemas import LLMObservation

from test_openrouter_client import (
    ScriptedTransport,
    chat_response,
    error_response,
    make_client,
    make_config,
    make_settings,
    noop_sleep,
    run,
    simple_request,
)


def truncated_response() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "chatcmpl-test",
            "model": "synthetic/returned-model",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": '{"ok": true}'},
                    "finish_reason": "length",
                }
            ],
        },
    )


def provider_error_payload_response() -> httpx.Response:
    return httpx.Response(
        200,
        json={"error": {"message": "provider exploded"}},
    )


def missing_model_response() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "chatcmpl-test",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": '{"ok": true}'},
                    "finish_reason": "stop",
                }
            ],
        },
    )


def invalid_usage_response() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "chatcmpl-test",
            "model": "synthetic/returned-model",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": '{"ok": true}'},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": "-3",
                "completion_tokens": "many",
                "total_tokens": "abc",
                "cost": "not-a-number",
            },
        },
    )


def test_openrouter_config_rejects_non_official_endpoint() -> None:
    for bad in (
        "https://openrouter.test/api/v1",
        "http://openrouter.ai/api/v1",
        "https://evil.test/api/v1",
        "https://user:pass@openrouter.ai/api/v1",
        "https://openrouter.ai/api/v1?x=1",
        "https://openrouter.ai/api/v1#frag",
        "https://openrouter.ai:8443/api/v1",
    ):
        with pytest.raises(ConfigError):
            OpenRouterConfig(
                api_key="synthetic-key",
                model="synthetic/model",
                base_url=bad,
            )


def test_truncated_completion_is_rejected_with_finish_reason_metadata() -> None:
    from app.llm_client import LLMTruncatedOutputError

    client = make_client([(("response", truncated_response()))])
    request = simple_request()
    with pytest.raises(LLMTruncatedOutputError):
        run(client.complete(request))
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.failure_category == "truncated_response"
    assert observation.finish_reason == "length"
    assert observation.actual_model == "synthetic/returned-model"
    assert observation.attempts == 1


def test_provider_error_payload_is_rejected() -> None:
    client = make_client([(("response", provider_error_payload_response()))])
    with pytest.raises(LLMResponseError):
        run(client.complete(simple_request()))


def test_missing_actual_model_is_unknown() -> None:
    client = make_client([(("response", missing_model_response()))])
    request = simple_request()
    run(client.complete(request))
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.actual_model is None


def test_invalid_usage_metrics_remain_unknown() -> None:
    client = make_client([(("response", invalid_usage_response()))])
    request = simple_request()
    run(client.complete(request))
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.prompt_tokens is None
    assert observation.completion_tokens is None
    assert observation.total_tokens is None
    assert observation.cost is None


def test_completion_token_limit_is_enforced_for_usage() -> None:
    usage = {"prompt_tokens": 1, "completion_tokens": 20, "total_tokens": 21}
    client = make_client(
        [(("response", chat_response(json.dumps({"ok": True}), usage=usage)))],
        max_completion_tokens=10,
    )
    with pytest.raises(LLMResponseError):
        run(client.complete(simple_request()))


def test_provider_requests_send_max_tokens_and_long_valid_json_is_allowed() -> None:
    payload = json.dumps({"ok": True, "padding": "x" * 200})
    client = make_client(
        [(("response", chat_response(payload)))],
        max_completion_tokens=5,
    )
    result = run(client.complete(simple_request()))
    assert json.loads(result)["ok"] is True
    assert len(client.transport.requests) == 1
    body = json.loads(client.transport.requests[0].content)
    assert body["max_tokens"] == 5
    observation = client.get_observation(simple_request().agent_id)
    assert observation is not None
    assert observation.failure_category is None


def test_redirect_status_is_not_followed() -> None:
    redirect = httpx.Response(302, headers={"Location": "https://evil.test"})
    client = make_client([(("status", redirect))])
    with pytest.raises(LLMResponseError):
        run(client.complete(simple_request()))
    assert len(client.transport.requests) == 1


def test_unexpected_status_is_an_error_without_retry() -> None:
    client = make_client([(("status", error_response(404)))])
    with pytest.raises(LLMResponseError):
        run(client.complete(simple_request()))
    observation = client.get_observation(simple_request().agent_id)
    assert observation is not None
    assert observation.failure_category == "malformed_response"
    assert observation.attempts == 1
    assert len(client.transport.requests) == 1


def test_run_scope_binds_observations_to_the_run() -> None:
    client = MockLLMClient()
    client.set_run_scope("run-1")
    request = LLMRequest(
        agent_id="adv_test",
        role="advocate",
        messages=[{"role": "user", "content": "no fact ids here"}],
    )
    with pytest.raises(LLMClientError):
        run(client.complete(request))
    observation = client.get_observation("adv_test", run_id="run-1")
    assert isinstance(observation, LLMObservation)
    assert observation.agent_id == "adv_test"
    assert observation.run_id == "run-1"
    assert client.get_observation("adv_test", run_id="run-2") is None
    assert client.get_observation("adv_test") is not None
    client.set_run_scope("run-2")
    assert client.get_observation("adv_test", run_id="run-1") is None
    assert client.get_observation("adv_test") is None


def test_hard_deadline_exceeded_while_waiting_for_a_slot() -> None:
    import time

    class SlowTransport(httpx.BaseTransport):
        def __init__(self) -> None:
            self.count = 0

        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            self.count += 1
            await asyncio.sleep(0.05 if self.count == 1 else 0.3)
            return chat_response(json.dumps({"ok": True}))

    client = make_client([], max_concurrency=1, total_time_budget=0.2)
    client.transport = SlowTransport()
    requests = [simple_request() for _ in range(2)]

    async def go() -> list[Any]:
        return await asyncio.gather(
            client.complete(requests[0]),
            client.complete(requests[1]),
            return_exceptions=True,
        )

    results = run(go())
    from app.llm_client import LLMExecutionBudgetExceeded

    assert isinstance(results[1], LLMExecutionBudgetExceeded)
    assert isinstance(results[0], str)
    assert json.loads(results[0]) == {"ok": True}


def test_total_time_budget_exceeded_during_retries() -> None:
    import time

    class FlakyTransport(httpx.BaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            await asyncio.sleep(0.05)
            return error_response(500)

    client = make_client(
        [],
        max_retries=5,
        total_time_budget=0.15,
        backoff_base_delay=0.01,
        backoff_multiplier=1.0,
    )
    client.transport = FlakyTransport()
    from app.llm_client import LLMExecutionBudgetExceeded

    with pytest.raises(LLMExecutionBudgetExceeded):
        run(client.complete(simple_request()))
    observation = client.get_observation(simple_request().agent_id)
    assert observation is not None
    assert observation.failure_category == "time_budget_exceeded"


def test_as_int_rejects_invalid_values() -> None:
    from app.llm_client import _as_int

    for value in (-1, "-1", "abc", None, True, 1.5, float("nan"), float("inf")):
        assert _as_int(value) is None


def test_as_int_accepts_valid_values() -> None:
    from app.llm_client import _as_int

    assert _as_int(5) == 5
    assert _as_int(5.0) == 5
    assert _as_int("5") == 5


def test_as_float_rejects_invalid_values() -> None:
    from app.llm_client import _as_float

    for value in (-1, "-1", "abc", None, True, float("nan"), float("inf")):
        assert _as_float(value) is None


def test_as_float_accepts_valid_values() -> None:
    from app.llm_client import _as_float

    assert _as_float(0.5) == 0.5
    assert _as_float("0.5") == 0.5


def test_server_error_without_retries_is_an_error() -> None:
    client = make_client([(("status", error_response(500)))], max_retries=0)
    from app.llm_client import LLMServerError

    with pytest.raises(LLMServerError):
        run(client.complete(simple_request()))
    observation = client.get_observation(simple_request().agent_id)
    assert observation is not None
    assert observation.failure_category == "server_error"
    assert observation.attempts == 1
    assert len(client.transport.requests) == 1
