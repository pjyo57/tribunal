from __future__ import annotations

import asyncio
import hashlib
import json
import os
import random
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import load_llm_settings
from app.schemas import LLMObservation


class LLMClientError(RuntimeError):
    pass


class UnsupportedExecutionModeError(LLMClientError):
    pass


class LLMConfigurationError(LLMClientError):
    pass


class LLMAuthenticationError(LLMClientError):
    pass


class LLMRateLimitError(LLMClientError):
    pass


class LLMTimeoutError(LLMClientError):
    pass


class LLMNetworkError(LLMClientError):
    pass


class LLMServerError(LLMClientError):
    pass


class LLMExecutionBudgetExceeded(LLMClientError):
    pass


class LLMResponseError(LLMClientError):
    pass


@dataclass(frozen=True)
class LLMRequest:
    agent_id: str
    role: str
    messages: list[dict[str, str]]


class LLMClient(ABC):
    execution_mode: str = "unspecified"
    model_configuration: dict[str, Any] = {}

    def get_observation(self, agent_id: str) -> LLMObservation | None:
        return None

    @abstractmethod
    async def complete(self, request: LLMRequest) -> str:
        """Return the raw model output as text (expected to be JSON)."""


def failure_category_for_error(exc: BaseException) -> str:
    if isinstance(exc, LLMAuthenticationError):
        return "authentication"
    if isinstance(exc, LLMRateLimitError):
        return "rate_limit"
    if isinstance(exc, LLMTimeoutError):
        return "timeout"
    if isinstance(exc, LLMNetworkError):
        return "network"
    if isinstance(exc, LLMServerError):
        return "server_error"
    if isinstance(exc, LLMExecutionBudgetExceeded):
        return "time_budget_exceeded"
    if isinstance(exc, LLMResponseError):
        return "malformed_response"
    if isinstance(exc, LLMClientError):
        return "client_error"
    return "unknown"


def extract_json_payload(text: str) -> dict[str, Any]:
    """Extract the single JSON object from a model completion text.

    The model may wrap the JSON object in markdown fences or prose; the
    extracted value must be a JSON object.
    """
    if not isinstance(text, str) or not text.strip():
        raise LLMResponseError("provider returned an empty completion")
    candidate = text.strip()
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start == -1 or end <= start:
            raise LLMResponseError("provider completion is not valid JSON") from None
        try:
            payload = json.loads(candidate[start : end + 1])
        except json.JSONDecodeError as exc:
            raise LLMResponseError(
                "provider completion is not valid JSON"
            ) from exc
    if not isinstance(payload, dict):
        raise LLMResponseError("provider completion must be a JSON object")
    return payload


def _parse_retry_after(value: str | None) -> float | None:
    if not value:
        return None
    value = value.strip()
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    from email.utils import parsedate_to_datetime

    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        return None
    import datetime as dt

    return max(0.0, (parsed - dt.datetime.now(parsed.tzinfo)).total_seconds())


def _extract_fact_ids(messages: list[dict[str, str]]) -> list[str]:
    found: list[str] = []
    pattern = re.compile(r'"fact_id"\s*:\s*"([^"]+)"')
    for message in messages:
        for match in pattern.findall(message.get("content", "")):
            if match not in found:
                found.append(match)
    return found


def _extract_side(messages: list[dict[str, str]]) -> str:
    pattern = re.compile(r'"side"\s*:\s*"(defense|prosecution)"')
    for message in messages:
        match = pattern.search(message.get("content", ""))
        if match:
            return match.group(1)
    return "defense"


def _fact_at(fact_ids: list[str], index: int) -> str:
    return fact_ids[index % len(fact_ids)]


def _mock_advocate_payload(
    agent_id: str,
    side: str,
    fact_ids: list[str],
) -> dict[str, Any]:
    claim = "not justified" if side == "prosecution" else "justified"
    return {
        "position": (
            f"[MOCK OUTPUT] As a simulated {side} advocate, {agent_id} argues that "
            f"the killing was {claim} based on the supplied charge-sheet facts."
        ),
        "argument": [
            {
                "point": (
                    f"[MOCK OUTPUT] Point {index}: deterministic mock argument "
                    f"grounded structurally in charge-sheet fact {fact_id}."
                ),
                "fact_ids": [fact_id],
            }
            for index, fact_id in enumerate(
                [_fact_at(fact_ids, 0), _fact_at(fact_ids, 1), _fact_at(fact_ids, 2)],
                start=1,
            )
        ],
        "strongest_point_against": {
            "point": (
                "[MOCK OUTPUT] The strongest opposing mock point is that the "
                "factual record leaves the future uncertain."
            ),
            "response": (
                "[MOCK OUTPUT] The mock advocate answers that the same record "
                "supports a reasonable concern about likely harm."
            ),
        },
        "doubt": (
            "[MOCK OUTPUT] One unclear fact that could change this mock outcome "
            "is whether a non-lethal alternative was realistically available."
        ),
        "closing": (
            "[MOCK OUTPUT] This is a deterministic mock closing statement for "
            "testing only, not a genuine AI judgment. It argues the simulated "
            "advocate side from the supplied facts and leaves the verdict to "
            "the independent judges."
        ),
    }


