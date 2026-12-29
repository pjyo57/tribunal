from __future__ import annotations

import math
import os
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


SUPPORTED_LLM_MODES = ("mock", "openrouter")

DEFAULT_ASSET_DIR = "assets/private"
DEFAULT_DB_PATH = "data/tribunal.db"
DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

DEFAULT_TIMEOUT = 30.0
DEFAULT_MAX_RETRIES = 2
DEFAULT_MAX_CONCURRENCY = 1
DEFAULT_BACKOFF_BASE_DELAY = 0.5
DEFAULT_BACKOFF_MULTIPLIER = 2.0
DEFAULT_TOTAL_TIME_BUDGET = 300.0
DEFAULT_MAX_COMPLETION_TOKENS = 8192
DEFAULT_API_MAX_RUNS_PER_WINDOW = 1
DEFAULT_API_RATE_WINDOW_SECONDS = 1.0


class ConfigError(RuntimeError):
    """Raised for invalid or incomplete configuration."""


@dataclass(frozen=True)
class LLMSettings:
    mode: str
    api_key: str | None
    model: str | None
    base_url: str
    timeout: float
    max_retries: int
    max_concurrency: int
    backoff_base_delay: float
    backoff_multiplier: float
    total_time_budget: float
    max_completion_tokens: int = DEFAULT_MAX_COMPLETION_TOKENS
    live_access_token: str | None = None


