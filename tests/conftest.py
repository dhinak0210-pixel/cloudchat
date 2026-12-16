"""Pytest fixtures for CloudChat automated tests using an isolated Redis test DB."""

from __future__ import annotations

import os
from urllib.parse import urlparse

import pytest
import redis

from app import create_app
from app.config import TestingConfig
from app.extensions import metrics, socketio


def _assert_isolated_test_redis(redis_url: str) -> None:
    """Guard against accidentally running tests against DB 0 or non-local targets."""
    parsed = urlparse(redis_url)
    db_path = (parsed.path or "/0").lstrip("/")
    if db_path in ("", "0"):
        raise RuntimeError(
            f"Refusing to flush Redis DB 0 during tests (url={redis_url}). "
            "Use an isolated DB such as redis://localhost:6379/15."
        )


@pytest.fixture()
def app():
    """Create a fresh Flask app connected to isolated Redis test DB 15."""
    test_redis_url = os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15")
    _assert_isolated_test_redis(test_redis_url)

    client = redis.Redis.from_url(test_redis_url, decode_responses=True, socket_connect_timeout=2)
    try:
        client.ping()
    except redis.exceptions.RedisError as exc:
        pytest.fail(f"Isolated test Redis at {test_redis_url} is not reachable: {exc}")

    client.flushdb()
    metrics.reset()

    flask_app = create_app(TestingConfig)
    flask_app.extensions["redis_manager"].ensure_default_rooms(
        flask_app.config["DEFAULT_ROOMS"]
    )

    yield flask_app

    flask_app.extensions["connection_manager"].reset()
    flask_app.extensions["rate_limiter"].clear()
    client.flushdb()


@pytest.fixture()
def http_client(app):
    """Return a Flask HTTP test client."""
    return app.test_client()


@pytest.fixture()
def make_socket_client(app):
    """Factory fixture creating and tracking Socket.IO test clients."""
    clients = []

    def _factory(**connect_kwargs):
        client = socketio.test_client(app, **connect_kwargs)
        clients.append(client)
        return client

    yield _factory

    for client in clients:
        if client.is_connected():
            client.disconnect()
