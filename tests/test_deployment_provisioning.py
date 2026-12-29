from __future__ import annotations

import base64
import io
import os
import stat
import warnings
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app.provision_assets as provision_assets_module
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


def _parse_render_env(render_config: str) -> dict[str, dict[str, str]]:
    entries: dict[str, dict[str, str]] = {}
    current: str | None = None
    for raw_line in render_config.splitlines():
        line = raw_line.strip()
        if line.startswith("- key:"):
            current = line.partition(":")[2].strip()
            entries[current] = {}
        elif current and line.startswith("value:"):
            value = line.partition(":")[2].strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            entries[current]["value"] = value
        elif current and line.startswith("sync:"):
            entries[current]["sync"] = line.partition(":")[2].strip()
    return entries


VERIFIED_RENDER_VALUES = {
    "TRIBUNAL_VERSION1_MODEL": "deepseek/deepseek-v4.1-flash",
    "TRIBUNAL_VERSION2_MODEL_JON_SNOW": "deepseek/deepseek-v4.1-flash",
    "TRIBUNAL_VERSION2_MODEL_TYRION_LANNISTER": "qwen/qwen3.7-flash",
    "TRIBUNAL_VERSION2_MODEL_DAENERYS_TARGARYEN": "google/gemma-4-31b-it",
    "TRIBUNAL_VERSION2_MODEL_GREY_WORM": "nvidia/nemotron-3.5-lightning",
    "TRIBUNAL_VERSION2_MODEL_JUDGE_A": "openai/gpt-oss-20b",
    "TRIBUNAL_VERSION2_MODEL_JUDGE_B": "mistralai/mistral-small-3.2-24b-instruct",
    "TRIBUNAL_VERSION2_MODEL_JUDGE_C": "z-ai/glm-5.3-flash",
    "TRIBUNAL_LLM_TIMEOUT": "180",
    "TRIBUNAL_LLM_MAX_RETRIES": "1",
    "TRIBUNAL_LLM_MAX_CONCURRENCY": "1",
    "TRIBUNAL_LLM_TOTAL_TIME_BUDGET": "900",
    "TRIBUNAL_LLM_MAX_COMPLETION_TOKENS": "8192",
    "TRIBUNAL_API_MAX_CONCURRENT_RUNS": "1",
    "TRIBUNAL_API_MAX_QUEUED_RUNS": "0",
}


VERIFIED_RENDER_V2_MODELS = {
    "jon_snow": "deepseek/deepseek-v4.1-flash",
    "tyrion_lannister": "qwen/qwen3.7-flash",
    "daenerys_targaryen": "google/gemma-4-31b-it",
    "grey_worm": "nvidia/nemotron-3.5-lightning",
    "judge_a": "openai/gpt-oss-20b",
    "judge_b": "mistralai/mistral-small-3.2-24b-instruct",
    "judge_c": "z-ai/glm-5.3-flash",
}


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


def test_provision_assets_restores_previous_target_on_install_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entries = _synthetic_entries(tmp_path)
    secret = _secret_from_entries(tmp_path / "assets.zip.b64", entries)
    target = tmp_path / "private"
    target.mkdir()
    marker = target / "marker.json"
    marker.write_text("{}", encoding="utf-8")
    real_rename = os.rename

    def failing_rename(source: object, destination: object) -> None:
        if Path(source).name.startswith(".private.provision-"):
            raise OSError("simulated install failure")
        real_rename(source, destination)

    monkeypatch.setattr(provision_assets_module.os, "rename", failing_rename)

    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, target)

    assert marker.read_text(encoding="utf-8") == "{}"
    assert list(target.iterdir()) == [marker]
    assert not list(tmp_path.glob(".private.backup-*"))
    assert not list(tmp_path.glob(".private.provision-*"))


