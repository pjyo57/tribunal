from __future__ import annotations

import os
from pathlib import Path

import pytest

from app.config import (
    ConfigError,
    DEFAULT_OPENROUTER_BASE_URL,
    load_config,
    load_llm_settings,
    validate_openrouter_base_url,
)


def _clear_env(monkeypatch: pytest.MonkeyPatch, isolate: bool = False) -> None:
    for name in (
        "TRIBUNAL_LLM_MODE",
        "TRIBUNAL_ASSET_DIR",
        "TRIBUNAL_DB_PATH",
        "OPENROUTER_API_KEY",
        "OPENROUTER_MODEL",
        "OPENROUTER_BASE_URL",
        "TRIBUNAL_VERSION1_MODEL",
        "TRIBUNAL_LLM_TIMEOUT",
        "TRIBUNAL_LLM_MAX_RETRIES",
        "TRIBUNAL_LLM_MAX_CONCURRENCY",
        "TRIBUNAL_LLM_BACKOFF_BASE_DELAY",
        "TRIBUNAL_LLM_BACKOFF_MULTIPLIER",
        "TRIBUNAL_LLM_TOTAL_TIME_BUDGET",
        "TRIBUNAL_LLM_MAX_COMPLETION_TOKENS",
        "TRIBUNAL_LIVE_ACCESS_TOKEN",
        "TRIBUNAL_API_MAX_RUNS_PER_WINDOW",
        "TRIBUNAL_API_RATE_WINDOW_SECONDS",
        "TRIBUNAL_API_MAX_CONCURRENT_RUNS",
        "TRIBUNAL_API_MAX_QUEUED_RUNS",
    ):
        monkeypatch.delenv(name, raising=False)
    for name in list(os.environ):
        if name.startswith("TRIBUNAL_VERSION2_MODEL_"):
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
    assert config.llm_settings.max_completion_tokens == 8192
    assert config.live_access_token is None
    assert config.llm_settings.version1_model == "deepseek/deepseek-v4.1-flash"
    assert len(set((config.llm_settings.version2_models or {}).keys())) >= 7
    assert config.api_max_concurrent_deliberations == 1
    assert config.api_max_queued_deliberations == 0


def test_invalid_mode_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_env(monkeypatch)
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "carrier-pigeon")
    with pytest.raises(ConfigError):
        load_config()


