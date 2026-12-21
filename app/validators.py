from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from app.schemas import AdvocateOutput, ChargeSheet, JudgeOutput


class OutputValidationError(ValueError):
    def __init__(self, message: str, errors: list[str] | None = None) -> None:
        super().__init__(message)
        self.errors = errors or [message]


def _format_pydantic_errors(exc: ValidationError) -> str:
    details = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", ())) or "<root>"
        details.append(f"{location}: {error.get('msg', 'invalid value')}")
    return "; ".join(details)


def validate_advocate_output(
    raw: str | dict[str, Any],
    charge_sheet: ChargeSheet,
) -> AdvocateOutput:
    try:
        output = AdvocateOutput.model_validate_json(raw) if isinstance(raw, str) else AdvocateOutput.model_validate(raw)
    except ValidationError as exc:
        raise OutputValidationError(
            f"Invalid advocate output: {_format_pydantic_errors(exc)}",
            [
                f"{'.'.join(str(part) for part in error.get('loc', ()))}: {error.get('msg')}"
                for error in exc.errors()
            ],
        ) from exc

    valid_fact_ids = charge_sheet.fact_ids
    errors: list[str] = []
    for index, point in enumerate(output.argument):
        for fact_id in point.fact_ids:
            if fact_id not in valid_fact_ids:
                errors.append(
                    f"argument[{index}].fact_ids: unknown charge-sheet fact ID {fact_id!r}"
                )
        if len(point.fact_ids) != len(set(point.fact_ids)):
            errors.append(
                f"argument[{index}].fact_ids: duplicate fact IDs are not allowed"
            )
    if errors:
        raise OutputValidationError(
            "Invalid advocate output evidence references: " + "; ".join(errors),
            errors,
        )
    return output


def validate_judge_output(
    raw: str | dict[str, Any],
    charge_sheet: ChargeSheet | None = None,
) -> JudgeOutput:
    del charge_sheet
    try:
        return JudgeOutput.model_validate_json(raw) if isinstance(raw, str) else JudgeOutput.model_validate(raw)
    except ValidationError as exc:
        raise OutputValidationError(
            f"Invalid judge output: {_format_pydantic_errors(exc)}",
            [
                f"{'.'.join(str(part) for part in error.get('loc', ()))}: {error.get('msg')}"
                for error in exc.errors()
            ],
        ) from exc