def test_provision_assets_preserves_backup_when_restore_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entries = _synthetic_entries(tmp_path)
    secret = _secret_from_entries(tmp_path / "assets.zip.b64", entries)
    target = tmp_path / "private"
    target.mkdir()
    marker = target / "marker.json"
    marker.write_text("{}", encoding="utf-8")
    real_rename = os.rename

    def failing_rename(source: object, destination: object) -> None:
        name = Path(source).name
        if name.startswith(".private.provision-"):
            raise OSError("simulated install failure")
        if name.startswith(".private.backup-"):
            raise OSError("simulated restore failure")
        real_rename(source, destination)

    monkeypatch.setattr(provision_assets_module.os, "rename", failing_rename)

    with pytest.raises(AssetProvisioningError, match="could not be restored"):
        provision_assets(secret, target)

    backups = list(tmp_path.glob(".private.backup-*"))
    assert len(backups) == 1
    assert (backups[0] / "marker.json").read_text(encoding="utf-8") == "{}"
    assert not target.exists()
    assert not list(tmp_path.glob(".private.provision-*"))


def test_provision_assets_preserves_target_when_backup_move_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entries = _synthetic_entries(tmp_path)
    secret = _secret_from_entries(tmp_path / "assets.zip.b64", entries)
    target = tmp_path / "private"
    target.mkdir()
    marker = target / "marker.json"
    marker.write_text("{}", encoding="utf-8")
    real_rename = os.rename

    def failing_rename(source: object, destination: object) -> None:
        if Path(source) == target:
            raise OSError("simulated backup failure")
        real_rename(source, destination)

    monkeypatch.setattr(provision_assets_module.os, "rename", failing_rename)

    with pytest.raises(AssetProvisioningError):
        provision_assets(secret, target)

    assert marker.read_text(encoding="utf-8") == "{}"
    assert list(target.iterdir()) == [marker]
    assert not list(tmp_path.glob(".private.backup-*"))
    assert not list(tmp_path.glob(".private.provision-*"))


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
    env = _parse_render_env(render_config)
    assert env["OPENROUTER_API_KEY"] == {"sync": "false"}
    assert env["TRIBUNAL_LIVE_ACCESS_TOKEN"] == {"sync": "false"}
    assert "sk-" not in render_config


def test_render_configuration_preserves_verified_live_settings() -> None:
    render_config = (ROOT_DIR / "render.yaml").read_text(encoding="utf-8")
    env = _parse_render_env(render_config)

    for key, expected_value in VERIFIED_RENDER_VALUES.items():
        assert env[key].get("value") == expected_value
        assert "sync" not in env[key]

    assert "OPENROUTER_API_KEY" not in VERIFIED_RENDER_VALUES
    assert "TRIBUNAL_LIVE_ACCESS_TOKEN" not in VERIFIED_RENDER_VALUES
    assert "value" not in env["OPENROUTER_API_KEY"]
    assert "value" not in env["TRIBUNAL_LIVE_ACCESS_TOKEN"]


def test_render_configuration_loads_verified_models_and_limits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    render_config = (ROOT_DIR / "render.yaml").read_text(encoding="utf-8")
    env = _parse_render_env(render_config)

    for key, entry in env.items():
        if "value" in entry:
            monkeypatch.setenv(key, entry["value"])
        elif key in ("OPENROUTER_API_KEY", "TRIBUNAL_LIVE_ACCESS_TOKEN"):
            monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "mock")
    monkeypatch.setenv("TRIBUNAL_DB_PATH", str(tmp_path / "render.db"))
    monkeypatch.setenv("TRIBUNAL_ASSET_DIR", str(tmp_path / "assets"))

    config = load_config()

    assert config.llm_settings.version1_model == (
        VERIFIED_RENDER_VALUES["TRIBUNAL_VERSION1_MODEL"]
    )
    assert config.llm_settings.version2_models == VERIFIED_RENDER_V2_MODELS
    assert config.llm_settings.timeout == 180.0
    assert config.llm_settings.max_retries == 1
    assert config.llm_settings.max_concurrency == 1
    assert config.llm_settings.total_time_budget == 900.0
    assert config.llm_settings.max_completion_tokens == 8192
    assert config.api_max_concurrent_deliberations == 1
    assert config.api_max_queued_deliberations == 0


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
