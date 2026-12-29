from __future__ import annotations

import base64
import io
import stat
import warnings
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.asset_loader import AssetLoader
from app.config import load_config
from app.llm_client import MockLLMClient
from app.main import create_app
from app.provision_assets import (
    MAX_ARCHIVE_BYTES,
    MAX_ARCHIVE_ENTRIES,
    MAX_ENTRY_BYTES,
    MAX_SECRET_FILE_BYTES,
    MAX_TOTAL_UNCOMPRESSED_BYTES,
    AssetProvisioningError,
    provision_assets,
)
from conftest import CASE_ID, write_synthetic_assets

ROOT_DIR = Path(__file__).resolve().parents[1]


def _archive_files(root: Path) -> list[tuple[str, bytes]]:
    return [
        (path.relative_to(root).as_posix(), path.read_bytes())
        for path in sorted(root.rglob("*"))
        if path.is_file()
    ]


def _zip_bytes(
    entries: list[tuple[str, bytes]],
    *,
    compression: int = zipfile.ZIP_DEFLATED,
) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=compression) as archive:
        for name, data in entries:
            archive.writestr(name, data)
    return buffer.getvalue()


def _secret_from_entries(
    path: Path,
    entries: list[tuple[str, bytes]],
    *,
    wrap: bool = False,
) -> Path:
    encoded = base64.b64encode(_zip_bytes(entries)).decode("ascii")
    if wrap:
        encoded = "\n".join(
            encoded[index : index + 76] for index in range(0, len(encoded), 76)
        )
    path.write_text(encoded + "\n", encoding="ascii")
    return path


def _synthetic_entries(tmp_path: Path) -> list[tuple[str, bytes]]:
    source = tmp_path / "synthetic_source"
    write_synthetic_assets(source)
    return _archive_files(source)


def _replace_entry(
    entries: list[tuple[str, bytes]], name: str, data: bytes
) -> list[tuple[str, bytes]]:
    return [(entry_name, data if entry_name == name else value) for entry_name, value in entries]


def test_provision_assets_decodes_validates_and_installs(tmp_path: Path) -> None:
    entries = _synthetic_entries(tmp_path)
    secret = _secret_from_entries(tmp_path / "assets.zip.b64", entries, wrap=True)
    target = tmp_path / "runtime" / "assets" / "private"

    result = provision_assets(secret, target)

    assert result.case_ids == (CASE_ID,)
    assert result.file_count == len(entries)
    assert result.total_bytes == sum(len(data) for _, data in entries)
    assets = AssetLoader(target).load_case(CASE_ID)
    assert assets.charge_sheet.case_id == CASE_ID
    assert len(assets.advocates) == 4
    assert len(assets.judges) == 3
    assert (target / "cases" / CASE_ID.lower() / "charge_sheet.json").is_file()
    assert not list(target.parent.glob(".private.provision-*"))

    stale = target / "stale.txt"
    stale.write_text("stale", encoding="utf-8")
    provision_assets(secret, target)
    assert not stale.exists()


def test_provision_assets_replaces_existing_directory_safely(tmp_path: Path) -> None:
    entries = _synthetic_entries(tmp_path)
    secret = _secret_from_entries(tmp_path / "assets.zip.b64", entries)
    target = tmp_path / "assets"
    target.mkdir()
    (target / "old.json").write_text("{}", encoding="utf-8")

    provision_assets(secret, target)

    assert not (target / "old.json").exists()
    assert AssetLoader(target).list_cases()


@pytest.mark.parametrize(
    "malformed_secret",
    [
        b"",
        b"not-base64!!!",
        b"\xff\xfe\xfd",
    ],
)
def test_provision_assets_rejects_malformed_secret_file(
    tmp_path: Path, malformed_secret: bytes
) -> None:
    secret = tmp_path / "assets.zip.b64"
    secret.write_bytes(malformed_secret)
    target = tmp_path / "target"
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, target)
    assert not target.exists()


def test_provision_assets_rejects_missing_secret_file(tmp_path: Path) -> None:
    with pytest.raises(AssetProvisioningError):
        provision_assets(tmp_path / "missing.b64", tmp_path / "target")


def test_provision_assets_rejects_oversized_secret_and_archive(
    tmp_path: Path,
) -> None:
    secret = tmp_path / "oversized.b64"
    secret.write_bytes(b"a" * (MAX_SECRET_FILE_BYTES + 1))
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, tmp_path / "target1")

    secret.write_bytes(base64.b64encode(b"x" * (MAX_ARCHIVE_BYTES + 1)))
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, tmp_path / "target2")


def test_provision_assets_rejects_invalid_zip(tmp_path: Path) -> None:
    secret = tmp_path / "assets.b64"
    secret.write_text(base64.b64encode(b"not a zip archive").decode(), encoding="ascii")
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, tmp_path / "target")


