from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.schemas import (
    AdvocateOutputFormatAsset,
    AdvocateProfile,
    CaseSummary,
    ChargeSheet,
    JudgeOutputFormatAsset,
    JudgeProfile,
)

DEFAULT_ASSET_DIR = Path(__file__).resolve().parents[1] / "assets" / "private"
T = TypeVar("T", bound=BaseModel)


class AssetConfigurationError(RuntimeError):
    pass


class CaseNotFoundError(AssetConfigurationError):
    pass


@dataclass(frozen=True)
class CaseAssets:
    charge_sheet: ChargeSheet
    advocates: list[AdvocateProfile]
    judges: list[JudgeProfile]
    advocate_format: AdvocateOutputFormatAsset
    judge_format: JudgeOutputFormatAsset


class AssetLoader:
    def __init__(self, asset_dir: Path | str | None = None) -> None:
        if asset_dir is None:
            configured = os.getenv("TRIBUNAL_ASSET_DIR")
            asset_dir = Path(configured) if configured else DEFAULT_ASSET_DIR
        self.asset_dir = Path(asset_dir)

    def load_case(self, case_id: str) -> CaseAssets:
        errors: list[str] = []
        case_dir = self.asset_dir / "cases" / case_id.lower()
        if not self.asset_dir.is_dir():
            raise AssetConfigurationError(
                f"Asset directory does not exist: {self.asset_dir}"
            )
        if not case_dir.is_dir():
            raise CaseNotFoundError(
                f"Case {case_id!r} not found under {self.asset_dir / 'cases'}"
            )

        charge_sheet = self._load_model(
            case_dir / "charge_sheet.json", ChargeSheet, errors
        )
        if charge_sheet is not None:
            if charge_sheet.case_id.casefold() != case_id.casefold():
                errors.append(
                    f"{case_dir / 'charge_sheet.json'}: case_id "
                    f"{charge_sheet.case_id!r} does not match requested case "
                    f"{case_id!r}"
                )

        advocates = self._load_profiles(
            self.asset_dir / "advocates" / case_id.lower(),
            AdvocateProfile,
            expected_count=4,
            errors=errors,
        )
        if len(advocates) == 4:
            sides = [profile.side for profile in advocates]
            if sides.count("defense") != 2 or sides.count("prosecution") != 2:
                errors.append(
                    "Advocates: expected exactly 2 defense and 2 prosecution "
                    f"profiles, found {sides.count('defense')} defense and "
                    f"{sides.count('prosecution')} prosecution"
                )
        for profile in advocates:
            if charge_sheet is not None and (
                profile.case_id.casefold() != charge_sheet.case_id.casefold()
            ):
                errors.append(
                    f"Advocate {profile.agent_id}: case_id {profile.case_id!r} "
                    f"does not match {charge_sheet.case_id!r}"
                )
        self._check_unique(advocates, "Advocate", errors)

        judges = self._load_profiles(
            self.asset_dir / "judges" / case_id.lower(),
            JudgeProfile,
            expected_count=3,
            errors=errors,
        )
        for profile in judges:
            if charge_sheet is not None and (
                profile.case_id.casefold() != charge_sheet.case_id.casefold()
            ):
                errors.append(
                    f"Judge {profile.agent_id}: case_id {profile.case_id!r} "
                    f"does not match {charge_sheet.case_id!r}"
                )
        self._check_unique(judges, "Judge", errors)

        advocate_format = self._load_model(
            self.asset_dir / "formats" / "advocate_output_format.json",
            AdvocateOutputFormatAsset,
            errors,
        )
        judge_format = self._load_model(
            self.asset_dir / "formats" / "judge_output_format.json",
            JudgeOutputFormatAsset,
            errors,
        )
        for label, document in [
            ("advocate_output_format", advocate_format),
            ("judge_output_format", judge_format),
        ]:
            if (
                document is not None
                and charge_sheet is not None
                and document.case_id.casefold() != charge_sheet.case_id.casefold()
            ):
                errors.append(
                    f"{label}: case_id {document.case_id!r} does not match "
                    f"{charge_sheet.case_id!r}"
                )

        if errors:
            raise AssetConfigurationError(
                "Invalid or incomplete asset configuration:\n - "
                + "\n - ".join(errors)
            )
        assert charge_sheet is not None
        assert advocate_format is not None
        assert judge_format is not None
        advocates.sort(key=lambda profile: (profile.side != "defense", profile.agent_id))
        judges.sort(key=lambda profile: profile.agent_id)
        return CaseAssets(
            charge_sheet=charge_sheet,
            advocates=advocates,
            judges=judges,
            advocate_format=advocate_format,
            judge_format=judge_format,
        )

    def list_cases(self) -> list[CaseSummary]:
        cases_dir = self.asset_dir / "cases"
        if not self.asset_dir.is_dir() or not cases_dir.is_dir():
            raise AssetConfigurationError(
                f"Asset cases directory does not exist: {cases_dir}"
            )
        summaries: list[CaseSummary] = []
        errors: list[str] = []
        for case_dir in sorted(path for path in cases_dir.iterdir() if path.is_dir()):
            if not (case_dir / "charge_sheet.json").is_file():
                errors.append(
                    f"Missing charge sheet for case directory {case_dir.name}"
                )
                continue
            charge_sheet = self._load_model(
                case_dir / "charge_sheet.json", ChargeSheet, errors
            )
            if charge_sheet is not None:
                summaries.append(
                    CaseSummary(
                        case_id=charge_sheet.case_id,
                        version=charge_sheet.version,
                        title=charge_sheet.title,
                    )
                )
        if errors:
            raise AssetConfigurationError(
                "Invalid or incomplete asset configuration:\n - "
                + "\n - ".join(errors)
            )
        return summaries

    def _load_model(
        self,
        path: Path,
        model: type[T],
        errors: list[str],
    ) -> T | None:
        if not path.is_file():
            errors.append(f"Missing asset file: {path}")
            return None
        try:
            return model.model_validate_json(path.read_text(encoding="utf-8"))
        except ValidationError as exc:
            errors.append(f"{path}: {exc}")
            return None
        except OSError as exc:
            errors.append(f"{path}: unable to read file: {exc}")
            return None

    def _load_profiles(
        self,
        directory: Path,
        model: type[T],
        expected_count: int,
        errors: list[str],
    ) -> list[T]:
        if not directory.is_dir():
            errors.append(f"Missing profile directory: {directory}")
            return []
        files = sorted(directory.glob("*.json"))
        if len(files) != expected_count:
            errors.append(
                f"{directory}: expected exactly {expected_count} profile files, "
                f"found {len(files)}"
            )
        profiles: list[T] = []
        for path in files:
            profile = self._load_model(path, model, errors)
            if profile is None:
                continue
            if getattr(profile, "agent_id", None) != path.stem:
                errors.append(
                    f"{path}: agent_id {getattr(profile, 'agent_id', None)!r} "
                    f"must match filename stem {path.stem!r}"
                )
            profiles.append(profile)
        return profiles

    @staticmethod
    def _check_unique(
        profiles: list,
        label: str,
        errors: list[str],
    ) -> None:
        ids = [profile.agent_id for profile in profiles]
        for duplicate in sorted({item for item in ids if ids.count(item) > 1}):
            errors.append(f"{label}: duplicate agent_id {duplicate!r}")
        names = [getattr(profile, "name", getattr(profile, "judge", "")) for profile in profiles]
        for duplicate in sorted({item for item in names if item and names.count(item) > 1}):
            errors.append(f"{label}: duplicate display name {duplicate!r}")
