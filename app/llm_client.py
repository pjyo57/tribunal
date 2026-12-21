from __future__ import annotations

import hashlib
import json
import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


class LLMClientError(RuntimeError):
    pass


class UnsupportedExecutionModeError(LLMClientError):
    pass


@dataclass(frozen=True)
class LLMRequest:
    agent_id: str
    role: str
    messages: list[dict[str, str]]


class LLMClient(ABC):
    execution_mode: str = "unspecified"
    model_configuration: dict[str, Any] = {}

    @abstractmethod
    async def complete(self, request: LLMRequest) -> str:
        """Return the raw model output as text (expected to be JSON)."""


class MockLLMClient(LLMClient):
    """Deterministic mock client for tests and local mock-mode execution.

    Mock outputs are synthetic fixtures, not genuine AI judgments. They are
    labeled with a deterministic hash-derived verdict for judges and with
    "[MOCK OUTPUT]" in textual fields.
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

    async def complete(self, request: LLMRequest) -> str:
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


@dataclass(frozen=True)
class OpenRouterConfig:
    api_key: str | None
    model: str
    base_url: str

    @classmethod
    def from_env(cls) -> "OpenRouterConfig":
        return cls(
            api_key=os.getenv("OPENROUTER_API_KEY") or None,
            model=os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini"),
            base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
        )


class OpenRouterLLMClient(LLMClient):
    """Configuration placeholder for future live OpenRouter integration.

    Live model calls are intentionally not implemented in Task 003/004.
    """

    execution_mode = "live"

    def __init__(self, config: OpenRouterConfig | None = None) -> None:
        self.config = config or OpenRouterConfig.from_env()

    @property
    def model_configuration(self) -> dict[str, Any]:
        return {
            "provider": "openrouter",
            "mode": "live",
            "model": self.config.model,
            "base_url": self.config.base_url,
        }

    async def complete(self, request: LLMRequest) -> str:
        del request
        raise LLMClientError(
            "Live OpenRouter execution is not implemented; use deterministic mock mode."
        )


def build_llm_client(mode: str | None = None) -> LLMClient:
    resolved = (mode or os.getenv("TRIBUNAL_LLM_MODE", "mock")).strip().lower()
    if resolved == "mock":
        return MockLLMClient()
    if resolved == "openrouter":
        raise LLMClientError(
            "Live OpenRouter execution is not implemented; "
            "set TRIBUNAL_LLM_MODE=mock."
        )
    raise UnsupportedExecutionModeError(
        f"Unsupported TRIBUNAL_LLM_MODE {resolved!r}; supported mode: mock"
    )