@pytest.mark.parametrize(
    "unsafe_name",
    [
        "../outside.json",
        "/absolute.json",
        "cases/../outside.json",
        "cases//synth-case-001/charge_sheet.json",
        "cases\\synth-case-001\\charge_sheet.json",
        "./formats/advocate_output_format.json",
        "other/eviltree/charge_sheet.json",
        "cases/synth-case-001/extra.txt",
        "cases/synth-case-001/nested/charge_sheet.json",
        "advocates/synth-case-001/evil.json/extra",
        "formats/other.json",
    ],
)
def test_provision_assets_rejects_unsafe_or_unexpected_paths(
    tmp_path: Path, unsafe_name: str
) -> None:
    entries = _synthetic_entries(tmp_path)
    entries.append((unsafe_name, b"{}"))
    secret = _secret_from_entries(tmp_path / "assets.zip.b64", entries)
    target = tmp_path / "target"
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, target)
    assert not target.exists()


def _special_entry(name: str, data: bytes, mode: int) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        info = zipfile.ZipInfo(name)
        info.create_system = 3
        info.external_attr = (mode | 0o777) << 16
        archive.writestr(info, data)
    return buffer.getvalue()


def test_provision_assets_rejects_symlink_and_unsupported_entry_types(
    tmp_path: Path,
) -> None:
    entries = _synthetic_entries(tmp_path)
    base_zip = _zip_bytes(entries)
    symlink_zip = _special_entry(
        "formats/advocate_output_format.json", b"target", stat.S_IFLNK
    )
    secret = tmp_path / "symlink.b64"
    secret.write_text(base64.b64encode(symlink_zip).decode(), encoding="ascii")
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, tmp_path / "target-symlink")

    device_zip = _special_entry(
        "formats/advocate_output_format.json", b"{}", stat.S_IFBLK
    )
    secret.write_text(base64.b64encode(device_zip).decode(), encoding="ascii")
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, tmp_path / "target-device")

    assert base_zip


def test_provision_assets_rejects_encrypted_entries(tmp_path: Path) -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        info = zipfile.ZipInfo("formats/advocate_output_format.json")
        info.flag_bits = 0x1
        archive.writestr(info, b"{}")
    secret = tmp_path / "encrypted.b64"
    secret.write_text(
        base64.b64encode(buffer.getvalue()).decode(), encoding="ascii"
    )
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, tmp_path / "target")


def test_provision_assets_rejects_duplicate_entries(tmp_path: Path) -> None:
    entries = _synthetic_entries(tmp_path)
    entries.append(("formats/advocate_output_format.json", b"{}"))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        secret = _secret_from_entries(tmp_path / "assets.zip.b64", entries)
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, tmp_path / "target")


def test_provision_assets_rejects_entry_and_total_size_limits(
    tmp_path: Path,
) -> None:
    entries = _synthetic_entries(tmp_path)
    oversized = _replace_entry(
        entries,
        "formats/advocate_output_format.json",
        b"x" * (MAX_ENTRY_BYTES + 1),
    )
    secret = _secret_from_entries(tmp_path / "entry.b64", oversized)
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, tmp_path / "target-entry")

    total_entries = list(entries)
    padding = b" " * (MAX_TOTAL_UNCOMPRESSED_BYTES // 4)
    for name in (
        "cases/synth-case-001/charge_sheet.json",
        "advocates/synth-case-001/advocate_def_one.json",
        "formats/advocate_output_format.json",
        "formats/judge_output_format.json",
    ):
        total_entries = _replace_entry(total_entries, name, padding)
    secret = _secret_from_entries(tmp_path / "total.b64", total_entries)
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, tmp_path / "target-total")


def test_provision_assets_rejects_too_many_entries(tmp_path: Path) -> None:
    entries = _synthetic_entries(tmp_path)
    entries.extend(
        (f"formats/unused_{index}.json", b"{}")
        for index in range(MAX_ARCHIVE_ENTRIES)
    )
    secret = _secret_from_entries(tmp_path / "many.b64", entries)
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, tmp_path / "target")


@pytest.mark.parametrize(
    "missing_name",
    [
        "formats/advocate_output_format.json",
        "formats/judge_output_format.json",
        "cases/synth-case-001/charge_sheet.json",
        "advocates/synth-case-001/advocate_def_one.json",
        "judges/synth-case-001/judge_a.json",
    ],
)
def test_provision_assets_rejects_missing_required_assets(
    tmp_path: Path, missing_name: str
) -> None:
    entries = [
        (name, data)
        for name, data in _synthetic_entries(tmp_path)
        if name != missing_name
    ]
    secret = _secret_from_entries(tmp_path / "missing.b64", entries)
    target = tmp_path / "target"
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, target)
    assert not target.exists()


def test_provision_assets_rejects_invalid_json_and_schema(tmp_path: Path) -> None:
    entries = _synthetic_entries(tmp_path)
    invalid_json = _replace_entry(
        entries, "formats/judge_output_format.json", b"{not json"
    )
    secret = _secret_from_entries(tmp_path / "invalid-json.b64", invalid_json)
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, tmp_path / "target-json")

    invalid_schema = _replace_entry(
        entries, "cases/synth-case-001/charge_sheet.json", b"{}"
    )
    secret = _secret_from_entries(tmp_path / "invalid-schema.b64", invalid_schema)
    target = tmp_path / "target-schema"
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, target)
    assert not target.exists()


