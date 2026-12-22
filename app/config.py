from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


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


@dataclass(frozen=True)
class AppConfig:
    asset_dir: Path
    db_path: Path
    llm_mode: str
    llm_settings: LLMSettings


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


def _parse_float(env: dict[str, str], name: str, default: float) -> float:
    raw = _env_value(env, name)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be a number; got {raw!r}") from exc
    if value <= 0:
        raise ConfigError(f"{name} must be positive; got {raw!r}")
    return value


def _parse_int(env: dict[str, str], name: str, default: int) -> int:
    raw = _env_value(env, name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer; got {raw!r}") from exc
    if value < 0:
        raise ConfigError(f"{name} must not be negative; got {raw!r}")
    return value


def validate_base_url(base_url: str) -> str:
    from urllib.parse import urlparse

    parsed = urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ConfigError(
            f"OPENROUTER_BASE_URL must be an http(s) URL; got {base_url!r}"
        )
    if parsed.username is not None or parsed.password is not None:
        raise ConfigError("OPENROUTER_BASE_URL must not contain credentials")
    return base_url


def _resolve_mode(env: dict[str, str]) -> str:
    mode = _env_value(env, "TRIBUNAL_LLM_MODE", "mock") or "mock"
    mode = mode.strip().lower()
    if mode not in SUPPORTED_LLM_MODES:
        raise ConfigError(
            f"Unsupported TRIBUNAL_LLM_MODE {mode!r}; supported modes: "
            f"{', '.join(SUPPORTED_LLM_MODES)}"
        )
    return mode


def load_llm_settings() -> LLMSettings:
    env = load_env_values()
    mode = _resolve_mode(env)
    api_key = _env_value(env, "OPENROUTER_API_KEY")
    model = _env_value(env, "OPENROUTER_MODEL")
    base_url = _env_value(env, "OPENROUTER_BASE_URL", DEFAULT_OPENROUTER_BASE_URL)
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
        validate_base_url(base_url)
    return LLMSettings(
        mode=mode,
        api_key=api_key,
        model=model,
        base_url=base_url,
        timeout=_parse_float(env, "TRIBUNAL_LLM_TIMEOUT", DEFAULT_TIMEOUT),
        max_retries=_parse_int(env, "TRIBUNAL_LLM_MAX_RETRIES", DEFAULT_MAX_RETRIES),
        max_concurrency=_parse_int(
            env, "TRIBUNAL_LLM_MAX_CONCURRENCY", DEFAULT_MAX_CONCURRENCY
        ),
        backoff_base_delay=_parse_float(
            env, "TRIBUNAL_LLM_BACKOFF_BASE_DELAY", DEFAULT_BACKOFF_BASE_DELAY
        ),
        backoff_multiplier=_parse_float(
            env, "TRIBUNAL_LLM_BACKOFF_MULTIPLIER", DEFAULT_BACKOFF_MULTIPLIER
        ),
        total_time_budget=_parse_float(
            env, "TRIBUNAL_LLM_TOTAL_TIME_BUDGET", DEFAULT_TOTAL_TIME_BUDGET
        ),
    )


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
    return AppConfig(
        asset_dir=asset_dir,
        db_path=db_path,
        llm_mode=mode,
        llm_settings=settings,
    )


