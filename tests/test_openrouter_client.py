from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from app.config import LLMSettings
from app.llm_client import (
    LLMClientError,
    LLMConfigurationError,
    LLMNetworkError,
    LLMRateLimitError,
    LLMAuthenticationError,
    LLMResponseError,
    LLMRequest,
    OpenRouterConfig,
    OpenRouterLLMClient,
)


def make_settings(**overrides: Any) -> LLMSettings:
    values: dict[str, Any] = {
        "mode": "openrouter",
        "api_key": "synthetic-openrouter-key",
        "model": "synthetic/openrouter-model",
        "base_url": "https://openrouter.test/api/v1",
        "timeout": 5.0,
        "max_retries": 2,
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
        base_url="https://openrouter.test/api/v1",
    )


def simple_request() -> LLMRequest:
    return LLMRequest(
        agent_id="advocate_def_one",
        role="advocate",
        messages=[
            {"role": "system", "content": "system prompt"},
            {"role": "user", "content": "user prompt"},
        ],
    )


def chat_response(
    content: Any,
    model: str = "synthetic/returned-model",
    usage: dict[str, Any] | None = None,
) -> httpx.Response:
    payload = {
        "id": "chatcmpl-test",
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
    }
    if usage is not None:
        payload["usage"] = usage
    return httpx.Response(200, json=payload)


def error_response(status: int, headers: dict[str, str] | None = None) -> httpx.Response:
    return httpx.Response(
        status,
        json={"error": {"message": f"HTTP {status}"}},
        headers=headers or {},
    )


class ScriptedTransport(httpx.BaseTransport):
    def __init__(self, script: list[tuple]) -> None:
        self.script = list(script)
        self.requests: list[httpx.Request] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if not self.script:
            return chat_response(json.dumps({"ok": True}))
        spec = self.script.pop(0)
        kind = spec[0]
        if kind == "response":
            return spec[1]
        if kind == "raise":
            raise spec[1]
        if kind == "status":
            return spec[1]
        raise AssertionError(f"unknown spec {spec!r}")


async def noop_sleep(_delay: float) -> None:
    return None


def make_client(
    script: list[tuple] | None = None,
    sleep: Any = None,
    **settings_overrides: Any,
) -> OpenRouterLLMClient:
    transport = ScriptedTransport(script or [])
    settings = make_settings(**settings_overrides)
    return OpenRouterLLMClient(
        config=make_config(),
        transport=transport,
        settings=settings,
        sleep=sleep if sleep is not None else noop_sleep,
    )


def run(coro):
    return asyncio.run(coro)


def test_successful_request_structure_and_observation() -> None:
    client = make_client()
    request = simple_request()
    result = run(client.complete(request))
    assert json.loads(result) == {"ok": True}
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.agent_id == request.agent_id
    assert observation.execution_mode == "live"
    assert observation.requested_model == "synthetic/openrouter-model"
    assert observation.actual_model == "synthetic/returned-model"
    assert observation.attempts == 1
    assert observation.failure_category is None
    assert observation.prompt_tokens is None
    assert observation.completion_tokens is None
    assert observation.total_tokens is None
    assert observation.cost is None


def test_request_sends_authorization_model_and_structured_json_request() -> None:
    script: list[tuple] = [(("response", chat_response(json.dumps({"ok": True}))))]
    client = make_client(script)
    request = simple_request()
    run(client.complete(request))
    transport_requests = [call for call in _transport_requests(client)]
    assert len(transport_requests) == 1
    http_request = transport_requests[0]
    assert str(http_request.url).endswith("/chat/completions")
    assert http_request.headers["Authorization"] == "Bearer synthetic-openrouter-key"
    body = json.loads(http_request.content)
    assert body["model"] == "synthetic/openrouter-model"
    assert body["response_format"] == {"type": "json_object"}
    assert isinstance(body["messages"], list) and len(body["messages"]) == 2