def test_provision_assets_leaves_existing_target_untouched_on_failure(
    tmp_path: Path,
) -> None:
    entries = _synthetic_entries(tmp_path)
    invalid = _replace_entry(
        entries, "cases/synth-case-001/charge_sheet.json", b"{}"
    )
    secret = _secret_from_entries(tmp_path / "invalid.b64", invalid)
    target = tmp_path / "private"
    target.mkdir()
    marker = target / "marker.json"
    marker.write_text("{}", encoding="utf-8")

    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, target)

    assert marker.read_text(encoding="utf-8") == "{}"
    assert list(target.iterdir()) == [marker]
    assert not list(target.parent.glob(".private.provision-*"))


def test_provision_assets_rejects_unsafe_target(tmp_path: Path) -> None:
    entries = _synthetic_entries(tmp_path)
    secret = _secret_from_entries(tmp_path / "assets.b64", entries)
    target_file = tmp_path / "private"
    target_file.write_text("not a directory", encoding="utf-8")
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, target_file)

    real_dir = tmp_path / "real"
    real_dir.mkdir()
    symlink_target = tmp_path / "linked"
    symlink_target.symlink_to(real_dir, target_is_directory=True)
    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, symlink_target)


def test_config_resolves_archive_file_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "mock")
    monkeypatch.setenv("TRIBUNAL_ASSET_ARCHIVE_FILE", "secrets/assets.zip.b64")
    config = load_config()
    assert config.asset_archive_file == tmp_path / "secrets" / "assets.zip.b64"


def test_create_app_provisions_assets_at_startup_without_core_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entries = _synthetic_entries(tmp_path)
    secret = _secret_from_entries(tmp_path / "assets.zip.b64", entries)
    target = tmp_path / "provisioned_assets"
    db_path = tmp_path / "deployment.db"
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "mock")
    monkeypatch.setenv("TRIBUNAL_ASSET_DIR", str(target))
    monkeypatch.setenv("TRIBUNAL_ASSET_ARCHIVE_FILE", str(secret))
    monkeypatch.setenv("TRIBUNAL_DB_PATH", str(db_path))
    assert not target.exists()

    app = create_app(llm_client=MockLLMClient())

    assert target.is_dir()
    assert db_path.is_file()
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok", "execution_mode": "mock"}
        cases = client.get("/api/cases")
        assert cases.status_code == 200
        assert [item["case_id"] for item in cases.json()] == [CASE_ID]
        config = client.get("/api/tribunal-config")
        assert config.status_code == 200
        assert {item["version"] for item in config.json()["versions"]} == {
            "version_1",
            "version_2",
        }
        run = client.post("/api/runs", json={"case_id": CASE_ID})
        assert run.status_code == 201
        assert run.json()["status"] == "completed"


def test_explicit_asset_dir_skips_archive_provisioning(
    tmp_path: Path,
    synthetic_asset_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "mock")
    monkeypatch.setenv(
        "TRIBUNAL_ASSET_ARCHIVE_FILE", str(tmp_path / "never-read.b64")
    )
    app = create_app(
        asset_dir=synthetic_asset_dir,
        db_path=tmp_path / "explicit.db",
        llm_client=MockLLMClient(),
    )
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200


def test_provisioning_failure_prevents_app_startup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "mock")
    monkeypatch.setenv("TRIBUNAL_ASSET_DIR", str(tmp_path / "assets"))
    monkeypatch.setenv(
        "TRIBUNAL_ASSET_ARCHIVE_FILE", str(tmp_path / "missing-secret.b64")
    )
    monkeypatch.setenv("TRIBUNAL_DB_PATH", str(tmp_path / "failure.db"))
    with pytest.raises(AssetProvisioningError):
        create_app(llm_client=MockLLMClient())


def test_render_configuration_uses_secure_free_single_worker_setup() -> None:
    render_config = (ROOT_DIR / "render.yaml").read_text(encoding="utf-8")
    assert "type: web" in render_config
    assert "runtime: python" in render_config
    assert "plan: free" in render_config
    assert "pip install -r requirements.txt" in render_config
    assert "--host 0.0.0.0" in render_config
    assert "--port $PORT" in render_config
    assert "--workers 1" in render_config
    assert "healthCheckPath: /health" in render_config
    assert "TRIBUNAL_ASSET_ARCHIVE_FILE" in render_config
    assert "/etc/secrets/tribunal-assets.zip.b64" in render_config
    assert "OPENROUTER_API_KEY" in render_config
    assert "TRIBUNAL_LIVE_ACCESS_TOKEN" in render_config
    assert render_config.count("sync: false") >= 2
    assert "sk-" not in render_config


def test_gitignore_excludes_deployment_secrets_assets_and_databases() -> None:
    gitignore = (ROOT_DIR / ".gitignore").read_text(encoding="utf-8")
    for pattern in (
        ".env",
        "assets/private/",
        "assets/source/",
        "*.db",
        "*.zip",
        "*.b64",
    ):
        assert pattern in gitignore
