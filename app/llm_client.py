from __future__ import annotations

import asyncio
import hashlib
import json
import random
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import validate_openrouter_base_url
from app.model_assignments import (
    DEFAULT_VERSION1_MODEL,
    default_version2_models,
)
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


class LLMIncompleteResponseError(LLMResponseError):
    """Provider returned a response that did not finish normally."""

    def __init__(self, message: str, finish_reason: str | None = None) -> None:
        super().__init__(message)
        self.finish_reason = finish_reason


class LLMTruncatedOutputError(LLMIncompleteResponseError):
    """Provider stopped because the configured token limit was reached."""


class LLMMalformedOutputError(LLMResponseError):
    """Provider returned a response whose model output could not be used."""


@dataclass(frozen=True)
class LLMRequest:
    agent_id: str
    role: str
    messages: list[dict[str, str]]
    run_id: str | None = None
    model: str | None = None
    deadline: float | None = None


class LLMClient(ABC):
    execution_mode: str = "unspecified"
    model_configuration: dict[str, Any] = {}

    _run_scope: str | None = None

    def __init__(self) -> None:
        self._observations: dict[tuple[str | None, str], LLMObservation] = {}
        self._version1_model = DEFAULT_VERSION1_MODEL
        self._version2_models = default_version2_models()

    @property
    def version1_model(self) -> str:
        return self._version1_model

    @property
    def version2_models(self) -> dict[str, str]:
        return dict(self._version2_models)

    @property
    def deliberation_time_budget(self) -> float | None:
        return None

    def set_run_scope(self, run_id: str | None = None) -> None:
        """Compatibility helper for direct client callers.

        Orchestrated runs pass an explicit ``run_id`` on each request and
        clean up their own observations instead of mutating a shared scope.
        """
        self._run_scope = run_id
        self._observations = {}

    def _observation_key(
        self, agent_id: str, run_id: str | None
    ) -> tuple[str | None, str]:
        return (run_id, agent_id)

    def _record_observation(
        self,
        observation: LLMObservation,
        run_id: str | None,
    ) -> None:
        key = self._observation_key(observation.agent_id, run_id)
        self._observations[key] = observation

    def get_observation(
        self, agent_id: str, run_id: str | None = None
    ) -> LLMObservation | None:
        effective_run_id = run_id if run_id is not None else self._run_scope
        return self._observations.get((effective_run_id, agent_id))

    def clear_run_observations(self, run_id: str) -> None:
        self._observations = {
            key: observation
            for key, observation in self._observations.items()
            if key[0] != run_id
        }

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
    if isinstance(exc, LLMTruncatedOutputError):
        return "truncated_response"
    if isinstance(exc, LLMIncompleteResponseError):
        return "incomplete_response"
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
        raise LLMMalformedOutputError("provider returned an empty completion")
    candidate = text.strip()
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        start = candidate.find("{")
        end = candidate.rfind("}")
        if start == -1 or end <= start:
            raise LLMMalformedOutputError(
                "provider completion is not valid JSON"
            ) from None
        try:
            payload = json.loads(candidate[start : end + 1])
        except json.JSONDecodeError as exc:
            raise LLMMalformedOutputError(
                "provider completion is not valid JSON"
            ) from exc
    if not isinstance(payload, dict):
        raise LLMMalformedOutputError(
            "provider completion must be a JSON object"
        )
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
        *,
        version1_model: str = DEFAULT_VERSION1_MODEL,
        version2_models: dict[str, str] | None = None,
    ) -> None:
        super().__init__()
        self.fail_agents = set(fail_agents or set())
        self.malformed_outputs = dict(malformed_outputs or {})
        self._version1_model = version1_model
        self._version2_models = (
            dict(version2_models)
            if version2_models is not None
            else default_version2_models()
        )

    async def complete(self, request: LLMRequest) -> str:
        started = time.monotonic()
        run_id = request.run_id if request.run_id is not None else self._run_scope
        requested_model = request.model or self._version1_model
        try:
            text = self._produce_output(request)
        except BaseException as exc:
            self._record_observation(
                LLMObservation(
                    agent_id=request.agent_id,
                    execution_mode=self.execution_mode,
                    requested_model=requested_model,
                    actual_model=None,
                    attempts=1,
                    latency_seconds=time.monotonic() - started,
                    run_id=run_id,
                    failure_category=failure_category_for_error(exc),
                ),
                run_id,
            )
            raise
        self._record_observation(
            LLMObservation(
                agent_id=request.agent_id,
                execution_mode=self.execution_mode,
                requested_model=requested_model,
                actual_model=None,
                model_mismatch=None,
                attempts=1,
                latency_seconds=time.monotonic() - started,
                run_id=run_id,
            ),
            run_id,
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

    def __post_init__(self) -> None:
        # Endpoint security is enforced on every construction path.
        validate_openrouter_base_url(self.base_url)

    @classmethod
    def from_env(cls) -> "OpenRouterConfig":
        import os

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
_RETRYABLE_REDIRECT_STATUS = {301, 302, 303, 307, 308}


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, float) and value.is_integer() and value >= 0:
        return int(value)
    if isinstance(value, str):
        try:
            parsed = int(value.strip())
        except ValueError:
            return None
        return parsed if parsed >= 0 else None
    return None