def _transport_requests(client: OpenRouterLLMClient) -> list[httpx.Request]:
    transport = client.transport
    assert isinstance(transport, ScriptedTransport)
    return transport.requests


def test_usage_and_cost_are_recorded() -> None:
    usage = {"prompt_tokens": 11, "completion_tokens": 7, "total_tokens": 18, "cost": "0.00042"}
    script: list[tuple] = [(("response", chat_response(json.dumps({"ok": True}), usage=usage)))]
    client = make_client(script)
    request = simple_request()
    run(client.complete(request))
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.prompt_tokens == 11
    assert observation.completion_tokens == 7
    assert observation.total_tokens == 18
    assert observation.cost == pytest.approx(0.00042)


def test_rate_limit_is_retried_and_retry_after_is_respected() -> None:
    retry = error_response(429, headers={"Retry-After": "0"})
    script: list[tuple] = [(("status", retry)), (("response", chat_response(json.dumps({"ok": True}))))]
    client = make_client(script)
    request = simple_request()
    result = run(client.complete(request))
    assert json.loads(result) == {"ok": True}
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.attempts == 2
    assert observation.failure_category is None
    assert len(_transport_requests(client)) == 2


def test_retry_exhaustion_raises_rate_limit() -> None:
    script: list[tuple] = [(("status", error_response(429)))] * 5
    client = make_client(script, max_retries=1)
    request = simple_request()
    with pytest.raises(LLMRateLimitError):
        run(client.complete(request))
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.failure_category == "rate_limit"
    assert observation.attempts == 2
    assert len(_transport_requests(client)) == 2


def test_authentication_failure_is_not_retried() -> None:
    script: list[tuple] = [(("status", error_response(401)))] * 5
    client = make_client(script)
    request = simple_request()
    with pytest.raises(LLMAuthenticationError):
        run(client.complete(request))
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.failure_category == "authentication"
    assert observation.attempts == 1
    assert len(_transport_requests(client)) == 1


def test_network_error_is_retried() -> None:
    import httpx as _httpx

    transport = ScriptedTransport(
        [(("raise", _httpx.ConnectError("boom"))), (("response", chat_response(json.dumps({"ok": True}))))]
    )
    client = OpenRouterLLMClient(
        config=make_config(),
        transport=transport,
        settings=make_settings(),
        sleep=noop_sleep,
    )
    request = simple_request()
    result = run(client.complete(request))
    assert json.loads(result) == {"ok": True}
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.attempts == 2
    assert observation.failure_category is None


def test_malformed_completion_is_an_error() -> None:
    script: list[tuple] = [(("response", chat_response("not json at all")))]
    client = make_client(script)
    request = simple_request()
    with pytest.raises(LLMResponseError):
        run(client.complete(request))
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.failure_category == "malformed_response"


def test_missing_configuration_raises() -> None:
    import os

    old_key = os.getenv("OPENROUTER_API_KEY")
    old_model = os.getenv("OPENROUTER_MODEL")
    os.environ.pop("OPENROUTER_API_KEY", None)
    os.environ.pop("OPENROUTER_MODEL", None)
    try:
        with pytest.raises(LLMConfigurationError):
            OpenRouterConfig.from_env()
    finally:
        if old_key is not None:
            os.environ["OPENROUTER_API_KEY"] = old_key
        if old_model is not None:
            os.environ["OPENROUTER_MODEL"] = old_model


