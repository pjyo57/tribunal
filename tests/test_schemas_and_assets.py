from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.asset_loader import (
    AssetConfigurationError,
    AssetLoader,
    CaseNotFoundError,
    InvalidCaseIdError,
)
from app.schemas import ChargeSheet, count_sentences, count_words
from conftest import CASE_ID, write_synthetic_assets


def _charge_sheet_dict(root: Path) -> dict:
    path = root / "cases" / CASE_ID.lower() / "charge_sheet.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _write_charge_sheet(root: Path, data: dict) -> None:
    path = root / "cases" / CASE_ID.lower() / "charge_sheet.json"
    path.write_text(json.dumps(data), encoding="utf-8")


def test_successful_asset_loading(synthetic_asset_dir: Path) -> None:
    assets = AssetLoader(synthetic_asset_dir).load_case(CASE_ID)
    assert assets.charge_sheet.case_id == CASE_ID
    assert len(assets.advocates) == 4
    assert sum(profile.side == "defense" for profile in assets.advocates) == 2
    assert sum(profile.side == "prosecution" for profile in assets.advocates) == 2
    assert len(assets.judges) == 3
    assert all(len(profile.books) == 3 for profile in assets.judges)
    assert assets.advocate_format.applies_to == "advocate"
    assert assets.judge_format.applies_to == "judge"


def test_list_cases_returns_summary(synthetic_asset_dir: Path) -> None:
    summaries = AssetLoader(synthetic_asset_dir).list_cases()
    assert len(summaries) == 1
    assert summaries[0].case_id == CASE_ID


def test_missing_asset_directory(tmp_path: Path) -> None:
    loader = AssetLoader(tmp_path / "does_not_exist")
    with pytest.raises(AssetConfigurationError, match="does not exist"):
        loader.load_case(CASE_ID)


def test_missing_case_raises_not_found(synthetic_asset_dir: Path) -> None:
    loader = AssetLoader(synthetic_asset_dir)
    with pytest.raises(CaseNotFoundError):
        loader.load_case("UNKNOWN-CASE")


def test_missing_asset_file_is_clear(synthetic_asset_dir: Path) -> None:
    target = synthetic_asset_dir / "formats" / "judge_output_format.json"
    target.unlink()
    with pytest.raises(AssetConfigurationError, match="Missing asset file"):
        AssetLoader(synthetic_asset_dir).load_case(CASE_ID)


def test_invalid_json_asset_is_rejected(synthetic_asset_dir: Path) -> None:
    target = synthetic_asset_dir / "cases" / CASE_ID.lower() / "charge_sheet.json"
    target.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(AssetConfigurationError, match="charge_sheet.json"):
        AssetLoader(synthetic_asset_dir).load_case(CASE_ID)


def test_wrong_advocate_count_is_rejected(synthetic_asset_dir: Path) -> None:
    advocate_dir = synthetic_asset_dir / "advocates" / CASE_ID.lower()
    (advocate_dir / "advocate_def_two.json").unlink()
    with pytest.raises(AssetConfigurationError, match="expected exactly 4"):
        AssetLoader(synthetic_asset_dir).load_case(CASE_ID)


def test_wrong_judge_count_is_rejected(synthetic_asset_dir: Path) -> None:
    judge_dir = synthetic_asset_dir / "judges" / CASE_ID.lower()
    (judge_dir / "judge_c.json").unlink()
    with pytest.raises(AssetConfigurationError, match="expected exactly 3"):
        AssetLoader(synthetic_asset_dir).load_case(CASE_ID)


def test_wrong_side_distribution_is_rejected(synthetic_asset_dir: Path) -> None:
    path = (
        synthetic_asset_dir
        / "advocates"
        / CASE_ID.lower()
        / "advocate_pros_two.json"
    )
    profile = json.loads(path.read_text(encoding="utf-8"))
    profile["side"] = "defense"
    path.write_text(json.dumps(profile), encoding="utf-8")
    with pytest.raises(AssetConfigurationError, match="2 defense and 2 prosecution"):
        AssetLoader(synthetic_asset_dir).load_case(CASE_ID)