def _mock_verdict(agent_id: str) -> str:
    known = {
        "judge_a": "JUSTIFIED",
        "judge_b": "NOT JUSTIFIED",
        "judge_c": "JUSTIFIED",
    }
    if agent_id in known:
        return known[agent_id]
    digest = hashlib.sha256(agent_id.encode("utf-8")).digest()[0]
    return "JUSTIFIED" if digest % 2 == 0 else "NOT JUSTIFIED"


def _mock_judge_payload(agent_id: str, fact_ids: list[str]) -> dict[str, Any]:
    first = _fact_at(fact_ids, 0)
    second = _fact_at(fact_ids, 1)
    return {
        "verdict": _mock_verdict(agent_id),
        "main_principle": (
            f"[MOCK OUTPUT] {agent_id} applies a deterministic mock version of "
            "its assigned principle."
        ),
        "reasons": [
            (
                f"[MOCK OUTPUT] Reason 1: deterministic mock reasoning based on "
                f"charge-sheet fact {first}."
            ),
            (
                f"[MOCK OUTPUT] Reason 2: deterministic mock reasoning based on "
                f"charge-sheet fact {second}."
            ),
        ],
        "strongest_objection": {
            "objection": (
                "[MOCK OUTPUT] The strongest mock objection is that the record "
                "supports a different reading of the same facts."
            ),
            "response": (
                "[MOCK OUTPUT] The mock judge answers that its assigned principle "
                "gives greater weight to the stated facts."
            ),
        },
        "doubt": (
            "[MOCK OUTPUT] The mock assumption most likely to flip this verdict "
            "is that the available non-lethal alternatives were ineffective."
        ),
    }


class MockLLMClient(LLMClient):
    """Deterministic mock client for tests and local mock-mode execution.

    Mock outputs are synthetic fixtures, not genuine AI judgments. They are
    labeled with "[MOCK OUTPUT]" in textual fields. Verdicts remain exact
    allowed values.
    """

    execution_mode = "mock"
    model_configuration = {
        "provider": "mock",
        "mode": "mock",
        "model": "deterministic-mock",
    }

    def __init__(
        self,
        fail_agents: set[str] | None = None,
        malformed_outputs: dict[str, str] | None = None,
    ) -> None:
        self.fail_agents = set(fail_agents or set())
        self.malformed_outputs = dict(malformed_outputs or {})
        self._observations: dict[str, LLMObservation] = {}

    def get_observation(self, agent_id: str) -> LLMObservation | None:
        return self._observations.get(agent_id)

    async def complete(self, request: LLMRequest) -> str:
        started = time.monotonic()
        try:
            text = self._produce_output(request)
        except BaseException as exc:
            self._observations[request.agent_id] = LLMObservation(
                agent_id=request.agent_id,
                execution_mode=self.execution_mode,
                requested_model=None,
                attempts=1,
                latency_seconds=time.monotonic() - started,
                failure_category=failure_category_for_error(exc),
            )
            raise
        self._observations[request.agent_id] = LLMObservation(
            agent_id=request.agent_id,
            execution_mode=self.execution_mode,
            requested_model=None,
            attempts=1,
            latency_seconds=time.monotonic() - started,
        )
        return text

    def _produce_output(self, request: LLMRequest) -> str:
        if request.agent_id in self.fail_agents:
            raise LLMClientError(f"simulated provider failure for {request.agent_id}")
        if request.agent_id in self.malformed_outputs:
            return self.malformed_outputs[request.agent_id]

        fact_ids = _extract_fact_ids(request.messages)
        if not fact_ids:
            raise LLMClientError(
                f"mock client could not find charge-sheet fact IDs for {request.agent_id}"
            )
        if request.role == "advocate":
            side = _extract_side(request.messages)
            payload = _mock_advocate_payload(request.agent_id, side, fact_ids)
        elif request.role == "judge":
            payload = _mock_judge_payload(request.agent_id, fact_ids)
        else:
            raise LLMClientError(f"unsupported agent role {request.role!r}")
        return json.dumps(payload, ensure_ascii=False)


