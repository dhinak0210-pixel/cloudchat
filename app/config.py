"""Application configuration for CloudChat."""

from __future__ import annotations

import os
import secrets


def _parse_csv(raw: str) -> list[str]:
    """Parse a comma-separated configuration value into a clean list."""
    return [item.strip() for item in raw.split(",") if item.strip()]


def _parse_int(name: str, default: int, minimum: int = 1) -> int:
    """Safely parse a positive integer environment variable."""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        return default
    return max(value, minimum)


def _parse_float(name: str, default: float, minimum: float = 0.05) -> float:
    """Safely parse a positive float environment variable."""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw.strip())
    except ValueError:
        return default
    return max(value, minimum)


class Config:
    """Base configuration loaded from environment variables."""

    FLASK_ENV: str = os.environ.get("FLASK_ENV", "development")
    TESTING: bool = False

    SECRET_KEY: str = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    SECRET_KEY_CONFIGURED: bool = bool(os.environ.get("SECRET_KEY"))

    APP_HOST: str = os.environ.get("APP_HOST", "0.0.0.0")  # nosec B104
    APP_PORT: int = _parse_int("APP_PORT", 5000)

    REDIS_URL: str = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    REDIS_CONNECT_RETRIES: int = _parse_int("REDIS_CONNECT_RETRIES", 3)
    REDIS_RETRY_DELAY_SECONDS: float = _parse_float("REDIS_RETRY_DELAY_SECONDS", 0.5)

    CORS_ALLOWED_ORIGINS: list[str] = _parse_csv(
        os.environ.get("CORS_ALLOWED_ORIGINS", "http://localhost:5000,http://127.0.0.1:5000")
    )
    if os.environ.get("RENDER_EXTERNAL_URL"):
        _render_origin = os.environ["RENDER_EXTERNAL_URL"].rstrip("/")
        if _render_origin and _render_origin not in CORS_ALLOWED_ORIGINS:
            CORS_ALLOWED_ORIGINS.append(_render_origin)

    MAX_MESSAGE_LENGTH: int = _parse_int("MAX_MESSAGE_LENGTH", 1000)
    MAX_ROOM_HISTORY: int = _parse_int("MAX_ROOM_HISTORY", 50)
    MAX_USERS_PER_ROOM: int = _parse_int("MAX_USERS_PER_ROOM", 50)
    RATE_LIMIT_MESSAGES: int = _parse_int("RATE_LIMIT_MESSAGES", 15)
    RATE_LIMIT_WINDOW_SECONDS: int = _parse_int("RATE_LIMIT_WINDOW_SECONDS", 10)

    DEFAULT_ROOMS: list[str] = ["general", "engineering", "random"]
    METRICS_TOKEN: str = os.environ.get("METRICS_TOKEN", "")
    LOG_LEVEL: str = os.environ.get("LOG_LEVEL", "INFO").upper()


class TestingConfig(Config):
    """Isolated configuration for automated Pytest runs."""

    FLASK_ENV: str = "testing"
    TESTING: bool = True
    REDIS_URL: str = os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15")
    REDIS_CONNECT_RETRIES: int = 1
    REDIS_RETRY_DELAY_SECONDS: float = 0.05
    RATE_LIMIT_MESSAGES: int = 15
    RATE_LIMIT_WINDOW_SECONDS: int = 10
    CORS_ALLOWED_ORIGINS: list[str] = [
        "http://localhost:5000",
        "http://127.0.0.1:5000",
    ]
