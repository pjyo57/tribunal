from __future__ import annotations

import base64
import binascii
import json
import os
import re
import shutil
import stat
import tempfile
import uuid
import zipfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from app.asset_loader import AssetConfigurationError, AssetLoader, CASE_ID_PATTERN

MAX_SECRET_FILE_BYTES = 5_000_000
MAX_ARCHIVE_BYTES = 3_000_000
MAX_ARCHIVE_ENTRIES = 100
MAX_ENTRY_BYTES = 500_000
MAX_TOTAL_UNCOMPRESSED_BYTES = 2_000_000

_ALLOWED_TOP_LEVEL = ("cases", "advocates", "judges", "formats")
_PROFILE_FILENAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.json$")
_REQUIRED_FORMATS = frozenset(
    {
        "formats/advocate_output_format.json",
        "formats/judge_output_format.json",
    }
)
_ALLOWED_COMPRESSION = (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)


class AssetProvisioningError(AssetConfigurationError):
    """Raised when private asset provisioning cannot be completed safely."""


@dataclass(frozen=True)
class ProvisioningResult:
    target_dir: Path
    case_ids: tuple[str, ...]
    file_count: int
    total_bytes: int


def _fail(message: str) -> AssetProvisioningError:
    return AssetProvisioningError(message)


def _validate_parts(name: str, *, is_directory: bool) -> tuple[str, ...]:
    if not isinstance(name, str) or not name:
        raise _fail("Private asset archive contains an invalid entry name.")
    if name.startswith("/") or "\\" in name or "\x00" in name:
        raise _fail("Private asset archive contains an unsafe path entry.")
    if any(ord(character) < 32 or ord(character) == 127 for character in name):
        raise _fail("Private asset archive contains an unsafe path entry.")
    if is_directory:
        if not name.endswith("/"):
            raise _fail("Private asset archive contains an invalid directory entry.")
        stripped = name[:-1]
        if not stripped:
            raise _fail("Private asset archive contains an unsafe path entry.")
        parts = tuple(stripped.split("/"))
    else:
        if name.endswith("/"):
            raise _fail("Private asset archive contains an invalid file entry.")
        parts = tuple(name.split("/"))
    if any(
        not part
        or part in (".", "..")
        or part != part.strip()
        or ":" in part
        for part in parts
    ):
        raise _fail("Private asset archive contains an unsafe path entry.")
    return parts


def _validate_directory(name: str) -> None:
    parts = _validate_parts(name, is_directory=True)
    top = parts[0]
    if top not in _ALLOWED_TOP_LEVEL:
        raise _fail("Private asset archive contains an unexpected asset path.")
    if top == "formats":
        if len(parts) != 1:
            raise _fail("Private asset archive contains an unexpected asset path.")
        return
    if len(parts) == 1:
        return
    if len(parts) != 2 or not CASE_ID_PATTERN.fullmatch(parts[1]):
        raise _fail("Private asset archive contains an unexpected asset path.")


def _validate_file(name: str) -> tuple[str, ...]:
    parts = _validate_parts(name, is_directory=False)
    top = parts[0]
    if top not in _ALLOWED_TOP_LEVEL:
        raise _fail("Private asset archive contains an unexpected asset path.")
    if top == "formats":
        if len(parts) != 2 or name not in _REQUIRED_FORMATS:
            raise _fail("Private asset archive contains an unexpected asset path.")
        return parts
    if len(parts) != 3 or not CASE_ID_PATTERN.fullmatch(parts[1]):
        raise _fail("Private asset archive contains an unexpected asset path.")
    filename = parts[2]
    if top == "cases":
        if filename != "charge_sheet.json":
            raise _fail("Private asset archive contains an unexpected asset path.")
        return parts
    if not _PROFILE_FILENAME_PATTERN.fullmatch(filename):
        raise _fail("Private asset archive contains an unexpected asset path.")
    return parts