@dataclass(frozen=True)
class AppConfig:
    asset_dir: Path
    db_path: Path
    llm_mode: str
    llm_settings: LLMSettings
    live_access_token: str | None = None
    api_max_runs_per_window: int = DEFAULT_API_MAX_RUNS_PER_WINDOW
    api_rate_window_seconds: float = DEFAULT_API_RATE_WINDOW_SECONDS


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8")
    except (FileNotFoundError, IsADirectoryError, NotADirectoryError, OSError):
        return {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def env_file_path() -> Path | None:
    override = os.getenv("TRIBUNAL_ENV_FILE")
    candidates: list[Path] = []
    if override:
        candidates.append(Path(override))
    candidates.append(Path(".env"))
    root = Path(__file__).resolve().parents[1]
    candidates.append(root / ".env")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def load_env_values() -> dict[str, str]:
    merged: dict[str, str] = {}
    path = env_file_path()
    if path is not None:
        merged.update(_parse_env_file(path))
    for key, value in os.environ.items():
        if key == "TRIBUNAL_ENV_FILE":
            continue
        merged[key] = value
    return merged


def _env_value(env: dict[str, str], name: str, default: str | None = None) -> str | None:
    value = env.get(name)
    if value is None or value == "":
        return default
    return value


def _parse_float(env: dict[str, str], name: str, default: float, minimum: float) -> float:
    raw = _env_value(env, name)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a finite number") from None
    if not math.isfinite(value) or value < minimum:
        raise ConfigError(f"{name} must be a finite number >= {minimum}")
    return value


def _parse_int(env: dict[str, str], name: str, default: int, minimum: int) -> int:
    raw = _env_value(env, name)
    if raw is None:
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        raise ConfigError(f"{name} must be an integer") from None
    if value < minimum:
        raise ConfigError(f"{name} must be an integer >= {minimum}")
    return value


def validate_openrouter_base_url(base_url: str) -> str:
    """Validate that a base URL is the official OpenRouter HTTPS endpoint.

    Arbitrary hosts, insecure HTTP, credentials in URLs, explicit ports,
    query strings and fragments are rejected. Invalid configuration
    values are never echoed in the error message.
    """
    if not isinstance(base_url, str) or not base_url.strip():
        raise ConfigError(
            "OPENROUTER_BASE_URL must be the official endpoint "
            "https://openrouter.ai/api/v1"
        )
    parsed = urlparse(base_url.strip())
    if (
        parsed.scheme != "https"
        or parsed.hostname != "openrouter.ai"
        or parsed.port is not None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("/api/v1", "/api/v1/")
    ):
        raise ConfigError(
            "OPENROUTER_BASE_URL must be the official endpoint "
            "https://openrouter.ai/api/v1"
        )
    return DEFAULT_OPENROUTER_BASE_URL


def _resolve_mode(env: dict[str, str]) -> str:
    mode = _env_value(env, "TRIBUNAL_LLM_MODE", "mock") or "mock"
    mode = mode.strip().lower()
    if mode not in SUPPORTED_LLM_MODES:
        raise ConfigError(
            "Unsupported TRIBUNAL_LLM_MODE; supported modes: "
            + ", ".join(SUPPORTED_LLM_MODES)
        )
    return mode


def load_llm_settings() -> LLMSettings:
    env = load_env_values()
    mode = _resolve_mode(env)
    api_key = _env_value(env, "OPENROUTER_API_KEY")
    model = _env_value(env, "OPENROUTER_MODEL")
    base_url = _env_value(env, "OPENROUTER_BASE_URL", DEFAULT_OPENROUTER_BASE_URL)
    # Every construction path is validated: explicit live mode can never
    # bypass endpoint validation, and mock mode also rejects a bad URL.
    validate_openrouter_base_url(base_url)
    if mode == "openrouter":
        if not api_key:
            raise ConfigError(
                "OpenRouter mode requires OPENROUTER_API_KEY; "
                "live mode never falls back to mock mode."
            )
        if not model:
            raise ConfigError(
                "OpenRouter mode requires OPENROUTER_MODEL; "
                "live mode never falls back to mock mode."
            )
        if not (_env_value(env, "TRIBUNAL_LIVE_ACCESS_TOKEN") or "").strip():
            raise ConfigError(
                "OpenRouter mode requires TRIBUNAL_LIVE_ACCESS_TOKEN; "
                "public live execution is gated by an access token."
            )
    settings = LLMSettings(
        mode=mode,
        api_key=api_key,
        model=model,
        base_url=base_url,
        timeout=_parse_float(env, "TRIBUNAL_LLM_TIMEOUT", DEFAULT_TIMEOUT, 0.001),
        max_retries=_parse_int(env, "TRIBUNAL_LLM_MAX_RETRIES", DEFAULT_MAX_RETRIES, 0),
        max_concurrency=_parse_int(
            env, "TRIBUNAL_LLM_MAX_CONCURRENCY", DEFAULT_MAX_CONCURRENCY, 1
        ),
        backoff_base_delay=_parse_float(
            env,
            "TRIBUNAL_LLM_BACKOFF_BASE_DELAY",
            DEFAULT_BACKOFF_BASE_DELAY,
            0.0,
        ),
        backoff_multiplier=_parse_float(
            env, "TRIBUNAL_LLM_BACKOFF_MULTIPLIER", DEFAULT_BACKOFF_MULTIPLIER, 0.001
        ),
        total_time_budget=_parse_float(
            env, "TRIBUNAL_LLM_TOTAL_TIME_BUDGET", DEFAULT_TOTAL_TIME_BUDGET, 0.001
        ),
        max_completion_tokens=_parse_int(
            env,
            "TRIBUNAL_LLM_MAX_COMPLETION_TOKENS",
            DEFAULT_MAX_COMPLETION_TOKENS,
            1,
        ),
        live_access_token=(
            (_env_value(env, "TRIBUNAL_LIVE_ACCESS_TOKEN") or "").strip()
            or None
        ),
    )
    return settings


def load_config() -> AppConfig:
    env = load_env_values()
    mode = _resolve_mode(env)
    settings = load_llm_settings()
    asset_dir_raw = _env_value(env, "TRIBUNAL_ASSET_DIR", DEFAULT_ASSET_DIR)
    db_path_raw = _env_value(env, "TRIBUNAL_DB_PATH", DEFAULT_DB_PATH)
    asset_dir = Path(asset_dir_raw)
    db_path = Path(db_path_raw)
    if not asset_dir.is_absolute():
        asset_dir = Path.cwd() / asset_dir
    if not db_path.is_absolute():
        db_path = Path.cwd() / db_path
    live_access_token = (_env_value(env, "TRIBUNAL_LIVE_ACCESS_TOKEN") or "").strip() or None
    if mode == "openrouter" and live_access_token is None:
        raise ConfigError(
            "OpenRouter mode requires TRIBUNAL_LIVE_ACCESS_TOKEN; "
            "public live execution is gated by an access token."
        )
    return AppConfig(
        asset_dir=asset_dir,
        db_path=db_path,
        llm_mode=mode,
        llm_settings=settings,
        live_access_token=live_access_token,
        api_max_runs_per_window=_parse_int(
            env,
            "TRIBUNAL_API_MAX_RUNS_PER_WINDOW",
            DEFAULT_API_MAX_RUNS_PER_WINDOW,
            1,
        ),
        api_rate_window_seconds=_parse_float(
            env,
            "TRIBUNAL_API_RATE_WINDOW_SECONDS",
            DEFAULT_API_RATE_WINDOW_SECONDS,
            0.001,
        ),
    )


def replace_config_mode(config: AppConfig, mode: str) -> AppConfig:
    """Return a copy of the config with a different execution mode."""
    return replace(config, llm_mode=mode)
