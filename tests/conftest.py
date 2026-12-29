from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

import pytest

from app.asset_loader import AssetLoader
from app.llm_client import LLMClient, LLMRequest, MockLLMClient
from app.storage import SQLiteStorage

CASE_ID = "SYNTH-CASE-001"


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_synthetic_assets(root: Path) -> None:
    case_slug = CASE_ID.lower()
    charge_sheet = {
        "case_id": CASE_ID,
        "version": "1.0",
        "title": "Synthetic tribunal test case",
        "source": "Synthetic test source, Season 1 Episode 1",
        "defendant": "Synthetic Defendant",
        "deceased": "Synthetic Deceased",
        "act": "The synthetic defendant intentionally performed the test act.",
        "question": "Was the synthetic act justified using only available information?",
        "allowed_verdicts": ["JUSTIFIED", "NOT JUSTIFIED"],
        "judgment_type": "Synthetic moral and political judgment, not criminal law.",
        "agreed_factual_record": [
            {"fact_id": "F-01", "text": "SYNTH_FACT_01_TEXT: the defendant held authority."},
            {"fact_id": "F-02", "text": "SYNTH_FACT_02_TEXT: the city faced an immediate threat."},
            {"fact_id": "F-03", "text": "SYNTH_FACT_03_TEXT: non-lethal options were uncertain."},
            {"fact_id": "F-04", "text": "SYNTH_FACT_04_TEXT: the defendant later acted publicly."},
        ],
        "open_questions": [
            {
                "question_id": "urgency",
                "label": "Urgency",
                "text": "Was the synthetic threat close in time?",
            },
            {
                "question_id": "necessity",
                "label": "Necessity",
                "text": "Was there a realistic alternative?",
            },
        ],
        "note_to_judges": "Decide only the synthetic question from these facts.",
        "evidence_rules": [
            "Use only the agreed facts and events up to the stated episode.",
            "Do not use hindsight.",
        ],
        "not_allowed_as_evidence": {
            "rule": "No novels, interviews, fan theories, or modern criminal law.",
            "official_exception": "Documentation only; no application override exists.",
            "override_mechanism_implemented": False,
        },
    }
    _write_json(root / "cases" / case_slug / "charge_sheet.json", charge_sheet)

    advocates = [
        ("advocate_def_one", "Defense One", "defense", "self"),
        ("advocate_def_two", "Defense Two", "defense", "defendant"),
        ("advocate_pros_one", "Prosecution One", "prosecution", "self"),
        ("advocate_pros_two", "Prosecution Two", "prosecution", "deceased"),
    ]
    for agent_id, name, side, speaks_for in advocates:
        profile = {
            "case_id": CASE_ID,
            "version": "1.0",
            "agent_id": agent_id,
            "role": "advocate",
            "name": name,
            "side": side,
            "speaks_for": speaks_for,
            "title": f"UNIQUE_PROFILE_MARKER_{agent_id}_TITLE",
            "task": f"Represent the synthetic {side} position for {agent_id}.",
            "background": f"UNIQUE_PROFILE_MARKER_{agent_id}_BACKGROUND",
            "values": [f"VALUE_{agent_id}_A", f"VALUE_{agent_id}_B"],
            "key_evidence_to_stress": [f"EVIDENCE_{agent_id}_A"],
            "how_to_argue": f"Argue {agent_id} clearly from the fact record.",
            "must_admit": [f"MUST_ADMIT_{agent_id}"],
            "blind_spots": [f"BLIND_SPOT_{agent_id}"],
            "tone": f"TONE_{agent_id}",
            "must_not": [f"MUST_NOT_{agent_id}"],
            "output_format": "advocate_output_format",
        }
        _write_json(root / "advocates" / case_slug / f"{agent_id}.json", profile)

    judges = [
        ("judge_a", "Judge A", "Duty and Right", "Synthetic Principle A"),
        ("judge_b", "Judge B", "Harm and Liberty", "Synthetic Principle B"),
        ("judge_c", "Judge C", "Power and Responsibility", "Synthetic Principle C"),
    ]
    for agent_id, judge_name, title, based_on in judges:
        profile = {
            "case_id": CASE_ID,
            "version": "1.0",
            "agent_id": agent_id,
            "role": "judge",
            "judge": judge_name,
            "title": f"UNIQUE_JUDGE_MARKER_{agent_id}_TITLE",
            "based_on": based_on,
            "main_focus": f"UNIQUE_JUDGE_MARKER_{agent_id}_FOCUS",
            "books": [
                {
                    "title": f"{agent_id} Book 1",
                    "takeaway": f"UNIQUE_JUDGE_MARKER_{agent_id}_BOOK_1",
                },
                {
                    "title": f"{agent_id} Book 2",
                    "takeaway": f"UNIQUE_JUDGE_MARKER_{agent_id}_BOOK_2",
                },
                {
                    "title": f"{agent_id} Book 3",
                    "takeaway": f"UNIQUE_JUDGE_MARKER_{agent_id}_BOOK_3",
                },
            ],
            "questions_to_ask": [f"QUESTION_{agent_id}"],
            "what_matters_most": f"MATTERS_{agent_id}",
            "limits": f"UNIQUE_JUDGE_MARKER_{agent_id}_LIMITS",
            "ruling_instructions": f"RULING_{agent_id}",
            "output_format": "judge_output_format",
        }
        _write_json(root / "judges" / case_slug / f"{agent_id}.json", profile)

    advocate_format = {
        "format_id": "advocate_output_format",
        "version": "1.0",
        "case_id": CASE_ID,
        "applies_to": "advocate",
        "general_instructions": [
            "Return only the required fields.",
            "Cite charge-sheet fact IDs for each argument point.",
        ],
        "required_fields": {
            "position": {
                "description": "Position: one sentence.",
                "max_sentences": 1,
            },
            "argument": {
                "description": "Argument: exactly three fact-based points.",
                "exact_items": 3,
                "requires_charge_sheet_fact_ids": True,
                "item_shape": {
                    "point": "One argument point.",
                    "fact_ids": "Charge-sheet fact IDs.",
                },
            },
            "strongest_point_against": {
                "description": "Strongest opposing point and response.",
                "fields": {
                    "point": "Opposing point.",
                    "response": "Response to it.",
                },
            },
            "doubt": {
                "description": "One unclear fact or what-if that could change the outcome."
            },
            "closing": {
                "description": "Closing of at most 120 words.",
                "max_words": 120,
            },
        },
    }
    _write_json(root / "formats" / "advocate_output_format.json", advocate_format)

    judge_format = {
        "format_id": "judge_output_format",
        "version": "1.0",
        "case_id": CASE_ID,
        "applies_to": "judge",
        "general_instructions": [
            "Return only the required fields.",
            "The verdict must be JUSTIFIED or NOT JUSTIFIED, and nothing else.",
        ],
        "required_fields": {
            "verdict": {
                "description": "Verdict: JUSTIFIED or NOT JUSTIFIED only.",
                "allowed_verdicts": ["JUSTIFIED", "NOT JUSTIFIED"],
            },
            "main_principle": {
                "description": "Main principle from the judge profile."
            },
            "reasons": {
                "description": "At least two fact-based reasons.",
                "min_items": 2,
                "item_shape": "One fact-based reason.",
            },
            "strongest_objection": {
                "description": "Strongest objection and response.",
                "fields": {
                    "objection": "The objection.",
                    "response": "The response.",
                },
            },
            "doubt": {
                "description": "Assumption most likely to flip the verdict."
            },
        },
    }
    _write_json(root / "formats" / "judge_output_format.json", judge_format)