def _decode_secret_archive(secret_file: Path) -> bytes:
    if not secret_file.exists() or not secret_file.is_file():
        raise _fail("Private asset archive secret file is missing or unreadable.")
    try:
        with secret_file.open("rb") as handle:
            raw = handle.read(MAX_SECRET_FILE_BYTES + 1)
    except OSError:
        raise _fail(
            "Private asset archive secret file is missing or unreadable."
        ) from None
    if len(raw) > MAX_SECRET_FILE_BYTES:
        raise _fail("Private asset archive secret file exceeds the size limit.")
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        raise _fail(
            "Private asset archive secret file must contain base64 text."
        ) from None
    compact = "".join(text.split())
    if not compact:
        raise _fail("Private asset archive secret file is empty.")
    max_base64_length = ((MAX_ARCHIVE_BYTES + 2) // 3) * 4
    if len(compact) > max_base64_length:
        raise _fail("Private asset archive exceeds the size limit.")
    try:
        archive_bytes = base64.b64decode(compact, validate=True)
    except (binascii.Error, ValueError):
        raise _fail(
            "Private asset archive secret file does not contain valid base64."
        ) from None
    if not archive_bytes:
        raise _fail("Private asset archive is empty.")
    if len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise _fail("Private asset archive exceeds the size limit.")
    return archive_bytes


def _inspect_archive(archive_bytes: bytes) -> dict[str, bytes]:
    try:
        archive = zipfile.ZipFile(BytesIO(archive_bytes))
    except (zipfile.BadZipFile, OSError, ValueError):
        raise _fail("Private asset secret does not contain a valid ZIP archive.") from None

    files: dict[str, bytes] = {}
    seen_names: set[str] = set()
    total_uncompressed = 0
    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_ARCHIVE_ENTRIES:
            raise _fail("Private asset archive contains too many entries.")
        for info in infos:
            if info.flag_bits & 0x1:
                raise _fail("Private asset archive contains an encrypted entry.")
            if info.compress_type not in _ALLOWED_COMPRESSION:
                raise _fail(
                    "Private asset archive uses an unsupported compression method."
                )
            is_directory = info.is_dir()
            file_type = stat.S_IFMT(info.external_attr >> 16)
            if is_directory:
                if file_type not in (0, stat.S_IFDIR):
                    raise _fail(
                        "Private asset archive contains an unsafe entry type."
                    )
                _validate_directory(info.filename)
                continue
            if file_type not in (0, stat.S_IFREG):
                raise _fail("Private asset archive contains an unsafe entry type.")
            _validate_file(info.filename)
            if info.filename in seen_names:
                raise _fail("Private asset archive contains duplicate entries.")
            seen_names.add(info.filename)
            if info.file_size < 0 or info.file_size > MAX_ENTRY_BYTES:
                raise _fail("Private asset archive entry exceeds the size limit.")
            if total_uncompressed + info.file_size > MAX_TOTAL_UNCOMPRESSED_BYTES:
                raise _fail("Private asset archive exceeds the total size limit.")
            try:
                with archive.open(info, "r") as handle:
                    data = handle.read(MAX_ENTRY_BYTES + 1)
            except (zipfile.BadZipFile, RuntimeError, OSError):
                raise _fail("Private asset archive entry could not be read safely.") from None
            if len(data) > MAX_ENTRY_BYTES:
                raise _fail("Private asset archive entry exceeds the size limit.")
            total_uncompressed += len(data)
            if total_uncompressed > MAX_TOTAL_UNCOMPRESSED_BYTES:
                raise _fail("Private asset archive exceeds the total size limit.")
            try:
                json.loads(data.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise _fail(
                    "Private asset archive contains an invalid JSON file."
                ) from None
            files[info.filename] = data

    if not files:
        raise _fail("Private asset archive contains no private asset files.")
    _validate_required_layout(files)
    return files


def _validate_required_layout(files: dict[str, bytes]) -> None:
    if not _REQUIRED_FORMATS.issubset(files):
        raise _fail("Private asset archive is missing required format assets.")
    cases: set[str] = set()
    advocate_counts: dict[str, int] = {}
    judge_counts: dict[str, int] = {}
    for name in files:
        parts = name.split("/")
        if parts[0] == "cases":
            cases.add(parts[1])
        elif parts[0] == "advocates":
            advocate_counts[parts[1]] = advocate_counts.get(parts[1], 0) + 1
        elif parts[0] == "judges":
            judge_counts[parts[1]] = judge_counts.get(parts[1], 0) + 1
    if not cases:
        raise _fail("Private asset archive is missing a case charge sheet.")
    if set(advocate_counts) - cases or set(judge_counts) - cases:
        raise _fail("Private asset archive contains profiles for an unknown case.")
    for case_id in cases:
        if advocate_counts.get(case_id, 0) != 4:
            raise _fail("Private asset archive must contain exactly four advocates.")
        if judge_counts.get(case_id, 0) != 3:
            raise _fail("Private asset archive must contain exactly three judges.")


def _write_staging(files: dict[str, bytes], staging: Path) -> None:
    staging_resolved = staging.resolve()
    for name, data in sorted(files.items()):
        destination = staging.joinpath(*name.split("/"))
        if not destination.resolve().is_relative_to(staging_resolved):
            raise _fail("Private asset archive contains an unsafe path entry.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as handle:
            handle.write(data)


def provision_assets(
    secret_file: Path | str,
    target_dir: Path | str,
) -> ProvisioningResult:
    """Decode, validate and install private JSON assets from a base64 ZIP."""
    secret_path = Path(secret_file)
    target = Path(target_dir)
    archive_bytes = _decode_secret_archive(secret_path)
    files = _inspect_archive(archive_bytes)

    if target.exists() and (target.is_symlink() or not target.is_dir()):
        raise _fail("Asset provisioning target is not a safe directory.")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.parent.is_dir():
        raise _fail("Asset provisioning target parent is not a directory.")

    staging = Path(
        tempfile.mkdtemp(prefix=f".{target.name}.provision-", dir=target.parent)
    )
    backup: Path | None = None
    installed = False
    try:
        _write_staging(files, staging)
        loader = AssetLoader(staging)
        try:
            summaries = loader.list_cases()
            if not summaries:
                raise _fail("Private asset archive contains no valid cases.")
            for summary in summaries:
                loader.load_case(summary.case_id)
        except AssetProvisioningError:
            raise
        except AssetConfigurationError:
            raise _fail(
                "Private asset archive failed private asset validation."
            ) from None

        if target.exists():
            backup = target.parent / f".{target.name}.backup-{uuid.uuid4().hex}"
            try:
                os.rename(target, backup)
            except OSError:
                backup = None
                raise _fail(
                    "Private asset provisioning could not replace existing assets."
                ) from None
        try:
            os.rename(staging, target)
        except OSError:
            if backup is not None and backup.exists() and not target.exists():
                try:
                    os.rename(backup, target)
                except OSError:
                    raise _fail(
                        "Private asset provisioning failed and previous assets "
                        "could not be restored."
                    ) from None
                backup = None
            raise _fail("Private asset provisioning could not install assets.") from None
        installed = True

        result = ProvisioningResult(
            target_dir=target,
            case_ids=tuple(summary.case_id for summary in summaries),
            file_count=len(files),
            total_bytes=sum(len(data) for data in files.values()),
        )
        return result
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        if installed and backup is not None and backup.exists():
            shutil.rmtree(backup, ignore_errors=True)


def provision_assets_if_configured(
    secret_file: Path | str | None,
    target_dir: Path | str,
) -> ProvisioningResult | None:
    if secret_file is None:
        return None
    return provision_assets(secret_file, target_dir)
