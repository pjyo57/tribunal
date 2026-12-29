from __future__ import annotations

import asyncio
import inspect
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.asset_loader import CaseAssets
from app.llm_client import (
    LLMClient,
    LLMClientError,
    LLMMalformedOutputError,
    LLMRequest,
    LLMTruncatedOutputError,
    UnsupportedExecutionModeError,
)
from app.model_assignments import (
    DEFAULT_VERSION1_MODEL,
    default_version2_models,
    resolve_model_assignments,
    summarize_model_diversity,
)
from app.prompts import (
    build_advocate_messages,
    build_correction_messages,
    build_judge_messages,
)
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


MAX_CORRECTION_ATTEMPTS = 2


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class _ExecutionOutcome:
    agent_id: str
    status: str
    output: Any | None
    error: str | None
    completed_at: str
    observation: LLMObservation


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
        observations = {
            result.agent_id: result.observation for result in advocate_results
        }
        record = record.model_copy(
            update={"advocates": self._merge_statuses(record.advocates, advocate_results)}
        )
        record = self._attach_observability(record, observations)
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
        observations.update(
            {result.agent_id: result.observation for result in judge_results}
        )
        record = record.model_copy(
            update={"judges": self._merge_statuses(record.judges, judge_results)}
        )
        record = self._attach_observability(record, observations)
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

    def _attach_observability(
        self,
        record: RunRecord,
        observations: dict[str, LLMObservation] | None = None,
    ) -> RunRecord:
        observability: dict[str, LLMObservation] = {}
        for agent in list(record.advocates) + list(record.judges):
            observation = (observations or {}).get(agent.agent_id)
            if observation is None:
                observation = self._observation_for(agent.agent_id, record.run_id)
            configured_model = record.model_assignments.get(agent.agent_id)
            if observation.requested_model is None and configured_model:
                observation = observation.model_copy(
                    update={"requested_model": configured_model}
                )
            if agent.status == "pending":
                observation = observation.model_copy(
                    update={
                        "attempts": 0,
                        "correction_attempts": 0,
                        "failure_category": None,
                    }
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
    ) -> _ExecutionOutcome:
        base_messages = build_advocate_messages(
            charge_sheet, profile, assets.advocate_format
        )
        return await self._execute_with_validation(
            agent_id=profile.agent_id,
            role="advocate",
            base_messages=base_messages,
            run_id=run_id,
            model=model,
            deadline=deadline,
            validator=lambda raw: validate_advocate_output(raw, charge_sheet),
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
    ) -> _ExecutionOutcome:
        base_messages = build_judge_messages(
            charge_sheet,
            profile,
            assets.judge_format,
            validated_arguments,
        )
        return await self._execute_with_validation(
            agent_id=profile.agent_id,
            role="judge",
            base_messages=base_messages,
            run_id=run_id,
            model=model,
            deadline=deadline,
            validator=lambda raw: validate_judge_output(raw, charge_sheet),
        )

    @staticmethod
    def _deadline_expired(deadline: float | None) -> bool:
        return deadline is not None and time.monotonic() >= deadline

    async def _execute_with_validation(
        self,
        *,
        agent_id: str,
        role: str,
        base_messages: list[dict[str, str]],
        run_id: str,
        model: str,
        deadline: float | None,
        validator: Any,
    ) -> _ExecutionOutcome:
        samples: list[LLMObservation] = []
        correction_attempts = 0
        messages = base_messages
        last_error: str | None = None

        while True:
            request = LLMRequest(
                agent_id=agent_id,
                role=role,
                messages=messages,
                run_id=run_id,
                model=model,
                deadline=deadline,
            )
            try:
                raw = await self.llm_client.complete(request)
            except LLMMalformedOutputError as exc:
                sample = self._observation_for(agent_id, run_id)
                samples.append(sample)
                last_error = sanitize_error(f"validation failed: {exc}")
                outcome = self._handle_recoverable_validation_failure(
                    agent_id=agent_id,
                    role=role,
                    base_messages=base_messages,
                    run_id=run_id,
                    model=model,
                    deadline=deadline,
                    feedback=sanitize_error(str(exc)),
                    correction_attempts=correction_attempts,
                    samples=samples,
                    last_error=last_error,
                )
                if isinstance(outcome, _ExecutionOutcome):
                    return outcome
                correction_attempts, messages = outcome
                continue
            except LLMTruncatedOutputError as exc:
                sample = self._observation_for(agent_id, run_id)
                samples.append(sample)
                last_error = sanitize_error(
                    f"provider response truncated: {exc}"
                )
                outcome = self._handle_recoverable_validation_failure(
                    agent_id=agent_id,
                    role=role,
                    base_messages=base_messages,
                    run_id=run_id,
                    model=model,
                    deadline=deadline,
                    feedback=sanitize_error(
                        f"{exc}. Return a fresh, complete and concise JSON "
                        "response from scratch; do not rely on or continue "
                        "the truncated previous response."
                    ),
                    correction_attempts=correction_attempts,
                    samples=samples,
                    last_error=last_error,
                )
                if isinstance(outcome, _ExecutionOutcome):
                    return outcome
                correction_attempts, messages = outcome
                continue
            except LLMClientError as exc:
                samples.append(self._observation_for(agent_id, run_id))
                error = sanitize_error(f"execution failed: {exc}")
                return self._failed_outcome(
                    agent_id=agent_id,
                    run_id=run_id,
                    model=model,
                    error=error,
                    samples=samples,
                    correction_attempts=correction_attempts,
                )
            except Exception as exc:  # noqa: BLE001 - failures must be recorded
                samples.append(self._observation_for(agent_id, run_id))
                error = sanitize_error(
                    f"execution failed: {type(exc).__name__}: {exc}"
                )
                return self._failed_outcome(
                    agent_id=agent_id,
                    run_id=run_id,
                    model=model,
                    error=error,
                    samples=samples,
                    correction_attempts=correction_attempts,
                )

            samples.append(self._observation_for(agent_id, run_id))
            try:
                output = validator(raw)
            except OutputValidationError as exc:
                last_error = sanitize_error(f"validation failed: {exc}")
                outcome = self._handle_recoverable_validation_failure(
                    agent_id=agent_id,
                    role=role,
                    base_messages=base_messages,
                    run_id=run_id,
                    model=model,
                    deadline=deadline,
                    feedback=sanitize_error(str(exc)),
                    correction_attempts=correction_attempts,
                    samples=samples,
                    last_error=last_error,
                )
                if isinstance(outcome, _ExecutionOutcome):
                    return outcome
                correction_attempts, messages = outcome
                continue

            return _ExecutionOutcome(
                agent_id=agent_id,
                status="succeeded",
                output=output,
                error=None,
                completed_at=utc_now(),
                observation=self._cumulative_observation(
                    agent_id=agent_id,
                    run_id=run_id,
                    requested_model=model,
                    samples=samples,
                    correction_attempts=correction_attempts,
                    succeeded=True,
                ),
            )

    def _handle_recoverable_validation_failure(
        self,
        *,
        agent_id: str,
        role: str,
        base_messages: list[dict[str, str]],
        run_id: str,
        model: str,
        deadline: float | None,
        feedback: str,
        correction_attempts: int,
        samples: list[LLMObservation],
        last_error: str,
    ) -> _ExecutionOutcome | tuple[int, list[dict[str, str]]]:
        if correction_attempts >= MAX_CORRECTION_ATTEMPTS:
            error = sanitize_error(
                f"{last_error} (correction attempts exhausted after "
                f"{MAX_CORRECTION_ATTEMPTS}; role={role})"
            )
            return self._failed_outcome(
                agent_id=agent_id,
                run_id=run_id,
                model=model,
                error=error,
                samples=samples,
                correction_attempts=correction_attempts,
            )
        if self._deadline_expired(deadline):
            return self._failed_outcome(
                agent_id=agent_id,
                run_id=run_id,
                model=model,
                error=(
                    "execution failed: total execution time budget exceeded "
                    "before correction attempt"
                ),
                samples=samples,
                correction_attempts=correction_attempts,
                failure_category="time_budget_exceeded",
            )
        next_attempt = correction_attempts + 1
        messages = build_correction_messages(
            base_messages,
            validation_feedback=feedback,
            correction_attempt=next_attempt,
            max_correction_attempts=MAX_CORRECTION_ATTEMPTS,
        )
        return next_attempt, messages

    def _failed_outcome(
        self,
        *,
        agent_id: str,
        run_id: str,
        model: str,
        error: str,
        samples: list[LLMObservation],
        correction_attempts: int,
        failure_category: str | None = None,
    ) -> _ExecutionOutcome:
        return _ExecutionOutcome(
            agent_id=agent_id,
            status="failed",
            output=None,
            error=error,
            completed_at=utc_now(),
            observation=self._cumulative_observation(
                agent_id=agent_id,
                run_id=run_id,
                requested_model=model,
                samples=samples,
                correction_attempts=correction_attempts,
                succeeded=False,
                failure_category=failure_category,
            ),
        )

    @staticmethod
    def _sum_optional(values: list[Any]) -> Any | None:
        if not values or any(value is None for value in values):
            return None
        return sum(values)

    def _cumulative_observation(
        self,
        *,
        agent_id: str,
        run_id: str,
        requested_model: str,
        samples: list[LLMObservation],
        correction_attempts: int,
        succeeded: bool,
        failure_category: str | None = None,
    ) -> LLMObservation:
        if not samples:
            samples = [self._observation_for(agent_id, run_id)]
        attempts = sum(max(0, int(sample.attempts)) for sample in samples)
        actual_model: str | None = None
        for sample in samples:
            if sample.actual_model:
                actual_model = sample.actual_model
        final_failure_category = None
        if not succeeded:
            final_failure_category = (
                failure_category
                if failure_category is not None
                else samples[-1].failure_category
            )
        finish_reason = None
        for sample in samples:
            if sample.finish_reason is not None:
                finish_reason = sample.finish_reason
        return LLMObservation(
            agent_id=agent_id,
            run_id=run_id,
            requested_model=requested_model,
            actual_model=actual_model,
            execution_mode=self.execution_mode,
            attempts=attempts,
            correction_attempts=correction_attempts,
            latency_seconds=self._sum_optional(
                [sample.latency_seconds for sample in samples]
            ),
            prompt_tokens=self._sum_optional(
                [sample.prompt_tokens for sample in samples]
            ),
            completion_tokens=self._sum_optional(
                [sample.completion_tokens for sample in samples]
            ),
            total_tokens=self._sum_optional(
                [sample.total_tokens for sample in samples]
            ),
            cost=self._sum_optional([sample.cost for sample in samples]),
            finish_reason=finish_reason,
            failure_category=final_failure_category,
        )

    @staticmethod
    def _merge_statuses(
        existing: list[AgentExecutionStatus],
        results: list[_ExecutionOutcome],
    ) -> list[AgentExecutionStatus]:
        by_id = {result.agent_id: result for result in results}
        merged: list[AgentExecutionStatus] = []
        for agent in existing:
            result = by_id[agent.agent_id]
            if result.status == "succeeded":
                merged.append(
                    agent.model_copy(
                        update={
                            "status": "succeeded",
                            "output": result.output,
                            "error": None,
                            "completed_at": result.completed_at,
                        }
                    )
                )
            else:
                merged.append(
                    agent.model_copy(
                        update={
                            "status": "failed",
                            "output": None,
                            "error": result.error or "execution failed",
                            "completed_at": result.completed_at,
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
