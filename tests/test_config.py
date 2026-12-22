from __future__ import annotations

from pathlib import Path

import pytest

from app.config import ConfigError, load_config, load_llm_settings


def _clear_env(monkeypatch: pytest.MonkeyPatch, isolate: bool = False) -> None:
    for name in (
        "TRIBUNAL_LLM_MODE",
        "TRIBUNAL_ASSET_DIR",
        "TRIBUNAL_DB_PATH",
        "OPENROUTER_API_KEY",
        "OPENROUTER_MODEL",
        "OPENROUTER_BASE_URL",
        "TRIBUNAL_LLM_TIMEOUT",
        "TRIBUNAL_LLM_MAX_RETRIES",
        "TRIBUNAL_LLM_MAX_CONCURRENCY",
        "TRIBUNAL_LLM_BACKOFF_BASE_DELAY",
        "TRIBUNAL_LLM_BACKOFF_MULTIPLIER",
        "TRIBUNAL_LLM_TOTAL_TIME_BUDGET",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("TRIBUNAL_ENV_FILE", raising=False)
    if isolate:
        monkeypatch.setattr("app.config.env_file_path", lambda: None)


def test_defaults_without_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    _clear_env(monkeypatch, isolate=True)
    config = load_config()
    assert config.llm_mode == "mock"
    assert config.llm_settings.mode == "mock"
    assert config.llm_settings.api_key is None
    assert config.llm_settings.model is None
    assert config.llm_settings.timeout == 30.0
    assert config.llm_settings.max_retries == 2
    assert config.llm_settings.max_concurrency == 1
    assert config.llm_settings.total_time_budget == 300.0


def test_invalid_mode_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_env(monkeypatch)
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "carrier-pigeon")
    with pytest.raises(ConfigError):
        load_config()


def test_openrouter_mode_requires_key_and_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    _clear_env(monkeypatch, isolate=True)
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "openrouter")
    with pytest.raises(ConfigError):
        load_config()
    monkeypatch.setenv("OPENROUTER_API_KEY", "synthetic-key")
    with pytest.raises(ConfigError):
        load_config()


def test_env_file_is_loaded_and_explicit_env_wins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_env(monkeypatch, isolate=False)
    env_file = tmp_path / "synthetic.env"
    env_file.write_text(
        "TRIBUNAL_LLM_MODE=openrouter\n"
        "OPENROUTER_API_KEY=from-file-key\n"
        "OPENROUTER_MODEL=from-file-model\n"
        "TRIBUNAL_LLM_TIMEOUT=12.5\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("TRIBUNAL_ENV_FILE", str(env_file))
    config = load_config()
    assert config.llm_mode == "openrouter"
    assert config.llm_settings.api_key == "from-file-key"
    assert config.llm_settings.model == "from-file-model"
    assert config.llm_settings.timeout == 12.5

    monkeypatch.setenv("OPENROUTER_MODEL", "env-model-wins")
    config = load_config()
    assert config.llm_settings.model == "env-model-wins"


def test_base_url_must_be_http_url(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_env(monkeypatch)
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "key")
    monkeypatch.setenv("OPENROUTER_MODEL", "model")
    monkeypatch.setenv("OPENROUTER_BASE_URL", "ftp://openrouter.test")
    with pytest.raises(ConfigError):
        load_config()


def test_load_llm_settings_defaults() -> None:
    settings = load_llm_settings()
    assert settings.mode in {"mock", "openrouter"}
