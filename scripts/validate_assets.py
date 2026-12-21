#!/usr/bin/env python3
"""Validate Tribunal structured case assets using only the standard library."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CASE_DIR = ROOT / "assets" / "private" / "cases" / "trb-js-001"
ADVOCATES_DIR = ROOT / "assets" / "private" / "advocates" / "trb-js-001"
JUDGES_DIR = ROOT / "assets" / "private" / "judges" / "trb-js-001"
FORMATS_DIR = ROOT / "assets" / "private" / "formats"
SOURCE_PATH = ROOT / "assets" / "source" / "case_asset_pack.txt"

EXPECTED_CASE_ID = "TRB-JS-001"
EXPECTED_VERSION = "1.0"
EXPECTED_VERDICTS = ["JUSTIFIED", "NOT JUSTIFIED"]
EXPECTED_FACT_IDS = [f"F-{index:02d}" for index in range(1, 9)]
EXPECTED_OPEN_QUESTIONS = [
    "urgency",
    "necessity",
    "authority",
    "motive",
    "proportion",
    "responsibility",
]
EXPECTED_ADVOCATES = {
    "jon_snow": ("Jon Snow", "defense"),
    "tyrion_lannister": ("Tyrion Lannister", "defense"),
    "daenerys_targaryen": ("Daenerys Targaryen", "prosecution"),
    "grey_worm": ("Grey Worm", "prosecution"),
}
EXPECTED_JUDGES = {
    "judge_a": (
        "Judge A",
        "Duty and Right",
        "Kant",
        [
            "Groundwork of the Metaphysics of Morals",
            "The Metaphysics of Morals",
            "Perpetual Peace",
        ],
    ),
    "judge_b": (
        "Judge B",
        "Harm and Liberty",
        "Mill",
        [
            "Utilitarianism",
            "On Liberty",
            "Considerations on Representative Government",
        ],
    ),
    "judge_c": (
        "Judge C",
        "Power and Responsibility",
        "Arendt",
        [
            "The Human Condition",
            "On Violence",
            "Eichmann in Jerusalem",
        ],
    ),
}

ADVOCATE_STRING_FIELDS = [
    "case_id",
    "version",
    "agent_id",
    "role",
    "name",
    "side",
    "speaks_for",
    "title",
    "task",
    "background",
    "how_to_argue",
    "tone",
    "output_format",
]
ADVOCATE_LIST_FIELDS = [
    "values",
    "key_evidence_to_stress",
    "must_admit",
    "blind_spots",
    "must_not",
]
JUDGE_STRING_FIELDS = [
    "case_id",
    "version",
    "agent_id",
    "role",
    "judge",
    "title",
    "based_on",
    "main_focus",
    "what_matters_most",
    "limits",
    "ruling_instructions",
    "output_format",
]


def is_non_empty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def is_non_empty_string_list(value: Any) -> bool:
    return (
        isinstance(value, list)
        and len(value) > 0
        and all(is_non_empty_string(item) for item in value)
    )


def load_json(path: Path, errors: list[str]) -> Any | None:
    relative_path = path.relative_to(ROOT)
    if not path.is_file():
        errors.append(f"Missing JSON file: {relative_path}")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON syntax in {relative_path}: {exc}")
        return None


def require_string_fields(
    document: dict[str, Any], fields: list[str], label: str, errors: list[str]
) -> None:
    for field in fields:
        if not is_non_empty_string(document.get(field)):
            errors.append(f"{label}: missing or empty string field '{field}'")


def require_list_fields(
    document: dict[str, Any], fields: list[str], label: str, errors: list[str]
) -> None:
    for field in fields:
        if not is_non_empty_string_list(document.get(field)):
            errors.append(
                f"{label}: field '{field}' must be a non-empty list of non-empty strings"
            )


def validate_charge_sheet(errors: list[str]) -> dict[str, int]:
    path = CASE_DIR / "charge_sheet.json"
    document = load_json(path, errors)
    summary = {"facts": 0, "open_questions": 0}
    if document is None:
        return summary
    if not isinstance(document, dict):
        errors.append("charge_sheet.json: top-level value must be an object")
        return summary

    require_string_fields(
        document,
        [
            "case_id",
            "version",
            "title",
            "source",
            "defendant",
            "deceased",
            "act",
            "question",
            "judgment_type",
            "note_to_judges",
        ],
        "charge_sheet.json",
        errors,
    )

    if document.get("case_id") != EXPECTED_CASE_ID:
        errors.append(f"charge_sheet.json: case_id must be {EXPECTED_CASE_ID!r}")
    if str(document.get("version")) != EXPECTED_VERSION:
        errors.append(f"charge_sheet.json: version must be {EXPECTED_VERSION!r}")
    if document.get("allowed_verdicts") != EXPECTED_VERDICTS:
        errors.append(
            "charge_sheet.json: allowed_verdicts must be exactly "
            f"{EXPECTED_VERDICTS!r}"
        )

    facts = document.get("agreed_factual_record")
    if not isinstance(facts, list) or not facts:
        errors.append("charge_sheet.json: agreed_factual_record must be a non-empty list")
    else:
        fact_ids: list[str] = []
        for index, fact in enumerate(facts):
            label = f"charge_sheet.json: agreed_factual_record[{index}]"
            if not isinstance(fact, dict):
                errors.append(f"{label} must be an object")
                continue
            fact_id = fact.get("fact_id")
            text = fact.get("text")
            if not is_non_empty_string(fact_id):
                errors.append(f"{label}: missing or empty fact_id")
            else:
                fact_ids.append(fact_id)
            if not is_non_empty_string(text):
                errors.append(f"{label}: missing or empty text")
        duplicates = sorted(
            fact_id for fact_id in set(fact_ids) if fact_ids.count(fact_id) > 1
        )
        if duplicates:
            errors.append(
                "charge_sheet.json: duplicate fact IDs: " + ", ".join(duplicates)
            )
        if fact_ids != EXPECTED_FACT_IDS:
            errors.append(
                "charge_sheet.json: fact IDs must be exactly "
                f"{EXPECTED_FACT_IDS!r} in order"
            )
        summary["facts"] = len(facts)

    questions = document.get("open_questions")
    if not isinstance(questions, list) or not questions:
        errors.append("charge_sheet.json: open_questions must be a non-empty list")
    else:
        question_ids: list[str] = []
        for index, question in enumerate(questions):
            label = f"charge_sheet.json: open_questions[{index}]"
            if not isinstance(question, dict):
                errors.append(f"{label} must be an object")
                continue
            question_id = question.get("question_id")
            if not is_non_empty_string(question_id):
                errors.append(f"{label}: missing or empty question_id")
            else:
                question_ids.append(question_id)
            if not is_non_empty_string(question.get("label")):
                errors.append(f"{label}: missing or empty label")
            if not is_non_empty_string(question.get("text")):
                errors.append(f"{label}: missing or empty text")
        duplicates = sorted(
            question_id
            for question_id in set(question_ids)
            if question_ids.count(question_id) > 1
        )
        if duplicates:
            errors.append(
                "charge_sheet.json: duplicate question IDs: " + ", ".join(duplicates)
            )
        if question_ids != EXPECTED_OPEN_QUESTIONS:
            errors.append(
                "charge_sheet.json: open question IDs must be exactly "
                f"{EXPECTED_OPEN_QUESTIONS!r} in order"
            )
        summary["open_questions"] = len(questions)

    if not is_non_empty_string_list(document.get("evidence_rules")):
        errors.append(
            "charge_sheet.json: evidence_rules must be a non-empty list of strings"
        )

    excluded = document.get("not_allowed_as_evidence")
    if not isinstance(excluded, dict):
        errors.append("charge_sheet.json: not_allowed_as_evidence must be an object")
    else:
        if not is_non_empty_string(excluded.get("rule")):
            errors.append(
                "charge_sheet.json: not_allowed_as_evidence.rule must be a non-empty string"
            )
        if not is_non_empty_string(excluded.get("official_exception")):
            errors.append(
                "charge_sheet.json: not_allowed_as_evidence.official_exception "
                "must be a non-empty string"
            )
        if excluded.get("override_mechanism_implemented") is not False:
            errors.append(
                "charge_sheet.json: not_allowed_as_evidence.override_mechanism_implemented "
                "must be false"
            )

    return summary


def validate_advocates(errors: list[str]) -> dict[str, Any]:
    files = sorted(ADVOCATES_DIR.glob("*.json"))
    summary: dict[str, Any] = {"total": len(files), "defense": 0, "prosecution": 0}

    if len(files) != len(EXPECTED_ADVOCATES):
        errors.append(
            f"Advocates: expected exactly {len(EXPECTED_ADVOCATES)} profile files, "
            f"found {len(files)}"
        )

    found_ids = {path.stem for path in files}
    expected_ids = set(EXPECTED_ADVOCATES)
    for missing in sorted(expected_ids - found_ids):
        errors.append(f"Advocates: missing profile for {missing}")
    for unexpected in sorted(found_ids - expected_ids):
        errors.append(f"Advocates: unexpected profile file {unexpected}.json")

    seen_names: list[str] = []
    for path in files:
        label = f"advocates/{path.name}"
        document = load_json(path, errors)
        if document is None:
            continue
        if not isinstance(document, dict):
            errors.append(f"{label}: top-level value must be an object")
            continue

        require_string_fields(document, ADVOCATE_STRING_FIELDS, label, errors)
        require_list_fields(document, ADVOCATE_LIST_FIELDS, label, errors)

        if document.get("case_id") != EXPECTED_CASE_ID:
            errors.append(f"{label}: case_id must be {EXPECTED_CASE_ID!r}")
        if str(document.get("version")) != EXPECTED_VERSION:
            errors.append(f"{label}: version must be {EXPECTED_VERSION!r}")
        if document.get("role") != "advocate":
            errors.append(f"{label}: role must be 'advocate'")
        if document.get("output_format") != "advocate_output_format":
            errors.append(
                f"{label}: output_format must be 'advocate_output_format'"
            )

        expected = EXPECTED_ADVOCATES.get(path.stem)
        if expected:
            expected_name, expected_side = expected
            if document.get("agent_id") != path.stem:
                errors.append(f"{label}: agent_id must match filename stem")
            if document.get("name") != expected_name:
                errors.append(f"{label}: name must be {expected_name!r}")
            if document.get("side") != expected_side:
                errors.append(f"{label}: side must be {expected_side!r}")

        side = document.get("side")
        if side in ("defense", "prosecution"):
            summary[side] += 1
        else:
            errors.append(f"{label}: side must be 'defense' or 'prosecution'")

        name = document.get("name")
        if is_non_empty_string(name):
            seen_names.append(name)
        if not is_non_empty_string(document.get("speaks_for")):
            errors.append(f"{label}: speaks_for must be a non-empty string")

    duplicate_names = sorted(
        name for name in set(seen_names) if seen_names.count(name) > 1
    )
    if duplicate_names:
        errors.append("Advocates: duplicate names: " + ", ".join(duplicate_names))

    if summary["total"] == 4:
        if summary["defense"] != 2 or summary["prosecution"] != 2:
            errors.append(
                "Advocates: side distribution must be 2 defense and 2 prosecution, "
                f"found {summary['defense']} defense and {summary['prosecution']} prosecution"
            )

    return summary


def validate_judges(errors: list[str]) -> dict[str, Any]:
    files = sorted(JUDGES_DIR.glob("*.json"))
    summary: dict[str, Any] = {"total": len(files), "books_per_judge": {}}

    if len(files) != len(EXPECTED_JUDGES):
        errors.append(
            f"Judges: expected exactly {len(EXPECTED_JUDGES)} profile files, "
            f"found {len(files)}"
        )

    found_ids = {path.stem for path in files}
    expected_ids = set(EXPECTED_JUDGES)
    for missing in sorted(expected_ids - found_ids):
        errors.append(f"Judges: missing profile for {missing}")
    for unexpected in sorted(found_ids - expected_ids):
        errors.append(f"Judges: unexpected profile file {unexpected}.json")

    for path in files:
        label = f"judges/{path.name}"
        document = load_json(path, errors)
        if document is None:
            continue
        if not isinstance(document, dict):
            errors.append(f"{label}: top-level value must be an object")
            continue

        require_string_fields(document, JUDGE_STRING_FIELDS, label, errors)

        if document.get("case_id") != EXPECTED_CASE_ID:
            errors.append(f"{label}: case_id must be {EXPECTED_CASE_ID!r}")
        if str(document.get("version")) != EXPECTED_VERSION:
            errors.append(f"{label}: version must be {EXPECTED_VERSION!r}")
        if document.get("role") != "judge":
            errors.append(f"{label}: role must be 'judge'")
        if document.get("output_format") != "judge_output_format":
            errors.append(f"{label}: output_format must be 'judge_output_format'")

        expected = EXPECTED_JUDGES.get(path.stem)
        if expected:
            expected_judge, expected_title, expected_based_on, expected_books = expected
            if document.get("agent_id") != path.stem:
                errors.append(f"{label}: agent_id must match filename stem")
            if document.get("judge") != expected_judge:
                errors.append(f"{label}: judge must be {expected_judge!r}")
            if document.get("title") != expected_title:
                errors.append(f"{label}: title must be {expected_title!r}")
            if document.get("based_on") != expected_based_on:
                errors.append(f"{label}: based_on must be {expected_based_on!r}")

            books = document.get("books")
            if not isinstance(books, list):
                errors.append(f"{label}: books must be a list")
            else:
                summary["books_per_judge"][path.stem] = len(books)
                if len(books) != 3:
                    errors.append(
                        f"{label}: expected exactly 3 books, found {len(books)}"
                    )
                titles: list[str] = []
                for index, book in enumerate(books):
                    book_label = f"{label}: books[{index}]"
                    if not isinstance(book, dict):
                        errors.append(f"{book_label} must be an object")
                        continue
                    title = book.get("title")
                    takeaway = book.get("takeaway")
                    if not is_non_empty_string(title):
                        errors.append(f"{book_label}: missing or empty title")
                    else:
                        titles.append(title)
                    if not is_non_empty_string(takeaway):
                        errors.append(f"{book_label}: missing or empty takeaway")
                if titles != expected_books:
                    errors.append(
                        f"{label}: book titles must be exactly {expected_books!r}"
                    )

        if not is_non_empty_string_list(document.get("questions_to_ask")):
            errors.append(
                f"{label}: questions_to_ask must be a non-empty list of strings"
            )

    return summary


def validate_formats(errors: list[str]) -> dict[str, int]:
    summary: dict[str, int] = {}

    advocate_format = load_json(
        FORMATS_DIR / "advocate_output_format.json", errors
    )
    if isinstance(advocate_format, dict):
        if advocate_format.get("format_id") != "advocate_output_format":
            errors.append(
                "advocate_output_format.json: format_id must be 'advocate_output_format'"
            )
        if str(advocate_format.get("version")) != EXPECTED_VERSION:
            errors.append(
                f"advocate_output_format.json: version must be {EXPECTED_VERSION!r}"
            )
        if advocate_format.get("case_id") != EXPECTED_CASE_ID:
            errors.append(
                f"advocate_output_format.json: case_id must be {EXPECTED_CASE_ID!r}"
            )
        if advocate_format.get("applies_to") != "advocate":
            errors.append(
                "advocate_output_format.json: applies_to must be 'advocate'"
            )
        if not is_non_empty_string_list(advocate_format.get("general_instructions")):
            errors.append(
                "advocate_output_format.json: general_instructions must be a non-empty list"
            )
        fields = advocate_format.get("required_fields")
        if not isinstance(fields, dict):
            errors.append(
                "advocate_output_format.json: required_fields must be an object"
            )
        else:
            expected_fields = {
                "position",
                "argument",
                "strongest_point_against",
                "doubt",
                "closing",
            }
            missing = sorted(expected_fields - set(fields))
            if missing:
                errors.append(
                    "advocate_output_format.json: missing required output fields: "
                    + ", ".join(missing)
                )
            argument = fields.get("argument")
            if not isinstance(argument, dict):
                errors.append(
                    "advocate_output_format.json: argument must be an object"
                )
            else:
                if argument.get("exact_items") != 3:
                    errors.append(
                        "advocate_output_format.json: argument.exact_items must be 3"
                    )
                if argument.get("requires_charge_sheet_fact_ids") is not True:
                    errors.append(
                        "advocate_output_format.json: argument.requires_charge_sheet_fact_ids "
                        "must be true"
                    )
                item_shape = argument.get("item_shape")
                if not isinstance(item_shape, dict) or not {
                    "point",
                    "fact_ids",
                }.issubset(item_shape):
                    errors.append(
                        "advocate_output_format.json: argument.item_shape must define "
                        "'point' and 'fact_ids'"
                    )
            position = fields.get("position")
            if not isinstance(position, dict) or position.get("max_sentences") != 1:
                errors.append(
                    "advocate_output_format.json: position.max_sentences must be 1"
                )
            closing = fields.get("closing")
            if not isinstance(closing, dict) or closing.get("max_words") != 120:
                errors.append(
                    "advocate_output_format.json: closing.max_words must be 120"
                )
            strongest = fields.get("strongest_point_against")
            if not isinstance(strongest, dict) or not isinstance(
                strongest.get("fields"), dict
            ) or not {"point", "response"}.issubset(strongest["fields"]):
                errors.append(
                    "advocate_output_format.json: strongest_point_against must define "
                    "'point' and 'response' fields"
                )
            for field_name, field_definition in fields.items():
                if not isinstance(field_definition, dict):
                    errors.append(
                        "advocate_output_format.json: required_fields."
                        f"{field_name} must be an object"
                    )
                elif not is_non_empty_string(field_definition.get("description")):
                    errors.append(
                        "advocate_output_format.json: required_fields."
                        f"{field_name}.description must be a non-empty string"
                    )
        summary["advocate_fields"] = (
            len(advocate_format.get("required_fields", {}))
            if isinstance(advocate_format.get("required_fields"), dict)
            else 0
        )

    judge_format = load_json(FORMATS_DIR / "judge_output_format.json", errors)
    if isinstance(judge_format, dict):
        if judge_format.get("format_id") != "judge_output_format":
            errors.append(
                "judge_output_format.json: format_id must be 'judge_output_format'"
            )
        if str(judge_format.get("version")) != EXPECTED_VERSION:
            errors.append(
                f"judge_output_format.json: version must be {EXPECTED_VERSION!r}"
            )
        if judge_format.get("case_id") != EXPECTED_CASE_ID:
            errors.append(
                f"judge_output_format.json: case_id must be {EXPECTED_CASE_ID!r}"
            )
        if judge_format.get("applies_to") != "judge":
            errors.append("judge_output_format.json: applies_to must be 'judge'")
        if not is_non_empty_string_list(judge_format.get("general_instructions")):
            errors.append(
                "judge_output_format.json: general_instructions must be a non-empty list"
            )
        fields = judge_format.get("required_fields")
        if not isinstance(fields, dict):
            errors.append(
                "judge_output_format.json: required_fields must be an object"
            )
        else:
            expected_fields = {
                "verdict",
                "main_principle",
                "reasons",
                "strongest_objection",
                "doubt",
            }
            missing = sorted(expected_fields - set(fields))
            if missing:
                errors.append(
                    "judge_output_format.json: missing required output fields: "
                    + ", ".join(missing)
                )
            verdict = fields.get("verdict")
            if not isinstance(verdict, dict):
                errors.append("judge_output_format.json: verdict must be an object")
            else:
                if verdict.get("allowed_verdicts") != EXPECTED_VERDICTS:
                    errors.append(
                        "judge_output_format.json: verdict.allowed_verdicts must be "
                        f"exactly {EXPECTED_VERDICTS!r}"
                    )
            reasons = fields.get("reasons")
            if not isinstance(reasons, dict) or reasons.get("min_items") != 2:
                errors.append(
                    "judge_output_format.json: reasons.min_items must be 2"
                )
            strongest = fields.get("strongest_objection")
            if not isinstance(strongest, dict) or not isinstance(
                strongest.get("fields"), dict
            ) or not {"objection", "response"}.issubset(strongest["fields"]):
                errors.append(
                    "judge_output_format.json: strongest_objection must define "
                    "'objection' and 'response' fields"
                )
            for field_name, field_definition in fields.items():
                if not isinstance(field_definition, dict):
                    errors.append(
                        "judge_output_format.json: required_fields."
                        f"{field_name} must be an object"
                    )
                elif not is_non_empty_string(field_definition.get("description")):
                    errors.append(
                        "judge_output_format.json: required_fields."
                        f"{field_name}.description must be a non-empty string"
                    )
        summary["judge_fields"] = (
            len(judge_format.get("required_fields", {}))
            if isinstance(judge_format.get("required_fields"), dict)
            else 0
        )

    return summary


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def collect_source_strings(errors: list[str]) -> list[tuple[str, str]]:
    checks: list[tuple[str, str]] = []

    charge_sheet = load_json(CASE_DIR / "charge_sheet.json", errors)
    if isinstance(charge_sheet, dict):
        for field in [
            "title",
            "source",
            "defendant",
            "deceased",
            "act",
            "question",
            "judgment_type",
            "note_to_judges",
        ]:
            value = charge_sheet.get(field)
            if is_non_empty_string(value):
                checks.append((f"charge_sheet.{field}", value))
        facts = charge_sheet.get("agreed_factual_record")
        if isinstance(facts, list):
            for index, fact in enumerate(facts):
                if isinstance(fact, dict) and is_non_empty_string(fact.get("text")):
                    checks.append(
                        (f"charge_sheet.agreed_factual_record[{index}].text", fact["text"])
                    )
        questions = charge_sheet.get("open_questions")
        if isinstance(questions, list):
            for index, question in enumerate(questions):
                if isinstance(question, dict):
                    if is_non_empty_string(question.get("label")):
                        checks.append(
                            (
                                f"charge_sheet.open_questions[{index}].label",
                                question["label"],
                            )
                        )
                    if is_non_empty_string(question.get("text")):
                        checks.append(
                            (
                                f"charge_sheet.open_questions[{index}].text",
                                question["text"],
                            )
                        )
        rules = charge_sheet.get("evidence_rules")
        if isinstance(rules, list):
            for index, rule in enumerate(rules):
                if is_non_empty_string(rule):
                    checks.append((f"charge_sheet.evidence_rules[{index}]", rule))
        excluded = charge_sheet.get("not_allowed_as_evidence")
        if isinstance(excluded, dict):
            for field in ["rule", "official_exception"]:
                value = excluded.get(field)
                if is_non_empty_string(value):
                    checks.append(
                        (f"charge_sheet.not_allowed_as_evidence.{field}", value)
                    )

    for directory, fields in [
        (ADVOCATES_DIR, ["name", "title", "task", "background", "how_to_argue", "tone"]),
        (
            JUDGES_DIR,
            [
                "judge",
                "title",
                "based_on",
                "main_focus",
                "what_matters_most",
                "limits",
                "ruling_instructions",
            ],
        ),
    ]:
        for path in sorted(directory.glob("*.json")):
            document = load_json(path, errors)
            if not isinstance(document, dict):
                continue
            prefix = f"{path.parent.name}/{path.stem}"
            for field in fields:
                value = document.get(field)
                if is_non_empty_string(value):
                    checks.append((f"{prefix}.{field}", value))
            for field in [
                "values",
                "key_evidence_to_stress",
                "must_admit",
                "blind_spots",
                "must_not",
                "questions_to_ask",
            ]:
                values = document.get(field)
                if isinstance(values, list):
                    for index, value in enumerate(values):
                        if is_non_empty_string(value):
                            checks.append((f"{prefix}.{field}[{index}]", value))
            books = document.get("books")
            if isinstance(books, list):
                for index, book in enumerate(books):
                    if not isinstance(book, dict):
                        continue
                    for field in ["title", "takeaway"]:
                        value = book.get(field)
                        if is_non_empty_string(value):
                            checks.append(
                                (f"{prefix}.books[{index}].{field}", value)
                            )

    advocate_format = load_json(
        FORMATS_DIR / "advocate_output_format.json", errors
    )
    if isinstance(advocate_format, dict):
        fields = advocate_format.get("required_fields")
        if isinstance(fields, dict):
            for field_name in [
                "position",
                "argument",
                "strongest_point_against",
                "doubt",
                "closing",
            ]:
                definition = fields.get(field_name)
                if isinstance(definition, dict) and is_non_empty_string(
                    definition.get("description")
                ):
                    checks.append(
                        (
                            f"advocate_output_format.required_fields.{field_name}.description",
                            definition["description"],
                        )
                    )

    judge_format = load_json(FORMATS_DIR / "judge_output_format.json", errors)
    if isinstance(judge_format, dict):
        instructions = judge_format.get("general_instructions")
        if isinstance(instructions, list) and len(instructions) > 1:
            if is_non_empty_string(instructions[1]):
                checks.append(
                    ("judge_output_format.general_instructions[1]", instructions[1])
                )
        fields = judge_format.get("required_fields")
        if isinstance(fields, dict):
            for field_name in [
                "verdict",
                "main_principle",
                "reasons",
                "strongest_objection",
                "doubt",
            ]:
                definition = fields.get(field_name)
                if isinstance(definition, dict) and is_non_empty_string(
                    definition.get("description")
                ):
                    checks.append(
                        (
                            f"judge_output_format.required_fields.{field_name}.description",
                            definition["description"],
                        )
                    )

    return checks


def validate_source_fidelity(errors: list[str]) -> int:
    if not SOURCE_PATH.is_file():
        errors.append(
            "Source fidelity: official source file not found at "
            f"{SOURCE_PATH.relative_to(ROOT)}"
        )
        return 0
    normalized_source = normalize_text(SOURCE_PATH.read_text(encoding="utf-8"))
    checks = collect_source_strings(errors)
    checked_count = 0
    for label, value in checks:
        normalized_value = normalize_text(value)
        checked_count += 1
        if normalized_value not in normalized_source:
            errors.append(
                f"Source fidelity: {label} not found verbatim in official source"
            )
    return checked_count


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate Tribunal structured case assets."
    )
    parser.add_argument(
        "--check-source",
        action="store_true",
        help="also compare source-derived strings against the local official source pack",
    )
    args = parser.parse_args()

    errors: list[str] = []

    charge_summary = validate_charge_sheet(errors)
    advocate_summary = validate_advocates(errors)
    judge_summary = validate_judges(errors)
    format_summary = validate_formats(errors)
    source_strings_checked = (
        validate_source_fidelity(errors) if args.check_source else 0
    )

    if errors:
        print("FAIL: Tribunal asset validation found problems:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    print("PASS: Tribunal asset validation succeeded.")
    print(
        "  Charge sheet: "
        f"{charge_summary['facts']} facts, "
        f"{charge_summary['open_questions']} open questions"
    )
    print(
        "  Advocates: "
        f"{advocate_summary['total']} profiles "
        f"({advocate_summary['defense']} defense, "
        f"{advocate_summary['prosecution']} prosecution)"
    )
    print(
        "  Judges: "
        f"{judge_summary['total']} profiles, "
        f"books per judge {judge_summary['books_per_judge']}"
    )
    print(
        "  Formats: "
        f"{format_summary.get('advocate_fields', 0)} advocate fields, "
        f"{format_summary.get('judge_fields', 0)} judge fields"
    )
    if args.check_source:
        print(
            "  Source fidelity: "
            f"{source_strings_checked} source-derived strings found verbatim"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
