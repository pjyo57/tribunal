from __future__ import annotations

from typing import Iterable, Literal

TribunalVersion = Literal["version_1", "version_2"]
SUPPORTED_TRIBUNAL_VERSIONS: tuple[str, str] = ("version_1", "version_2")

DEFAULT_VERSION1_MODEL = "deepseek/deepseek-v4.1-flash"

DEFAULT_VERSION2_MODELS: dict[str, str] = {
    "jon_snow": "deepseek/deepseek-v4.1-flash",
    "tyrion_lannister": "qwen/qwen3.7-flash",
    "daenerys_targaryen": "google/gemma-4-31b-it",
    "grey_worm": "meta-llama/llama-3.1-8b-instruct",
    "judge_a": "openai/gpt-oss-20b",
    "judge_b": "mistralai/mistral-small-3.2-24b-instruct",
    "judge_c": "z-ai/glm-5.3-flash",
}


class ModelAssignmentError(RuntimeError):
    """Raised when server-side Tribunal model assignments are invalid."""


def default_version2_models() -> dict[str, str]:
    return dict(DEFAULT_VERSION2_MODELS)


def validate_version(version: str) -> TribunalVersion:
    if version not in SUPPORTED_TRIBUNAL_VERSIONS:
        raise ModelAssignmentError(
            "Unsupported Tribunal version; supported versions: "
            + ", ".join(SUPPORTED_TRIBUNAL_VERSIONS)
        )
    return version  # type: ignore[return-value]


def _clean_model_id(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped:
        return None
    return stripped


def resolve_model_assignments(
    version: str,
    agent_ids: Iterable[str],
    *,
    version1_model: str,
    version2_models: dict[str, str],
) -> dict[str, str]:
    """Resolve and validate the seven frozen participant models for a run."""
    validated_version = validate_version(version)
    ordered_ids = list(agent_ids)
    if len(ordered_ids) != 7 or len(set(ordered_ids)) != 7:
        raise ModelAssignmentError(
            "A Tribunal run requires exactly seven distinct participants"
        )

    if validated_version == "version_1":
        model = _clean_model_id(version1_model)
        if model is None:
            raise ModelAssignmentError(
                "Version 1 requires one non-empty server-side model assignment"
            )
        return {agent_id: model for agent_id in ordered_ids}

    resolved: dict[str, str] = {}
    missing: list[str] = []
    for agent_id in ordered_ids:
        model = _clean_model_id(version2_models.get(agent_id))
        if model is None:
            missing.append(agent_id)
        else:
            resolved[agent_id] = model
    if missing:
        raise ModelAssignmentError(
            "Version 2 model assignment is incomplete: "
            + ", ".join(sorted(missing))
        )
    distinct_models = set(resolved.values())
    if len(distinct_models) != 7:
        raise ModelAssignmentError(
            "Version 2 requires seven distinct model assignments; "
            "duplicate assignments are rejected"
        )
    return resolved


def summarize_model_diversity(
    model_assignments: dict[str, str],
    observations: dict[str, object] | None,
) -> dict[str, object]:
    """Separate configured model diversity from verified actual diversity."""
    configured_models = sorted(set(model_assignments.values()))
    agent_ids = list(model_assignments.keys())
    configured_all_distinct = (
        len(agent_ids) == 7 and len(set(model_assignments.values())) == 7
    )

    actual_models: list[str] = []
    missing_agents: list[str] = []
    mismatch_agents: list[str] = []
    for agent_id in agent_ids:
        observation = (observations or {}).get(agent_id)
        actual = getattr(observation, "actual_model", None)
        requested = getattr(observation, "requested_model", None)
        if not isinstance(actual, str) or not actual.strip():
            missing_agents.append(agent_id)
            continue
        actual_models.append(actual)
        expected = requested or model_assignments.get(agent_id)
        if expected is not None and actual != expected:
            mismatch_agents.append(agent_id)

    actual_distinct_models = sorted(set(actual_models))
    if missing_agents:
        actual_all_distinct: bool | None = None
    else:
        actual_all_distinct = (
            len(actual_models) == 7 and len(actual_distinct_models) == 7
        )
    return {
        "configured_distinct_models": configured_models,
        "configured_distinct_model_count": len(configured_models),
        "configured_all_distinct": configured_all_distinct,
        "actual_distinct_models": actual_distinct_models,
        "actual_distinct_model_count": len(actual_distinct_models),
        "actual_metadata_missing_agents": sorted(missing_agents),
        "actual_model_mismatches": sorted(mismatch_agents),
        "actual_all_distinct": actual_all_distinct,
    }
