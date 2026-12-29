from __future__ import annotations

import asyncio
import inspect
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from app.asset_loader import CaseAssets
from app.llm_client import (
    LLMClient,
    LLMClientError,
    LLMRequest,
    UnsupportedExecutionModeError,
)
from app.model_assignments import (
    DEFAULT_VERSION1_MODEL,
    default_version2_models,
    resolve_model_assignments,
    summarize_model_diversity,
)
from app.prompts import build_advocate_messages, build_judge_messages
from app.schemas import (
    AdvocateOutput,
    AdvocateProfile,
    AgentExecutionStatus,
    ChargeSheet,
    JudgeOutput,
    JudgeProfile,
    LLMObservation,
    ModelDiversitySummary,
    RunRecord,
)
from app.storage import SQLiteStorage, sanitize_error
from app.validators import OutputValidationError, validate_advocate_output, validate_judge_output


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sanitize_configuration(value: Any) -> Any:
    if isinstance(value, dict):
        sanitized: dict[str, Any] = {}
        for key, item in value.items():
            lowered = str(key).lower()
            if any(
                marker in lowered
                for marker in ("api_key", "apikey", "authorization", "secret", "token")
            ):
                sanitized[key] = "[REDACTED]"
            else:
                sanitized[key] = _sanitize_configuration(item)
        return sanitized
    if isinstance(value, list):
        return [_sanitize_configuration(item) for item in value]
    if isinstance(value, str):
        return sanitize_error(value)
    return value