def test_charge_sheet_validates(synthetic_asset_dir: Path) -> None:
    charge_sheet = ChargeSheet.model_validate(_charge_sheet_dict(synthetic_asset_dir))
    assert charge_sheet.fact_ids == {"F-01", "F-02", "F-03", "F-04"}


def test_charge_sheet_rejects_missing_required_field(synthetic_asset_dir: Path) -> None:
    data = _charge_sheet_dict(synthetic_asset_dir)
    del data["question"]
    with pytest.raises(ValidationError):
        ChargeSheet.model_validate(data)


def test_charge_sheet_rejects_invalid_verdicts(synthetic_asset_dir: Path) -> None:
    data = _charge_sheet_dict(synthetic_asset_dir)
    data["allowed_verdicts"] = ["JUSTIFIED", "MAYBE"]
    with pytest.raises(ValidationError):
        ChargeSheet.model_validate(data)


def test_charge_sheet_rejects_duplicate_fact_ids(synthetic_asset_dir: Path) -> None:
    data = _charge_sheet_dict(synthetic_asset_dir)
    data["agreed_factual_record"][1]["fact_id"] = "F-01"
    with pytest.raises(ValidationError, match="unique"):
        ChargeSheet.model_validate(data)


def test_charge_sheet_rejects_unexpected_field(synthetic_asset_dir: Path) -> None:
    data = _charge_sheet_dict(synthetic_asset_dir)
    data["unexpected"] = True
    with pytest.raises(ValidationError):
        ChargeSheet.model_validate(data)


def test_charge_sheet_rejects_override_mechanism(synthetic_asset_dir: Path) -> None:
    data = _charge_sheet_dict(synthetic_asset_dir)
    data["not_allowed_as_evidence"]["override_mechanism_implemented"] = True
    with pytest.raises(ValidationError):
        ChargeSheet.model_validate(data)


def test_invalid_charge_sheet_asset_is_rejected(synthetic_asset_dir: Path) -> None:
    data = _charge_sheet_dict(synthetic_asset_dir)
    data["allowed_verdicts"] = ["JUSTIFIED"]
    _write_charge_sheet(synthetic_asset_dir, data)
    with pytest.raises(AssetConfigurationError):
        AssetLoader(synthetic_asset_dir).load_case(CASE_ID)


def test_practical_sentence_and_word_count_helpers() -> None:
    assert count_sentences("One sentence only.") == 1
    assert count_sentences("First sentence. Second sentence.") == 2
    assert count_words("one two three") == 3


def test_asset_loader_from_environment(
    synthetic_asset_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TRIBUNAL_ASSET_DIR", str(synthetic_asset_dir))
    assets = AssetLoader().load_case(CASE_ID)
    assert len(assets.advocates) == 4


@pytest.mark.parametrize(
    "bad_case_id",
    [
        "",
        ".",
        "..",
        "../TRB-JS-001",
        "..\\TRB-JS-001",
        "/etc/passwd",
        "TRB/JS",
        "TRB\\JS",
        "TRB JS",
        "../../outside",
        "CASE.JSON",
        "A" * 65,
        "TRB-JS-001\x00",
    ],
)
def test_invalid_case_identifiers_are_rejected_before_path_use(
    synthetic_asset_dir: Path, bad_case_id: str
) -> None:
    loader = AssetLoader(synthetic_asset_dir)
    with pytest.raises(InvalidCaseIdError):
        loader.load_case(bad_case_id)


def test_symlinked_case_directory_cannot_escape_asset_root(
    synthetic_asset_dir: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "outside_case"
    outside.mkdir()
    (outside / "charge_sheet.json").write_text("{}", encoding="utf-8")
    link = synthetic_asset_dir / "cases" / "evilcase"
    link.symlink_to(outside, target_is_directory=True)
    with pytest.raises(InvalidCaseIdError):
        AssetLoader(synthetic_asset_dir).load_case("EVILCASE")


def test_unsupported_case_id_is_graceful_error_not_path_error(
    synthetic_asset_dir: Path,
) -> None:
    with pytest.raises(CaseNotFoundError, match="not found"):
        AssetLoader(synthetic_asset_dir).load_case("VALID-BUT-MISSING")