def test_concurrency_limit_defaults_to_one() -> None:
    import time

    active = 0
    peak = 0
    lock = asyncio.Lock()

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.05)
        active -= 1
        return chat_response(json.dumps({"ok": True}))

    class AsyncTransport(httpx.BaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            return await handler(request)

    client = OpenRouterLLMClient(
        config=make_config(),
        transport=AsyncTransport(),
        settings=make_settings(max_concurrency=1),
        sleep=noop_sleep,
    )
    requests = [simple_request() for _ in range(3)]

    async def go() -> None:
        await asyncio.gather(*(client.complete(request) for request in requests))

    run(go())
    assert peak == 1
    observations = [client.get_observation(r.agent_id) for r in requests]
    assert all(obs is not None and obs.attempts == 1 for obs in observations)


def test_concurrency_limit_is_configurable() -> None:
    import asyncio

    active = 0
    peak = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.05)
        active -= 1
        return chat_response(json.dumps({"ok": True}))

    class AsyncTransport(httpx.BaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            return await handler(request)

    client = OpenRouterLLMClient(
        config=make_config(),
        transport=AsyncTransport(),
        settings=make_settings(max_concurrency=3),
        sleep=noop_sleep,
    )
    requests = [simple_request() for _ in range(5)]

    async def go() -> None:
        await asyncio.gather(*(client.complete(request) for request in requests))

    run(go())
    assert peak == 3


def test_retry_after_is_respected_and_recorded() -> None:
    import httpx as _httpx

    delays: list[float] = []

    async def recording_sleep(delay: float) -> None:
        delays.append(delay)

    retry = _httpx.Response(429, json={"error": {"message": "rate limited"}}, headers={"Retry-After": "0.25"})
    script: list[tuple] = [(("status", retry)), (("response", chat_response(json.dumps({"ok": True}))))]
    client = make_client(script, sleep=recording_sleep)
    request = simple_request()
    result = run(client.complete(request))
    assert json.loads(result) == {"ok": True}
    assert len(delays) == 1
    assert 0.2 <= delays[0] <= 0.3


def test_timeout_is_an_error() -> None:
    import httpx as _httpx

    class TimeoutTransport(httpx.BaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            raise _httpx.ReadTimeout("synthetic read timeout")

    client = OpenRouterLLMClient(
        config=make_config(),
        transport=TimeoutTransport(),
        settings=make_settings(max_retries=0),
        sleep=noop_sleep,
    )
    request = simple_request()
    from app.llm_client import LLMTimeoutError

    with pytest.raises(LLMTimeoutError):
        run(client.complete(request))
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.failure_category == "timeout"


def test_total_time_budget_is_enforced() -> None:
    import asyncio

    class SlowFailTransport(httpx.BaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            await asyncio.sleep(0.2)
            return error_response(500)

    client = OpenRouterLLMClient(
        config=make_config(),
        transport=SlowFailTransport(),
        settings=make_settings(max_retries=2, total_time_budget=0.3),
        sleep=noop_sleep,
    )
    request = simple_request()
    from app.llm_client import LLMExecutionBudgetExceeded

    with pytest.raises(LLMExecutionBudgetExceeded):
        run(client.complete(request))
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.failure_category == "time_budget_exceeded"


def test_transient_server_error_is_retried() -> None:
    import httpx as _httpx

    error = _httpx.Response(500, json={"error": {"message": "boom"}})
    script: list[tuple] = [
        (("status", error)),
        (("status", error)),
        (("response", chat_response(json.dumps({"ok": True})))),
    ]
    client = make_client(script)
    request = simple_request()
    result = run(client.complete(request))
    assert json.loads(result) == {"ok": True}
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.attempts == 3
    assert len(_transport_requests(client)) == 3


def test_missing_usage_remains_unknown() -> None:
    payload = {
        "id": "chatcmpl-test",
        "model": "synthetic/returned-model",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": json.dumps({"ok": True})},
                "finish_reason": "stop",
            }
        ],
    }
    response = httpx.Response(200, json=payload)
    script: list[tuple] = [(("response", response))]
    client = make_client(script)
    request = simple_request()
    run(client.complete(request))
    observation = client.get_observation(request.agent_id)
    assert observation is not None
    assert observation.prompt_tokens is None
    assert observation.completion_tokens is None
    assert observation.total_tokens is None
    assert observation.cost is None
