"""Flask application factory for CloudChat."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from flask import Flask, Response, request

from app.config import Config
from app.connection_manager import ConnectionManager
from app.events import register_socket_events
from app.extensions import metrics, socketio
from app.redis_manager import RedisManager
from app.routes import health_bp, main_bp
from app.validators import SlidingWindowRateLimiter


class JsonFormatter(logging.Formatter):
    """Structured JSON log formatter avoiding sensitive user message dumps."""

    _STANDARD_FIELDS = {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "message",
        "asctime",
    }

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in self._STANDARD_FIELDS and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def _configure_logging(level_name: str) -> None:
    root_logger = logging.getLogger("cloudchat")
    level = getattr(logging, level_name, logging.INFO)
    root_logger.setLevel(level)
    if not root_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        root_logger.addHandler(handler)
    root_logger.propagate = False


def create_app(config_object: type[Config] | dict[str, Any] | None = None) -> Flask:
    """Create and configure the CloudChat Flask + Socket.IO application."""
    app = Flask(__name__)

    if config_object is None:
        app.config.from_object(Config)
    elif isinstance(config_object, dict):
        app.config.from_object(Config)
        app.config.update(config_object)
    else:
        app.config.from_object(config_object)

    _configure_logging(app.config.get("LOG_LEVEL", "INFO"))
    logger = logging.getLogger("cloudchat.app")

    if (
        app.config.get("FLASK_ENV") == "production"
        and not app.config.get("SECRET_KEY_CONFIGURED", False)
    ):
        logger.warning(
            "SECRET_KEY environment variable is not set; using ephemeral generated key."
        )

    connection_manager = ConnectionManager()
    redis_manager = RedisManager(
        redis_url=app.config["REDIS_URL"],
        max_history=app.config["MAX_ROOM_HISTORY"],
        connect_retries=app.config["REDIS_CONNECT_RETRIES"],
        retry_delay=app.config["REDIS_RETRY_DELAY_SECONDS"],
    )
    rate_limiter = SlidingWindowRateLimiter(
        max_events=app.config["RATE_LIMIT_MESSAGES"],
        window_seconds=app.config["RATE_LIMIT_WINDOW_SECONDS"],
    )

    app.extensions["connection_manager"] = connection_manager
    app.extensions["redis_manager"] = redis_manager
    app.extensions["rate_limiter"] = rate_limiter
    app.extensions["metrics"] = metrics

    if not app.config.get("TESTING"):
        redis_manager.ensure_default_rooms(app.config["DEFAULT_ROOMS"])

    app.register_blueprint(main_bp)
    app.register_blueprint(health_bp)

    @app.after_request
    def apply_security_headers(response: Response) -> Response:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "connect-src 'self' ws: wss:; "
            "img-src 'self' data:; "
            "frame-ancestors 'none';",
        )
        forwarded_proto = (
            request.headers.get("X-Forwarded-Proto", "").split(",")[0].strip().lower()
        )
        if app.config.get("FLASK_ENV") == "production" and (
            request.is_secure or forwarded_proto == "https"
        ):
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    socketio.init_app(
        app,
        async_mode="threading",
        cors_allowed_origins=app.config["CORS_ALLOWED_ORIGINS"],
        ping_timeout=20,
        ping_interval=10,
        manage_session=False,
    )
    register_socket_events()

    return app