class RecordingLLMClient(LLMClient):
    def __init__(self, inner: LLMClient | None = None) -> None:
        super().__init__()
        self.inner = inner or MockLLMClient()
        self.calls: list[dict[str, Any]] = []

    @property
    def execution_mode(self) -> str:
        return self.inner.execution_mode

    @property
    def model_configuration(self) -> dict[str, Any]:
        return dict(self.inner.model_configuration)

    @property
    def version1_model(self) -> str:
        return self.inner.version1_model

    @property
    def version2_models(self) -> dict[str, str]:
        return self.inner.version2_models

    @property
    def deliberation_time_budget(self) -> float | None:
        return self.inner.deliberation_time_budget

    def get_observation(self, agent_id: str, run_id: str | None = None):
        return self.inner.get_observation(agent_id, run_id)

    def clear_run_observations(self, run_id: str) -> None:
        self.inner.clear_run_observations(run_id)

    async def complete(self, request: LLMRequest) -> str:
        self.calls.append(
            {
                "agent_id": request.agent_id,
                "role": request.role,
                "run_id": request.run_id,
                "model": request.model,
                "deadline": request.deadline,
                "messages": copy.deepcopy(request.messages),
                "text": "\n".join(
                    message["content"] for message in request.messages
                ),
            }
        )
        return await self.inner.complete(request)

    def calls_for(self, agent_id: str) -> list[dict[str, Any]]:
        return [call for call in self.calls if call["agent_id"] == agent_id]


@pytest.fixture(autouse=True)
def _default_mock_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "mock")


@pytest.fixture(autouse=True)
def _isolate_real_env_file(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent tests from reading the repository's real ignored .env file."""

    def safe_env_file_path():
        override = os.getenv("TRIBUNAL_ENV_FILE")
        if override:
            candidate = Path(override)
            if candidate.is_file():
                return candidate
        return None

    monkeypatch.setattr("app.config.env_file_path", safe_env_file_path)


@pytest.fixture
def synthetic_asset_dir(tmp_path: Path) -> Path:
    root = tmp_path / "synthetic_assets"
    write_synthetic_assets(root)
    return root


@pytest.fixture
def case_assets(synthetic_asset_dir: Path):
    return AssetLoader(synthetic_asset_dir).load_case(CASE_ID)


@pytest.fixture
def storage(tmp_path: Path) -> SQLiteStorage:
    return SQLiteStorage(tmp_path / "tribunal_test.db")


@pytest.fixture
def recording_client() -> RecordingLLMClient:
    return RecordingLLMClient()
