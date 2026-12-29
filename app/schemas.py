from __future__ import annotations

import re
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.model_assignments import TribunalVersion


def _non_empty_string(value: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError("must not be empty or whitespace")
    return stripped


def _bounded_string(max_length: int):
    def validate(value: str) -> str:
        stripped = _non_empty_string(value)
        if len(stripped) > max_length:
            raise ValueError(f"must be at most {max_length} characters")
        return stripped

    return AfterValidator(validate)


NonEmptyStr = Annotated[str, AfterValidator(_non_empty_string)]
NonEmptyStrList = Annotated[list[NonEmptyStr], Field(min_length=1)]
ChargeIdStr = Annotated[str, _bounded_string(64)]
ShortLabelStr = Annotated[str, _bounded_string(500)]
ChargeTextStr = Annotated[str, _bounded_string(4000)]
Verdict = Literal["JUSTIFIED", "NOT JUSTIFIED"]

MAX_CHARGE_SHEET_FACTS = 100
MAX_CHARGE_SHEET_OPEN_QUESTIONS = 50
MAX_CHARGE_SHEET_EVIDENCE_RULES = 50

_SENTENCE_BOUNDARY = re.compile(r"[.!?]+(?=\s|$)")


def count_sentences(text: str) -> int:
    """Practical sentence count based on terminal punctuation.

    This is a documented heuristic, not a full linguistic sentence parser.
    Abbreviations such as "Mr." can be over-counted.
    """
    stripped = text.strip()
    if not stripped:
        return 0
    parts = [part for part in _SENTENCE_BOUNDARY.split(stripped) if part.strip()]
    return len(parts) if parts else 1


def count_words(text: str) -> int:
    """Practical whitespace-delimited word count."""
    return len(text.split())


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Fact(StrictModel):
    fact_id: ChargeIdStr
    text: ChargeTextStr


class OpenQuestion(StrictModel):
    question_id: ChargeIdStr
    label: ShortLabelStr
    text: ChargeTextStr


class NotAllowedAsEvidence(StrictModel):
    rule: ChargeTextStr
    official_exception: ChargeTextStr
    override_mechanism_implemented: Literal[False]


class ChargeSheet(StrictModel):
    case_id: ChargeIdStr
    version: ShortLabelStr
    title: ShortLabelStr
    source: ChargeTextStr
    defendant: ShortLabelStr
    deceased: ShortLabelStr
    act: ChargeTextStr
    question: ChargeTextStr
    allowed_verdicts: Annotated[list[Verdict], Field(min_length=2, max_length=2)]
    judgment_type: ChargeTextStr
    agreed_factual_record: Annotated[
        list[Fact],
        Field(min_length=1, max_length=MAX_CHARGE_SHEET_FACTS),
    ]
    open_questions: Annotated[
        list[OpenQuestion],
        Field(min_length=1, max_length=MAX_CHARGE_SHEET_OPEN_QUESTIONS),
    ]
    note_to_judges: ChargeTextStr
    evidence_rules: Annotated[
        list[ChargeTextStr],
        Field(min_length=1, max_length=MAX_CHARGE_SHEET_EVIDENCE_RULES),
    ]
    not_allowed_as_evidence: NotAllowedAsEvidence

    @model_validator(mode="after")
    def validate_charge_sheet(self) -> "ChargeSheet":
        expected_verdicts = ["JUSTIFIED", "NOT JUSTIFIED"]
        if self.allowed_verdicts != expected_verdicts:
            raise ValueError(
                f"allowed_verdicts must be exactly {expected_verdicts!r}"
            )
        fact_ids = [fact.fact_id for fact in self.agreed_factual_record]
        if len(fact_ids) != len(set(fact_ids)):
            raise ValueError("agreed_factual_record fact IDs must be unique")
        question_ids = [question.question_id for question in self.open_questions]
        if len(question_ids) != len(set(question_ids)):
            raise ValueError("open_questions question IDs must be unique")
        return self

    @property
    def fact_ids(self) -> set[str]:
        return {fact.fact_id for fact in self.agreed_factual_record}


class AdvocateProfile(StrictModel):
    case_id: NonEmptyStr
    version: NonEmptyStr
    agent_id: NonEmptyStr
    role: Literal["advocate"]
    name: NonEmptyStr
    side: Literal["defense", "prosecution"]
    speaks_for: NonEmptyStr
    title: NonEmptyStr
    task: NonEmptyStr
    background: NonEmptyStr
    values: NonEmptyStrList
    key_evidence_to_stress: NonEmptyStrList
    how_to_argue: NonEmptyStr
    must_admit: NonEmptyStrList
    blind_spots: NonEmptyStrList
    tone: NonEmptyStr
    must_not: NonEmptyStrList
    output_format: Literal["advocate_output_format"]


class ProfileBook(StrictModel):
    title: NonEmptyStr
    takeaway: NonEmptyStr


class JudgeProfile(StrictModel):
    case_id: NonEmptyStr
    version: NonEmptyStr
    agent_id: NonEmptyStr
    role: Literal["judge"]
    judge: NonEmptyStr
    title: NonEmptyStr
    based_on: NonEmptyStr
    main_focus: NonEmptyStr
    books: Annotated[list[ProfileBook], Field(min_length=3, max_length=3)]
    questions_to_ask: NonEmptyStrList
    what_matters_most: NonEmptyStr
    limits: NonEmptyStr
    ruling_instructions: NonEmptyStr
    output_format: Literal["judge_output_format"]


class PositionFormat(StrictModel):
    description: NonEmptyStr
    max_sentences: Literal[1]


class ArgumentFormat(StrictModel):
    description: NonEmptyStr
    exact_items: Literal[3]
    requires_charge_sheet_fact_ids: Literal[True]
    item_shape: dict[str, NonEmptyStr]


class StrongestPointAgainstFormat(StrictModel):
    description: NonEmptyStr
    fields: dict[str, NonEmptyStr]


class ClosingFormat(StrictModel):
    description: NonEmptyStr
    max_words: Literal[120]


class DoubtFormat(StrictModel):
    description: NonEmptyStr


class AdvocateRequiredFields(StrictModel):
    position: PositionFormat
    argument: ArgumentFormat
    strongest_point_against: StrongestPointAgainstFormat
    doubt: DoubtFormat
    closing: ClosingFormat


class AdvocateOutputFormatAsset(StrictModel):
    format_id: Literal["advocate_output_format"]
    version: NonEmptyStr
    case_id: NonEmptyStr
    applies_to: Literal["advocate"]
    general_instructions: NonEmptyStrList
    required_fields: AdvocateRequiredFields


class VerdictFormat(StrictModel):
    description: NonEmptyStr
    allowed_verdicts: Annotated[list[Verdict], Field(min_length=2, max_length=2)]

    @model_validator(mode="after")
    def validate_allowed_verdicts(self) -> "VerdictFormat":
        expected = ["JUSTIFIED", "NOT JUSTIFIED"]
        if self.allowed_verdicts != expected:
            raise ValueError(f"allowed_verdicts must be exactly {expected!r}")
        return self


class MainPrincipleFormat(StrictModel):
    description: NonEmptyStr


class ReasonsFormat(StrictModel):
    description: NonEmptyStr
    min_items: Literal[2]
    item_shape: NonEmptyStr


class StrongestObjectionFormat(StrictModel):
    description: NonEmptyStr
    fields: dict[str, NonEmptyStr]


class JudgeRequiredFields(StrictModel):
    verdict: VerdictFormat
    main_principle: MainPrincipleFormat
    reasons: ReasonsFormat
    strongest_objection: StrongestObjectionFormat
    doubt: DoubtFormat


class JudgeOutputFormatAsset(StrictModel):
    format_id: Literal["judge_output_format"]
    version: NonEmptyStr
    case_id: NonEmptyStr
    applies_to: Literal["judge"]
    general_instructions: NonEmptyStrList
    required_fields: JudgeRequiredFields


class AdvocateArgumentPoint(StrictModel):
    point: NonEmptyStr
    fact_ids: Annotated[list[NonEmptyStr], Field(min_length=1)]


class StrongestPointAgainst(StrictModel):
    point: NonEmptyStr
    response: NonEmptyStr


class AdvocateOutput(StrictModel):
    position: NonEmptyStr
    argument: Annotated[list[AdvocateArgumentPoint], Field(min_length=3, max_length=3)]
    strongest_point_against: StrongestPointAgainst
    doubt: NonEmptyStr
    closing: NonEmptyStr

    @model_validator(mode="after")
    def validate_text_limits(self) -> "AdvocateOutput":
        sentences = count_sentences(self.position)
        if sentences != 1:
            raise ValueError(
                f"position must be one sentence (practical sentence count: {sentences})"
            )
        words = count_words(self.closing)
        if words > 120:
            raise ValueError(
                f"closing must contain at most 120 words (found {words})"
            )
        return self


class StrongestObjection(StrictModel):
    objection: NonEmptyStr
    response: NonEmptyStr


class JudgeOutput(StrictModel):
    verdict: Verdict
    main_principle: NonEmptyStr
    reasons: Annotated[list[NonEmptyStr], Field(min_length=2)]
    strongest_objection: StrongestObjection
    doubt: NonEmptyStr


class LLMObservation(StrictModel):
    agent_id: NonEmptyStr
    run_id: str | None = None
    requested_model: str | None = None
    actual_model: str | None = None
    execution_mode: str
    attempts: int = 1
    correction_attempts: int = Field(default=0, ge=0)
    latency_seconds: float | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    cost: float | None = None
    finish_reason: str | None = None
    failure_category: str | None = None
    model_mismatch: bool | None = None

    @model_validator(mode="after")
    def validate_model_mismatch(self) -> "LLMObservation":
        if self.model_mismatch is None:
            if self.requested_model is not None and self.actual_model is not None:
                self.model_mismatch = self.requested_model != self.actual_model
        elif self.requested_model is not None and self.actual_model is not None:
            expected = self.requested_model != self.actual_model
            if self.model_mismatch != expected:
                raise ValueError(
                    "model_mismatch is inconsistent with requested and actual models"
                )
        return self


AgentStatusValue = Literal["pending", "running", "succeeded", "failed"]


class AgentExecutionStatus(StrictModel):
    agent_id: NonEmptyStr
    agent_role: Literal["advocate", "judge"]
    name: NonEmptyStr
    status: AgentStatusValue
    side: Literal["defense", "prosecution"] | None = None
    title: str | None = None
    speaks_for: str | None = None
    based_on: str | None = None
    output: AdvocateOutput | JudgeOutput | None = None
    error: str | None = None
    started_at: str | None = None
    completed_at: str | None = None

    @model_validator(mode="after")
    def validate_status_consistency(self) -> "AgentExecutionStatus":
        if self.status == "succeeded":
            if self.output is None:
                raise ValueError("succeeded agent must include validated output")
            if self.error is not None:
                raise ValueError("succeeded agent must not include an error")
        elif self.status == "failed":
            if self.output is not None:
                raise ValueError("failed agent must not include output")
            if self.error is None or not self.error.strip():
                raise ValueError("failed agent must include an error message")
        else:
            if self.output is not None:
                raise ValueError("pending or running agent must not include output")
        return self


RunStatus = Literal["running", "completed", "failed", "incomplete"]


class ModelDiversitySummary(StrictModel):
    configured_distinct_models: list[str]
    configured_distinct_model_count: int
    configured_all_distinct: bool
    actual_distinct_models: list[str]
    actual_distinct_model_count: int
    actual_metadata_missing_agents: list[str]
    actual_model_mismatches: list[str]
    actual_all_distinct: bool | None = None


class RunRecord(StrictModel):
    run_id: NonEmptyStr
    case_id: NonEmptyStr
    version: TribunalVersion = "version_1"
    execution_mode: Literal["mock", "live"]
    status: RunStatus
    created_at: NonEmptyStr
    completed_at: str | None = None
    model_configuration: dict[str, Any]
    model_assignments: dict[str, NonEmptyStr] = Field(default_factory=dict)
    model_diversity: ModelDiversitySummary | None = None
    charge_sheet: ChargeSheet
    advocates: Annotated[list[AgentExecutionStatus], Field(min_length=4, max_length=4)]
    judges: Annotated[list[AgentExecutionStatus], Field(min_length=3, max_length=3)]
    observability: dict[str, LLMObservation] | None = None

    @model_validator(mode="after")
    def validate_run_agents(self) -> "RunRecord":
        if any(agent.agent_role != "advocate" for agent in self.advocates):
            raise ValueError("advocates must contain only advocate agent statuses")
        if any(agent.agent_role != "judge" for agent in self.judges):
            raise ValueError("judges must contain only judge agent statuses")
        advocate_ids = [agent.agent_id for agent in self.advocates]
        judge_ids = [agent.agent_id for agent in self.judges]
        if len(advocate_ids) != len(set(advocate_ids)):
            raise ValueError("advocate agent IDs must be unique")
        if len(judge_ids) != len(set(judge_ids)):
            raise ValueError("judge agent IDs must be unique")
        if set(advocate_ids) & set(judge_ids):
            raise ValueError("advocate and judge agent IDs must be distinct")
        if self.model_assignments:
            expected_ids = set(advocate_ids) | set(judge_ids)
            if set(self.model_assignments) != expected_ids:
                raise ValueError(
                    "model_assignments must contain exactly the seven participant IDs"
                )
            if self.version == "version_2":
                if len(set(self.model_assignments.values())) != 7:
                    raise ValueError(
                        "Version 2 model_assignments must contain seven distinct models"
                    )
            else:
                if len(set(self.model_assignments.values())) != 1:
                    raise ValueError(
                        "Version 1 model_assignments must use one shared model"
                    )
        return self


class RunCreateRequest(StrictModel):
    version: TribunalVersion = "version_1"
    case_id: NonEmptyStr | None = None
    charge_sheet: ChargeSheet | None = None

    @model_validator(mode="after")
    def validate_request(self) -> "RunCreateRequest":
        if self.case_id is None and self.charge_sheet is None:
            raise ValueError(
                "provide either case_id (preloaded case) or charge_sheet"
            )
        if (
            self.case_id is not None
            and self.charge_sheet is not None
            and self.case_id.casefold() != self.charge_sheet.case_id.casefold()
        ):
            raise ValueError(
                "case_id must match charge_sheet.case_id when both are provided"
            )
        return self


class CaseSummary(StrictModel):
    case_id: NonEmptyStr
    version: NonEmptyStr
    title: NonEmptyStr
