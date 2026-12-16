"""Shared application extensions and local metrics collector."""

from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from typing import Any

from flask_socketio import SocketIO


class MetricsCollector:
    """Thread-safe in-process operational metrics collector (zero PII)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started_monotonic = time.monotonic()
        self._started_utc = datetime.now(timezone.utc).isoformat()
        self._counters: dict[str, int] = {
            "total_connections": 0,
            "total_disconnections": 0,
            "failed_connections": 0,
            "messages_sent": 0,
            "messages_received": 0,
            "redis_errors": 0,
            "application_errors": 0,
            "rate_limited_events": 0,
        }

    def increment(self, metric_name: str, amount: int = 1) -> None:
        """Increment a named counter safely."""
        with self._lock:
            self._counters[metric_name] = self._counters.get(metric_name, 0) + amount

    def reset(self) -> None:
        """Reset all counters (intended for isolated test runs)."""
        with self._lock:
            for key in self._counters:
                self._counters[key] = 0
            self._started_monotonic = time.monotonic()
            self._started_utc = datetime.now(timezone.utc).isoformat()

    def snapshot(self, active_connections: int = 0) -> dict[str, Any]:
        """Return a consistent snapshot of current operational metrics."""
        with self._lock:
            data = dict(self._counters)
            uptime = round(time.monotonic() - self._started_monotonic, 2)
            started = self._started_utc
        data["active_connections"] = active_connections
        data["uptime_seconds"] = uptime
        data["started_at_utc"] = started
        return data


socketio = SocketIO()
metrics = MetricsCollector()