class TribunalOrchestrator:
    def __init__(
        self,
        llm_client: LLMClient,
        storage: SQLiteStorage,
    ) -> None:
        self.llm_client = llm_client
        self.storage = storage
        execution_mode = getattr(llm_client, "execution_mode", None)
        if execution_mode not in ("mock", "live"):
            raise UnsupportedExecutionModeError(
                f"Unsupported execution mode {execution_mode!r}; "
                "supported modes: mock, live"
            )
        configuration = getattr(llm_client, "model_configuration", None)
        if not isinstance(configuration, dict) or not configuration:
            raise UnsupportedExecutionModeError(
                "LLM client must provide a non-empty model_configuration"
            )
        self.execution_mode = execution_mode
        self.model_configuration = _sanitize_configuration(configuration)

    async def run(
        self,
        charge_sheet: ChargeSheet,
        assets: CaseAssets,
        version: str = "version_1",
    ) -> RunRecord:
        submitted_snapshot = ChargeSheet.model_validate(charge_sheet.model_dump())
        if (
            submitted_snapshot.case_id.casefold()
            != assets.charge_sheet.case_id.casefold()
        ):
            raise ValueError(
                "charge sheet case_id must match the loaded case assets"
            )

        agent_ids = [
            profile.agent_id for profile in assets.advocates
        ] + [profile.agent_id for profile in assets.judges]
        model_assignments = resolve_model_assignments(
            version,
            agent_ids,
            version1_model=self._configured_version1_model(),
            version2_models=self._configured_version2_models(),
        )

        run_id = str(uuid.uuid4())
        created_at = utc_now()
        deliberation_deadline = self._deliberation_deadline()
        try:
            return await self._run_frozen(
                submitted_snapshot=submitted_snapshot,
                assets=assets,
                version=version,
                run_id=run_id,
                created_at=created_at,
                model_assignments=model_assignments,
                deliberation_deadline=deliberation_deadline,
            )
        finally:
            cleaner = getattr(self.llm_client, "clear_run_observations", None)
            if callable(cleaner):
                cleaner(run_id)

    async def _run_frozen(
        self,
        *,
        submitted_snapshot: ChargeSheet,
        assets: CaseAssets,
        version: str,
        run_id: str,
        created_at: str,
        model_assignments: dict[str, str],
        deliberation_deadline: float | None,
    ) -> RunRecord:
        advocates = [
            AgentExecutionStatus(
                agent_id=profile.agent_id,
                agent_role="advocate",
                name=profile.name,
                status="pending",
                side=profile.side,
                title=profile.title,
                speaks_for=profile.speaks_for,
            )
            for profile in assets.advocates
        ]
        judges = [
            AgentExecutionStatus(
                agent_id=profile.agent_id,
                agent_role="judge",
                name=profile.judge,
                status="pending",
                title=profile.title,
                based_on=profile.based_on,
            )
            for profile in assets.judges
        ]
        record = RunRecord(
            run_id=run_id,
            case_id=submitted_snapshot.case_id,
            version=version,
            execution_mode=self.execution_mode,
            status="running",
            created_at=created_at,
            completed_at=None,
            model_configuration=self.model_configuration,
            model_assignments=model_assignments,
            model_diversity=ModelDiversitySummary.model_validate(
                summarize_model_diversity(model_assignments, None)
            ),
            charge_sheet=submitted_snapshot,
            advocates=advocates,
            judges=judges,
        )
        self.storage.save_run(record)

        advocate_start = utc_now()
        record = record.model_copy(
            update={
                "advocates": [
                    agent.model_copy(
                        update={"status": "running", "started_at": advocate_start}
                    )
                    for agent in record.advocates
                ]
            }
        )
        self.storage.save_run(record)

        advocate_results = await asyncio.gather(
            *[
                self._execute_advocate(
                    submitted_snapshot,
                    profile,
                    assets,
                    run_id,
                    model_assignments[profile.agent_id],
                    deliberation_deadline,
                )
                for profile in assets.advocates
            ]
        )
        record = record.model_copy(
            update={"advocates": self._merge_statuses(record.advocates, advocate_results)}
        )
        record = self._attach_observability(record)
        self.storage.save_run(record)

        if any(agent.status == "failed" for agent in record.advocates):
            record = record.model_copy(
                update={"status": "failed", "completed_at": utc_now()}
            )
            self.storage.save_run(record)
            return record

        validated_arguments: list[tuple[AdvocateProfile, AdvocateOutput]] = []
        status_by_id = {agent.agent_id: agent for agent in record.advocates}
        for profile in assets.advocates:
            status = status_by_id[profile.agent_id]
            if not isinstance(status.output, AdvocateOutput):
                raise RuntimeError(
                    f"validated advocate output missing for {profile.agent_id}"
                )
            validated_arguments.append((profile, status.output))

        judge_start = utc_now()
        record = record.model_copy(
            update={
                "judges": [
                    agent.model_copy(
                        update={"status": "running", "started_at": judge_start}
                    )
                    for agent in record.judges
                ]
            }
        )
        self.storage.save_run(record)

        judge_results = await asyncio.gather(
            *[
                self._execute_judge(
                    submitted_snapshot,
                    profile,
                    assets,
                    validated_arguments,
                    run_id,
                    model_assignments[profile.agent_id],
                    deliberation_deadline,
                )
                for profile in assets.judges
            ]
        )
        record = record.model_copy(
            update={"judges": self._merge_statuses(record.judges, judge_results)}
        )
        record = self._attach_observability(record)
        final_status = (
            "completed"
            if all(agent.status == "succeeded" for agent in record.judges)
            else "incomplete"
        )
        record = record.model_copy(
            update={"status": final_status, "completed_at": utc_now()}
        )
        self.storage.save_run(record)
        return record

    def _configured_version1_model(self) -> str:
        value = getattr(self.llm_client, "version1_model", None)
        if isinstance(value, str) and value.strip():
            return value.strip()
        configured = self.model_configuration.get("model")
        if isinstance(configured, str) and configured.strip():
            return configured.strip()
        return DEFAULT_VERSION1_MODEL

    def _configured_version2_models(self) -> dict[str, str]:
        value = getattr(self.llm_client, "version2_models", None)
        if isinstance(value, dict):
            return {str(key): str(item) for key, item in value.items()}
        return default_version2_models()

    def _deliberation_deadline(self) -> float | None:
        budget = getattr(self.llm_client, "deliberation_time_budget", None)
        if isinstance(budget, (int, float)) and budget > 0:
            return time.monotonic() + float(budget)
        return None

    def _observation_for(
        self, agent_id: str, run_id: str | None = None
    ) -> LLMObservation:
        getter = getattr(self.llm_client, "get_observation", None)
        observation = None
        if callable(getter):
            try:
                parameters = inspect.signature(getter).parameters
            except (TypeError, ValueError):  # pragma: no cover - defensive
                parameters = {}
            if "run_id" in parameters:
                observation = getter(agent_id, run_id)
            else:
                observation = getter(agent_id)
        if observation is None:
            observation = LLMObservation(
                agent_id=agent_id,
                execution_mode=self.execution_mode,
                run_id=run_id,
            )
        return observation

    def _attach_observability(self, record: RunRecord) -> RunRecord:
        observability: dict[str, LLMObservation] = {}
        for agent in list(record.advocates) + list(record.judges):
            observation = self._observation_for(agent.agent_id, record.run_id)
            configured_model = record.model_assignments.get(agent.agent_id)
            if observation.requested_model is None and configured_model:
                observation = observation.model_copy(
                    update={"requested_model": configured_model}
                )
            if agent.status == "pending":
                observation = observation.model_copy(
                    update={"attempts": 0, "failure_category": None}
                )
            elif agent.status == "failed":
                if observation.failure_category is None:
                    category = (
                        "invalid_output"
                        if "validation failed" in (agent.error or "")
                        else "execution_error"
                    )
                    observation = observation.model_copy(
                        update={"failure_category": category}
                    )
            observability[agent.agent_id] = observation
        diversity = ModelDiversitySummary.model_validate(
            summarize_model_diversity(record.model_assignments, observability)
        )
        return record.model_copy(
            update={
                "observability": observability,
                "model_diversity": diversity,
            }
        )

    async def _execute_advocate(
        self,
        charge_sheet: ChargeSheet,
        profile: AdvocateProfile,
        assets: CaseAssets,
        run_id: str,
        model: str,
        deadline: float | None,
    ) -> tuple[str, str, AdvocateOutput | None, str | None, str]:
        messages = build_advocate_messages(
            charge_sheet, profile, assets.advocate_format
        )
        request = LLMRequest(
            agent_id=profile.agent_id,
            role="advocate",
            messages=messages,
            run_id=run_id,
            model=model,
            deadline=deadline,
        )
        try:
            raw = await self.llm_client.complete(request)
            output = validate_advocate_output(raw, charge_sheet)
            return profile.agent_id, "succeeded", output, None, utc_now()
        except OutputValidationError as exc:
            return (
                profile.agent_id,
                "failed",
                None,
                sanitize_error(f"validation failed: {exc}"),
                utc_now(),
            )
        except LLMClientError as exc:
            return (
                profile.agent_id,
                "failed",
                None,
                sanitize_error(f"execution failed: {exc}"),
                utc_now(),
            )
        except Exception as exc:  # noqa: BLE001 - failures must be recorded
            return (
                profile.agent_id,
                "failed",
                None,
                sanitize_error(f"execution failed: {type(exc).__name__}: {exc}"),
                utc_now(),
            )

    async def _execute_judge(
        self,
        charge_sheet: ChargeSheet,
        profile: JudgeProfile,
        assets: CaseAssets,
        validated_arguments: list[tuple[AdvocateProfile, AdvocateOutput]],
        run_id: str,
        model: str,
        deadline: float | None,
    ) -> tuple[str, str, JudgeOutput | None, str | None, str]:
        messages = build_judge_messages(
            charge_sheet,
            profile,
            assets.judge_format,
            validated_arguments,
        )
        request = LLMRequest(
            agent_id=profile.agent_id,
            role="judge",
            messages=messages,
            run_id=run_id,
            model=model,
            deadline=deadline,
        )
        try:
            raw = await self.llm_client.complete(request)
            output = validate_judge_output(raw, charge_sheet)
            return profile.agent_id, "succeeded", output, None, utc_now()
        except OutputValidationError as exc:
            return (
                profile.agent_id,
                "failed",
                None,
                sanitize_error(f"validation failed: {exc}"),
                utc_now(),
            )
        except LLMClientError as exc:
            return (
                profile.agent_id,
                "failed",
                None,
                sanitize_error(f"execution failed: {exc}"),
                utc_now(),
            )
        except Exception as exc:  # noqa: BLE001 - failures must be recorded
            return (
                profile.agent_id,
                "failed",
                None,
                sanitize_error(f"execution failed: {type(exc).__name__}: {exc}"),
                utc_now(),
            )

    @staticmethod
    def _merge_statuses(
        existing: list[AgentExecutionStatus],
        results: list[tuple[str, str, Any, str | None, str]],
    ) -> list[AgentExecutionStatus]:
        by_id = {result[0]: result for result in results}
        merged: list[AgentExecutionStatus] = []
        for agent in existing:
            agent_id, status, output, error, completed_at = by_id[agent.agent_id]
            if status == "succeeded":
                merged.append(
                    agent.model_copy(
                        update={
                            "status": "succeeded",
                            "output": output,
                            "error": None,
                            "completed_at": completed_at,
                        }
                    )
                )
            else:
                merged.append(
                    agent.model_copy(
                        update={
                            "status": "failed",
                            "output": None,
                            "error": error or "execution failed",
                            "completed_at": completed_at,
                        }
                    )
                )
        return merged


def build_orchestrator(
    storage: SQLiteStorage,
    llm_client: LLMClient | None = None,
) -> TribunalOrchestrator:
    if llm_client is None:
        from app.llm_client import build_llm_client

        llm_client = build_llm_client()
    return TribunalOrchestrator(
        llm_client=llm_client,
        storage=storage,
    )