def _as_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str):
        try:
            number = float(value.strip())
        except ValueError:
            return None
    else:
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    if number < 0:
        return None
    return number


_FINISH_REASON_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")


def sanitize_finish_reason(value: Any) -> str | None:
    """Return a safe, bounded provider finish reason for observability."""
    if not isinstance(value, str):
        return None
    normalized = value.strip().lower()
    if not normalized:
        return None
    if not _FINISH_REASON_PATTERN.match(normalized):
        return "unknown"
    return normalized


@dataclass(frozen=True)
class _ParsedProviderResponse:
    content: str | None
    usage: dict[str, Any] | None
    actual_model: str | None
    finish_reason: str | None


class OpenRouterLLMClient(LLMClient):
    """Asynchronous OpenRouter client.

    The client uses httpx, sends one chat completion request per LLMRequest,
    requests structured JSON output, retries transient failures with
    bounded exponential backoff (respecting Retry-After), enforces a hard
    end-to-end deadline that includes semaphore waiting, provider requests
    and retry delays, and records per-agent observability metadata scoped
    to the current run.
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
            from app.config import load_llm_settings

            settings = load_llm_settings()
        self.settings = settings
        self.transport = transport
        self._sleep = sleep or asyncio.sleep
        super().__init__()
        self._version1_model = getattr(
            self.settings, "version1_model", None
        ) or self.config.model
        configured_v2 = getattr(self.settings, "version2_models", None)
        self._version2_models = (
            dict(configured_v2)
            if configured_v2 is not None
            else default_version2_models()
        )
        self._semaphore = asyncio.Semaphore(max(1, self.settings.max_concurrency))

    @property
    def model_configuration(self) -> dict[str, Any]:
        return {
            "provider": "openrouter",
            "mode": "live",
            "model": self.config.model,
            "base_url": self.config.base_url,
        }

    @property
    def deliberation_time_budget(self) -> float | None:
        return self.settings.total_time_budget

    async def complete(self, request: LLMRequest) -> str:
        started = time.monotonic()
        requested_model = request.model or self.config.model
        run_id = request.run_id if request.run_id is not None else self._run_scope
        deadline = (
            request.deadline
            if request.deadline is not None
            else started + self.settings.total_time_budget
        )
        observation = LLMObservation(
            agent_id=request.agent_id,
            execution_mode=self.execution_mode,
            requested_model=requested_model,
            run_id=run_id,
        )
        state: dict[str, Any] = {}
        try:
            await self._acquire_slot(deadline)
            try:
                text, usage, actual_model, attempts = (
                    await self._complete_with_retries(
                        request, deadline, state, requested_model
                    )
                )
                self._apply_response_metadata(
                    observation,
                    requested_model=requested_model,
                    actual_model=actual_model,
                    usage=usage,
                    finish_reason=state.get("finish_reason"),
                )
                observation.attempts = attempts
                observation.latency_seconds = time.monotonic() - started
                self._record_observation(observation, run_id)
                return text
            finally:
                self._semaphore.release()
        except BaseException as exc:
            observation.attempts = state.get("attempts", 1)
            observation.latency_seconds = time.monotonic() - started
            observation.failure_category = failure_category_for_error(exc)
            self._apply_response_metadata(
                observation,
                requested_model=requested_model,
                actual_model=state.get("actual_model"),
                usage=state.get("usage"),
                finish_reason=state.get("finish_reason"),
            )
            self._record_observation(observation, run_id)
            raise

    @staticmethod
    def _apply_response_metadata(
        observation: LLMObservation,
        *,
        requested_model: str,
        actual_model: Any,
        usage: Any,
        finish_reason: Any = None,
    ) -> None:
        if isinstance(actual_model, str) and actual_model:
            observation.actual_model = actual_model
            observation.model_mismatch = actual_model != requested_model
        sanitized_finish_reason = sanitize_finish_reason(finish_reason)
        if sanitized_finish_reason is not None:
            observation.finish_reason = sanitized_finish_reason
        if isinstance(usage, dict):
            if usage.get("prompt_tokens") is not None:
                observation.prompt_tokens = usage["prompt_tokens"]
            if usage.get("completion_tokens") is not None:
                observation.completion_tokens = usage["completion_tokens"]
            if usage.get("total_tokens") is not None:
                observation.total_tokens = usage["total_tokens"]
            if usage.get("cost") is not None:
                observation.cost = usage["cost"]

    async def _acquire_slot(self, deadline: float) -> None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise LLMExecutionBudgetExceeded(
                "execution deadline exceeded while waiting for a concurrency slot"
            )
        try:
            await asyncio.wait_for(
                self._semaphore.acquire(), timeout=remaining
            )
        except asyncio.TimeoutError:
            raise LLMExecutionBudgetExceeded(
                "execution deadline exceeded while waiting for a concurrency slot"
            ) from None

    async def _complete_with_retries(
        self,
        request: LLMRequest,
        deadline: float,
        state: dict[str, Any],
        requested_model: str,
    ) -> tuple[str, dict[str, Any] | None, str | None, int]:
        body = self._build_body(request, requested_model)
        attempt = 0
        while True:
            if time.monotonic() > deadline:
                raise LLMExecutionBudgetExceeded(
                    "total execution time budget exceeded"
                )
            state["attempts"] = attempt + 1
            try:
                remaining_timeout = self._remaining_timeout(deadline)
                response = await asyncio.wait_for(
                    self._do_http_request(body, remaining_timeout),
                    timeout=remaining_timeout,
                )
            except (httpx.TimeoutException, asyncio.TimeoutError):
                if time.monotonic() >= deadline:
                    raise LLMExecutionBudgetExceeded(
                        "total execution time budget exceeded"
                    ) from None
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
            if status in _RETRYABLE_REDIRECT_STATUS or not (200 <= status < 300):
                raise self._http_status_error(status)
            parsed = self._parse_response(response)
            usage = parsed.usage
            actual_model = parsed.actual_model
            state["usage"] = usage
            state["actual_model"] = actual_model
            state["finish_reason"] = parsed.finish_reason
            if parsed.finish_reason != "stop":
                if parsed.finish_reason == "length":
                    raise LLMTruncatedOutputError(
                        "provider response was truncated by the token limit "
                        "(finish_reason=length)",
                        finish_reason=parsed.finish_reason,
                    )
                reason = parsed.finish_reason or "missing"
                raise LLMIncompleteResponseError(
                    "provider response is incomplete: finish_reason must be "
                    f"'stop' (received {reason})",
                    finish_reason=parsed.finish_reason,
                )
            text = parsed.content or ""
            # The completion must be structured JSON; malformed output is
            # an explicit failure, never a silent mock fallback.
            extract_json_payload(text)
            if usage is not None and usage.get("completion_tokens") is not None:
                if usage["completion_tokens"] > self.settings.max_completion_tokens:
                    raise LLMResponseError(
                        "provider completion exceeds the configured "
                        "maximum completion token limit"
                    )
            return (text, usage, actual_model, attempt + 1)

    def _build_body(
        self, request: LLMRequest, requested_model: str | None = None
    ) -> dict[str, Any]:
        return {
            "model": requested_model or self.config.model,
            "messages": request.messages,
            "response_format": {"type": "json_object"},
            "max_tokens": self.settings.max_completion_tokens,
        }

    def _chat_url(self) -> str:
        base = self.config.base_url.rstrip("/")
        return f"{base}/chat/completions"

    def _auth_headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

    def _remaining_timeout(self, deadline: float) -> float:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise LLMExecutionBudgetExceeded(
                "total execution time budget exceeded"
            )
        return min(self.settings.timeout, remaining)

    async def _do_http_request(self, body: dict[str, Any], timeout: float) -> httpx.Response:
        headers = self._auth_headers()
        if self.transport is not None:
            request = httpx.Request(
                "POST", self._chat_url(), json=body, headers=headers
            )
            return await self.transport.handle_async_request(request)
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout=timeout)) as client:
            return await client.post(
                self._chat_url(),
                json=body,
                headers=headers,
                follow_redirects=False,
            )

    def _parse_response(
        self, response: httpx.Response
    ) -> _ParsedProviderResponse:
        try:
            payload = response.json()
        except ValueError:
            raise LLMResponseError(
                "provider returned a non-JSON response body"
            ) from None
        if not isinstance(payload, dict):
            raise LLMResponseError("provider response body must be a JSON object")
        if "error" in payload:
            raise LLMResponseError("provider error payload is not a valid response")
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise LLMResponseError("provider response has no chat choices")
        finish_reason = sanitize_finish_reason(choices[0].get("finish_reason"))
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
            # Unknown actual model metadata stays unknown (null).
            actual_model = None
        message = choices[0].get("message")
        if not isinstance(message, dict):
            if finish_reason == "stop":
                raise LLMResponseError("provider response has no message")
            return _ParsedProviderResponse(
                content=None,
                usage=usage,
                actual_model=actual_model,
                finish_reason=finish_reason,
            )
        content = message.get("content")
        if isinstance(content, list):
            parts = []
            for part in content:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    parts.append(part["text"])
            content = "".join(parts)
        if finish_reason == "stop" and (
            not isinstance(content, str) or not content.strip()
        ):
            raise LLMMalformedOutputError(
                "provider response has empty message content"
            )
        return _ParsedProviderResponse(
            content=content if isinstance(content, str) else None,
            usage=usage,
            actual_model=actual_model,
            finish_reason=finish_reason,
        )

    def _http_status_error(self, status: int) -> LLMClientError:
        if status in (401, 403):
            return LLMAuthenticationError(
                f"HTTP {status}: invalid API key or permissions"
            )
        if status in _RETRYABLE_REDIRECT_STATUS:
            return LLMResponseError(
                f"HTTP {status}: provider redirects are not followed"
            )
        return LLMResponseError(f"HTTP {status}: unexpected provider status")

    def _backoff_delay(self, attempt: int) -> float:
        base = self.settings.backoff_base_delay * (
            self.settings.backoff_multiplier ** attempt
        )
        jitter = random.uniform(0.5, 1.5)
        return min(120.0, max(0.0, base * jitter))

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
    if config is None:
        from app.config import load_config

        config = load_config()
    if mode is None:
        mode = config.llm_mode
    if mode not in ("mock", "openrouter"):
        raise UnsupportedExecutionModeError(
            f"Unsupported execution mode {mode!r}; supported modes: mock, openrouter"
        )
    settings = config.llm_settings
    if mode == "mock":
        return MockLLMClient(
            version1_model=getattr(settings, "version1_model", None)
            or DEFAULT_VERSION1_MODEL,
            version2_models=getattr(settings, "version2_models", None),
        )
    # Live mode uses the same resolved settings snapshot as the rest of
    # the application; it never reloads environment variables separately.
    if settings.api_key is None or settings.model is None:
        raise LLMConfigurationError(
            "OpenRouter mode requires OPENROUTER_API_KEY and a configured model"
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
