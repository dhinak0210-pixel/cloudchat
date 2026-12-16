"""HTTP route, health, readiness, and protected metrics endpoint tests."""

from __future__ import annotations

from app import create_app
from app.config import TestingConfig


def test_index_serves_html_with_security_headers(http_client):
    resp = http_client.get("/")
    assert resp.status_code == 200
    assert b"CloudChat" in resp.data
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    csp = resp.headers.get("Content-Security-Policy", "")
    assert "script-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp


def test_rooms_endpoint_returns_default_rooms(http_client):
    resp = http_client.get("/api/rooms")
    assert resp.status_code == 200
    data = resp.get_json()
    assert set(["general", "engineering", "random"]).issubset(set(data["rooms"]))


def test_health_endpoint(http_client):
    resp = http_client.get("/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "healthy"
    assert data["service"] == "cloudchat"


def test_ready_endpoint_when_redis_available(http_client):
    resp = http_client.get("/ready")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ready"
    assert data["redis"] == "connected"


def test_ready_endpoint_when_redis_unavailable():
    class DownRedisConfig(TestingConfig):
        REDIS_URL = "redis://127.0.0.1:6399/15"
        REDIS_CONNECT_RETRIES = 1
        REDIS_RETRY_DELAY_SECONDS = 0.05

    down_app = create_app(DownRedisConfig)
    client = down_app.test_client()
    resp = client.get("/ready")
    assert resp.status_code == 503
    data = resp.get_json()
    assert data["status"] == "not_ready"
    assert data["redis"] == "unavailable"


def test_metrics_endpoint_token_and_access_control(app):
    # In TESTING=True without METRICS_TOKEN, access is permitted for test verification.
    client = app.test_client()
    resp = client.get("/metrics")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "active_connections" in data
    assert "messages_sent" in data
    assert data["redis_available"] is True

    # When METRICS_TOKEN is configured, Bearer auth is strictly required.
    app.config["METRICS_TOKEN"] = "unit-test-metrics-token"
    assert client.get("/metrics").status_code == 403
    assert (
        client.get("/metrics", headers={"Authorization": "Bearer wrong-token"}).status_code
        == 403
    )
    ok_resp = client.get(
        "/metrics", headers={"Authorization": "Bearer unit-test-metrics-token"}
    )
    assert ok_resp.status_code == 200

    # When TESTING=False and METRICS_TOKEN is empty, remote IPs are blocked.
    app.config["METRICS_TOKEN"] = ""
    app.config["TESTING"] = False
    remote_resp = client.get("/metrics", environ_base={"REMOTE_ADDR": "203.0.113.10"})
    assert remote_resp.status_code == 403
    local_resp = client.get("/metrics", environ_base={"REMOTE_ADDR": "127.0.0.1"})
    assert local_resp.status_code == 200


def test_hsts_header_emitted_only_in_production_https(app):
    client = app.test_client()

    # Non-production: HSTS omitted even with X-Forwarded-Proto: https
    resp_dev = client.get("/", headers={"X-Forwarded-Proto": "https"})
    assert "Strict-Transport-Security" not in resp_dev.headers

    # Production over plain HTTP: HSTS omitted
    app.config["FLASK_ENV"] = "production"
    resp_http = client.get("/")
    assert "Strict-Transport-Security" not in resp_http.headers

    # Production over HTTPS proxy: HSTS emitted
    resp_https = client.get("/", headers={"X-Forwarded-Proto": "https"})
    assert (
        resp_https.headers.get("Strict-Transport-Security")
        == "max-age=31536000; includeSubDomains"
    )
