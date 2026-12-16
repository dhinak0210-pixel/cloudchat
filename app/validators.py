"""Input validation, sanitization, origin verification, and rate limiting."""

from __future__ import annotations

import re
import threading
import time
from collections import defaultdict, deque
from typing import Iterable, Mapping

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,31}$")
ROOM_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{1,39}$")
CLIENT_MSG_ID_PATTERN = re.compile(r"^[A-Za-z0-9_.:-]{1,64}$")
CONTROL_CHAR_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def validate_username(raw: object) -> tuple[bool, str, str]:
    """Validate and normalize a chat display username."""
    if not isinstance(raw, str):
        return False, "", "Username must be a string."
    cleaned = raw.strip()
    if len(cleaned) < 2 or len(cleaned) > 32:
        return False, "", "Username must be between 2 and 32 characters."
    if not USERNAME_PATTERN.match(cleaned):
        return (
            False,
            "",
            "Username may only contain letters, numbers, dots, underscores, and hyphens.",
        )
    return True, cleaned, ""


def validate_room_id(raw: object) -> tuple[bool, str, str]:
    """Validate and normalize a chat room identifier."""
    if not isinstance(raw, str):
        return False, "", "Room ID must be a string."
    cleaned = raw.strip().lower()
    if len(cleaned) < 2 or len(cleaned) > 40:
        return False, "", "Room name must be between 2 and 40 characters."
    if not ROOM_ID_PATTERN.match(cleaned):
        return (
            False,
            "",
            "Room name may only contain letters, numbers, hyphens, and underscores.",
        )
    return True, cleaned, ""


def sanitize_and_validate_message(
    raw: object, max_length: int = 1000
) -> tuple[bool, str, str]:
    """Validate and sanitize chat message text without executing HTML."""
    if not isinstance(raw, str):
        return False, "", "Message content must be a string."

    normalized = raw.replace("\r\n", "\n").replace("\r", "\n")
    normalized = CONTROL_CHAR_PATTERN.sub("", normalized)
    cleaned = normalized.strip()

    if not cleaned:
        return False, "", "Message cannot be empty."
    if len(cleaned) > max_length:
        return False, "", f"Message exceeds maximum length of {max_length} characters."

    return True, cleaned, ""


def validate_client_msg_id(raw: object) -> tuple[bool, str | None, str]:
    """Validate an optional client-generated idempotency message ID."""
    if raw is None or raw == "":
        return True, None, ""
    if not isinstance(raw, str):
        return False, None, "client_msg_id must be a string."
    cleaned = raw.strip()
    if not CLIENT_MSG_ID_PATTERN.match(cleaned):
        return False, None, "Invalid client_msg_id format."
    return True, cleaned, ""


def validate_origin(origin: str | None, allowed_origins: Iterable[str]) -> bool:
    """Validate a WebSocket handshake Origin header against allowed origins."""
    if not origin:
        # Non-browser clients (such as Python Socket.IO test clients) omit Origin.
        return True
    allowed = list(allowed_origins)
    if "*" in allowed:
        return True
    return origin in allowed


def extract_client_ip(environ: Mapping[str, object]) -> str:
    """Safely extract the first-hop client IP from WSGI environ."""
    xff = environ.get("HTTP_X_FORWARDED_FOR")
    if isinstance(xff, str) and xff.strip():
        first_hop = xff.split(",")[0].strip()
        if first_hop:
            return first_hop
    remote_addr = environ.get("REMOTE_ADDR")
    if isinstance(remote_addr, str) and remote_addr.strip():
        return remote_addr.strip()
    return "unknown"


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by session or client ID."""

    def __init__(self, max_events: int = 15, window_seconds: int = 10) -> None:
        self._max_events = max(1, max_events)
        self._window_seconds = max(1, window_seconds)
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def configure(self, max_events: int, window_seconds: int) -> None:
        """Update rate limiter thresholds."""
        with self._lock:
            self._max_events = max(1, max_events)
            self._window_seconds = max(1, window_seconds)

    def allow(self, key: str) -> bool:
        """Return True if an action for key is within the allowed rate limit."""
        now = time.monotonic()
        cutoff = now - self._window_seconds
        with self._lock:
            bucket = self._events[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self._max_events:
                return False
            bucket.append(now)
            return True

    def clear(self, key: str | None = None) -> None:
        """Clear rate-limit buckets for a specific key or all keys."""
        with self._lock:
            if key is None:
                self._events.clear()
            else:
                self._events.pop(key, None)