def test_openrouter_mode_requires_key_model_and_access_token(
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
    monkeypatch.setenv("OPENROUTER_MODEL", "synthetic-model")
    with pytest.raises(ConfigError):
        load_config()
    monkeypatch.setenv("TRIBUNAL_LIVE_ACCESS_TOKEN", "synthetic-access-token")
    config = load_config()
    assert config.llm_mode == "openrouter"
    assert config.live_access_token == "synthetic-access-token"
    assert config.llm_settings.live_access_token == "synthetic-access-token"


def test_env_file_is_loaded_and_explicit_env_wins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_env(monkeypatch, isolate=False)
    env_file = tmp_path / "synthetic.env"
    env_file.write_text(
        "TRIBUNAL_LLM_MODE=openrouter\n"
        "OPENROUTER_API_KEY=from-file-key\n"
        "OPENROUTER_MODEL=from-file-model\n"
        "TRIBUNAL_LIVE_ACCESS_TOKEN=from-file-access-token\n"
        "TRIBUNAL_LLM_TIMEOUT=12.5\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("TRIBUNAL_ENV_FILE", str(env_file))
    config = load_config()
    assert config.llm_mode == "openrouter"
    assert config.live_access_token == "from-file-access-token"
    assert config.llm_settings.api_key == "from-file-key"
    assert config.llm_settings.model == "from-file-model"
    assert config.llm_settings.timeout == 12.5
    assert config.llm_settings.live_access_token == "from-file-access-token"

    monkeypatch.setenv("OPENROUTER_MODEL", "env-model-wins")
    config = load_config()
    assert config.llm_settings.model == "env-model-wins"

    monkeypatch.setenv("TRIBUNAL_LIVE_ACCESS_TOKEN", "env-access-token-wins")
    config = load_config()
    assert config.live_access_token == "env-access-token-wins"
    assert config.llm_settings.live_access_token == "env-access-token-wins"


def test_base_url_must_be_http_url(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_env(monkeypatch)
    monkeypatch.setenv("TRIBUNAL_LLM_MODE", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "key")
    monkeypatch.setenv("OPENROUTER_MODEL", "model")
    monkeypatch.setenv("TRIBUNAL_LIVE_ACCESS_TOKEN", "token")
    for bad in (
        "ftp://openrouter.test",
        "https://evil.test/api/v1",
        "http://openrouter.ai/api/v1",
        "https://user:pass@openrouter.ai/api/v1",
        "https://openrouter.ai/api/v1?x=1",
        "https://openrouter.ai/api/v1#frag",
        "https://openrouter.ai:8443/api/v1",
    ):
        monkeypatch.setenv("OPENROUTER_BASE_URL", bad)
        with pytest.raises(ConfigError):
            load_config()


def test_validate_openrouter_base_url_accepts_only_official_endpoint() -> None:
    assert (
        validate_openrouter_base_url(DEFAULT_OPENROUTER_BASE_URL)
        == DEFAULT_OPENROUTER_BASE_URL
    )
    assert (
        validate_openrouter_base_url("https://openrouter.ai/api/v1/")
        == DEFAULT_OPENROUTER_BASE_URL
    )
    for bad in (
        "https://openrouter.test/api/v1",
        "http://openrouter.ai/api/v1",
        "https://evil.test/api/v1",
        "https://openrouter.ai/api/v2",
        "https://openrouter.ai",
        "https://openrouter.ai/api/v1?x=1",
        "https://openrouter.ai/api/v1#x",
        "https://user:pass@openrouter.ai/api/v1",
        "",
    ):
        with pytest.raises(ConfigError):
            validate_openrouter_base_url(bad)


def test_load_llm_settings_defaults() -> None:
    settings = load_llm_settings()
    assert settings.mode in {"mock", "openrouter"}


def test_invalid_numeric_settings_are_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_env(monkeypatch)
    monkeypatch.setenv("TRIBUNAL_LLM_TIMEOUT", "nan")
    with pytest.raises(ConfigError):
        load_config()
    monkeypatch.setenv("TRIBUNAL_LLM_TIMEOUT", "inf")
    with pytest.raises(ConfigError):
        load_config()
    monkeypatch.setenv("TRIBUNAL_LLM_TIMEOUT", "-1")
    with pytest.raises(ConfigError):
        load_config()
    monkeypatch.setenv("TRIBUNAL_LLM_TIMEOUT", "abc")
    with pytest.raises(ConfigError):
        load_config()
    monkeypatch.setenv("TRIBUNAL_LLM_MAX_RETRIES", "-1")
    with pytest.raises(ConfigError):
        load_config()
    monkeypatch.setenv("TRIBUNAL_LLM_MAX_RETRIES", "1.5")
    with pytest.raises(ConfigError):
        load_config()
    monkeypatch.setenv("TRIBUNAL_LLM_MAX_CONCURRENCY", "0")
    with pytest.raises(ConfigError):
        load_config()
    monkeypatch.setenv("TRIBUNAL_LLM_MAX_COMPLETION_TOKENS", "0")
    with pytest.raises(ConfigError):
        load_config()
    monkeypatch.setenv("TRIBUNAL_LLM_MAX_COMPLETION_TOKENS", "-5")
    with pytest.raises(ConfigError):
        load_config()
    monkeypatch.setenv("TRIBUNAL_LLM_BACKOFF_MULTIPLIER", "0")
    with pytest.raises(ConfigError):
        load_config()


def test_valid_numeric_settings_are_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_env(monkeypatch, isolate=True)
    monkeypatch.setenv("TRIBUNAL_LLM_TIMEOUT", "0.5")
    monkeypatch.setenv("TRIBUNAL_LLM_MAX_RETRIES", "0")
    monkeypatch.setenv("TRIBUNAL_LLM_MAX_CONCURRENCY", "2")
    monkeypatch.setenv("TRIBUNAL_LLM_BACKOFF_BASE_DELAY", "0")
    monkeypatch.setenv("TRIBUNAL_LLM_BACKOFF_MULTIPLIER", "1.5")
    monkeypatch.setenv("TRIBUNAL_LLM_TOTAL_TIME_BUDGET", "10")
    monkeypatch.setenv("TRIBUNAL_LLM_MAX_COMPLETION_TOKENS", "1024")
    monkeypatch.setenv("TRIBUNAL_API_MAX_RUNS_PER_WINDOW", "2")
    monkeypatch.setenv("TRIBUNAL_API_RATE_WINDOW_SECONDS", "0.5")
    config = load_config()
    assert config.llm_settings.timeout == 0.5
    assert config.llm_settings.max_retries == 0
    assert config.llm_settings.max_concurrency == 2
    assert config.llm_settings.backoff_base_delay == 0.0
    assert config.llm_settings.backoff_multiplier == 1.5
    assert config.llm_settings.total_time_budget == 10.0
    assert config.llm_settings.max_completion_tokens == 1024
    assert config.api_max_runs_per_window == 2
    assert config.api_rate_window_seconds == 0.5


def test_openrouter_config_rejects_non_official_endpoint_values() -> None:
    from app.llm_client import OpenRouterConfig

    for bad in (
        "https://openrouter.test/api/v1",
        "http://openrouter.ai/api/v1",
        "https://evil.test/api/v1",
        "https://user:pass@openrouter.ai/api/v1",
        "https://openrouter.ai/api/v1?x=1",
        "https://openrouter.ai/api/v1#frag",
        "https://openrouter.ai:8443/api/v1",
        "https://openrouter.ai/api/v2",
    ):
        with pytest.raises(ConfigError):
            OpenRouterConfig(
                api_key="synthetic-key",
                model="synthetic/model",
                base_url=bad,
            )


def test_openrouter_config_accepts_official_endpoint() -> None:
    from app.llm_client import OpenRouterConfig

    config = OpenRouterConfig(
        api_key="synthetic-key",
        model="synthetic/model",
        base_url="https://openrouter.ai/api/v1",
    )
    assert config.base_url == "https://openrouter.ai/api/v1"