@dataclass(frozen=True)
class OpenRouterConfig:
    api_key: str
    model: str
    base_url: str

    @classmethod
    def from_env(cls) -> "OpenRouterConfig":
        api_key = os.getenv("OPENROUTER_API_KEY")
        model = os.getenv("OPENROUTER_MODEL")
        base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
        if not api_key:
            raise LLMConfigurationError(
                "OPENROUTER_API_KEY is required for openrouter mode"
            )
        if not model:
            raise LLMConfigurationError(
                "OPENROUTER_MODEL is required for openrouter mode"
            )
        return cls(api_key=api_key, model=model, base_url=base_url)


_RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}
_NON_RETRYABLE_STATUS = {400, 401, 403}


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


class OpenRouterLLMClient(LLMClient):
    """Asynchronous OpenRouter client.

    The client uses httpx, sends one chat completion request per LLMRequest,
    requests structured JSON output, retries transient failures with
    bounded exponential backoff (respecting Retry-After), enforces a total
    execution time budget, and records per-agent observability metadata.
    Authentication failures and configuration errors are never retried.
    """

    execution_mode = "live"

    def __init__(
        self,
        config: OpenRouterConfig | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        settings: Any | None = None,
        sleep: Any | None = None,
    ) -> None:
        if config is None:
            config = OpenRouterConfig.from_env()
        self.config = config
        if settings is None:
            settings = load_llm_settings()
        self.settings = settings
        self.transport = transport
        self._sleep = sleep or asyncio.sleep
        self._observations: dict[str, LLMObservation] = {}
        self._semaphore = asyncio.Semaphore(max(1, self.settings.max_concurrency))

    @property
    def model_configuration(self) -> dict[str, Any]:
        return {
            "provider": "openrouter",
            "mode": "live",
            "model": self.config.model,
            "base_url": self.config.base_url,
        }

    def get_observation(self, agent_id: str) -> LLMObservation | None:
        return self._observations.get(agent_id)

    async def complete(self, request: LLMRequest) -> str:
        started = time.monotonic()
        observation = LLMObservation(
            agent_id=request.agent_id,
            execution_mode=self.execution_mode,
            requested_model=self.config.model,
        )
        state: dict[str, int] = {}
        try:
            async with self._semaphore:
                text, usage, actual_model, attempts = (
                    await self._complete_with_retries(request, state)
                )
            observation.actual_model = actual_model
            observation.attempts = attempts
            observation.latency_seconds = time.monotonic() - started
            if usage is not None:
                if usage.get("prompt_tokens") is not None:
                    observation.prompt_tokens = usage["prompt_tokens"]
                if usage.get("completion_tokens") is not None:
                    observation.completion_tokens = usage["completion_tokens"]
                if usage.get("total_tokens") is not None:
                    observation.total_tokens = usage["total_tokens"]
                if usage.get("cost") is not None:
                    observation.cost = usage["cost"]
            self._observations[request.agent_id] = observation
            return text
        except BaseException as exc:
            observation.attempts = state.get("attempts", 1)
            observation.latency_seconds = time.monotonic() - started
            observation.failure_category = failure_category_for_error(exc)
            self._observations[request.agent_id] = observation
            raise

    async def _complete_with_retries(
        self,
        request: LLMRequest,
        state: dict[str, int] | None = None,
    ) -> tuple[str, dict[str, Any] | None, str, int]:
        body = self._build_body(request)
        started = time.monotonic()
        attempt = 0
        deadline = started + self.settings.total_time_budget
        while True:
            if time.monotonic() > deadline:
                raise LLMExecutionBudgetExceeded(
                    "total execution time budget exceeded"
                )
            attempts = attempt + 1
            if state is not None:
                state["attempts"] = attempts
            try:
                response = await self._do_http_request(body)
            except httpx.TimeoutException:
                if attempt >= self.settings.max_retries:
                    raise LLMTimeoutError(
                        "request timed out after bounded retries"
                    ) from None
                await self._await_retry_delay(
                    deadline, self._backoff_delay(attempt)
                )
                attempt += 1
                continue
            except httpx.TransportError:
                if attempt >= self.settings.max_retries:
                    raise LLMNetworkError(
                        "network failure after bounded retries"
                    ) from None
                await self._await_retry_delay(
                    deadline, self._backoff_delay(attempt)
                )
                attempt += 1
                continue
            status = response.status_code
            if status in _NON_RETRYABLE_STATUS:
                raise self._http_status_error(status)
            if status in _RETRYABLE_STATUS:
                if attempt >= self.settings.max_retries:
                    if status == 429:
                        raise LLMRateLimitError(
                            f"HTTP {status} after bounded retries"
                        ) from None
                    raise LLMServerError(
                        f"HTTP {status} after bounded retries"
                    ) from None
                retry_after = _parse_retry_after(response.headers.get("retry-after"))
                await self._await_retry_delay(
                    deadline, self._retry_delay(attempt, retry_after)
                )
                attempt += 1
                continue
            text, usage, actual_model = self._parse_response(response)
            # The completion must be structured JSON; malformed output is
            # an explicit failure, never a silent mock fallback.
            extract_json_payload(text)
            return (text, usage, actual_model, attempts)

    def _build_body(self, request: LLMRequest) -> dict[str, Any]:
        return {
            "model": self.config.model,
            "messages": request.messages,
            "response_format": {"type": "json_object"},
        }

    def _chat_url(self) -> str:
        base = self.config.base_url.rstrip("/")
        return f"{base}/chat/completions"

    def _auth_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

    async def _do_http_request(self, body: dict[str, Any]) -> httpx.Response:
        headers = self._auth_headers()
        if self.transport is not None:
            request = httpx.Request(
                "POST", self._chat_url(), json=body, headers=headers
            )
            return await self.transport.handle_async_request(request)
        async with httpx.AsyncClient(timeout=self.settings.timeout) as client:
            return await client.post(
                self._chat_url(), json=body, headers=headers
            )

    def _parse_response(
        self, response: httpx.Response
    ) -> tuple[str, dict[str, Any] | None, str]:
        try:
            payload = response.json()
        except ValueError:
            raise LLMResponseError(
                "provider returned a non-JSON response body"
            ) from None
        if not isinstance(payload, dict):
            raise LLMResponseError("provider response body must be a JSON object")
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise LLMResponseError("provider response has no chat choices")
        message = choices[0].get("message")
        if not isinstance(message, dict):
            raise LLMResponseError("provider response has no message")
        content = message.get("content")
        if isinstance(content, list):
            parts = []
            for part in content:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    parts.append(part["text"])
            content = "".join(parts)
        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError("provider response has empty message content")
        usage_raw = payload.get("usage")
        usage: dict[str, Any] | None = None
        if isinstance(usage_raw, dict):
            usage = {
                "prompt_tokens": _as_int(usage_raw.get("prompt_tokens")),
                "completion_tokens": _as_int(usage_raw.get("completion_tokens")),
                "total_tokens": _as_int(usage_raw.get("total_tokens")),
                "cost": _as_float(usage_raw.get("cost")),
            }
        actual_model = payload.get("model")
        if not isinstance(actual_model, str) or not actual_model:
            actual_model = self.config.model
        return content, usage, actual_model

    def _http_status_error(self, status: int) -> LLMClientError:
        if status in (401, 403):
            return LLMAuthenticationError(
                f"HTTP {status}: invalid API key or permissions"
            )
        return LLMResponseError(f"HTTP {status}: unexpected provider status")

    def _backoff_delay(self, attempt: int) -> float:
        base = self.settings.backoff_base_delay * (
            self.settings.backoff_multiplier ** attempt
        )
        jitter = random.uniform(0.5, 1.5)
        return max(0.0, base * jitter)

    def _retry_delay(self, attempt: int, retry_after: float | None) -> float:
        if retry_after is not None:
            return max(0.0, retry_after)
        return self._backoff_delay(attempt)

    async def _await_retry_delay(self, deadline: float, delay: float) -> None:
        remaining = deadline - time.monotonic()
        if delay > remaining:
            delay = max(0.0, remaining)
        if delay > 0:
            await self._sleep(delay)


def build_llm_client(mode: str | None = None, config: Any | None = None) -> LLMClient:
    del config
    resolved = (mode or os.getenv("TRIBUNAL_LLM_MODE") or "mock").strip().lower()
    if resolved == "mock":
        return MockLLMClient()
    if resolved == "openrouter":
        settings = load_llm_settings()
        if settings.api_key is None or settings.model is None:
            raise LLMConfigurationError(
                "OpenRouter mode requires OPENROUTER_API_KEY and OPENROUTER_MODEL"
            )
        client_config = OpenRouterConfig(
            api_key=settings.api_key,
            model=settings.model,
            base_url=settings.base_url,
        )
        return OpenRouterLLMClient(
            config=client_config,
            settings=settings,
        )
    raise UnsupportedExecutionModeError(
        f"Unsupported execution mode {resolved!r}; supported modes: mock, openrouter"
    )
