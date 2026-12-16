"""Health, readiness, and local operational metrics endpoints."""

from __future__ import annotations

import hmac
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, request

from app.extensions import metrics

health_bp = Blueprint("health", __name__)

_LOOPBACK_ADDRS = {"127.0.0.1", "::1", "localhost"}


def _is_metrics_authorized() -> bool:
    """Authorize /metrics via Bearer token or loopback-only access when unconfigured."""
    configured_token = current_app.config.get("METRICS_TOKEN", "")
    if configured_token:
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return False
        provided = auth_header[7:].strip()
        return hmac.compare_digest(provided, configured_token)

    if current_app.config.get("TESTING"):
        return True
    remote_addr = request.remote_addr or ""
    return remote_addr in _LOOPBACK_ADDRS


@health_bp.get("/health")
def health():
    """Report basic application liveness."""
    return (
        jsonify(
            {
                "status": "healthy",
                "service": "cloudchat",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ),
        200,
    )


@health_bp.get("/ready")
def ready():
    """Verify Redis connectivity before marking the instance ready."""
    redis_manager = current_app.extensions["redis_manager"]
    redis_ok = redis_manager.ping()
    status_code = 200 if redis_ok else 503
    return (
        jsonify(
            {
                "status": "ready" if redis_ok else "not_ready",
                "redis": "connected" if redis_ok else "unavailable",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        ),
        status_code,
    )


@health_bp.get("/metrics")
def get_metrics():
    """Return protected local operational metrics without PII."""
    if not _is_metrics_authorized():
        return jsonify({"error": "Forbidden"}), 403

    connection_manager = current_app.extensions["connection_manager"]
    redis_manager = current_app.extensions["redis_manager"]
    snapshot = metrics.snapshot(
        active_connections=connection_manager.get_active_connection_count()
    )
    snapshot["redis_available"] = redis_manager.ping()
    snapshot["status"] = "healthy"
    return jsonify(snapshot), 200
