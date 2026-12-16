"""Redis persistence manager with retry handling and bounded room history."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Callable, TypeVar
from urllib.parse import urlparse

import redis
from redis.exceptions import RedisError

from app.extensions import metrics

T = TypeVar("T")
logger = logging.getLogger("cloudchat.redis")


def _redact_redis_url(url: str) -> str:
    """Redact password credentials from a Redis URL before logging."""
    parsed = urlparse(url)
    if parsed.password:
        netloc = f"{parsed.username or ''}:***@{parsed.hostname}:{parsed.port or 6379}"
        return parsed._replace(netloc=netloc).geturl()
    return url


class RedisManager:
    """Handles bounded room message persistence, deduplication, and health checks."""

    ROOMS_SET_KEY = "cloudchat:rooms"

    def __init__(
        self,
        redis_url: str = "redis://localhost:6379/0",
        max_history: int = 50,
        connect_retries: int = 3,
        retry_delay: float = 0.5,
    ) -> None:
        self._redis_url = redis_url
        self._max_history = max(1, max_history)
        self._connect_retries = max(1, connect_retries)
        self._retry_delay = max(0.05, retry_delay)
        self._client = self._build_client(redis_url)

    def _build_client(self, redis_url: str) -> redis.Redis:
        return redis.Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_connect_timeout=2.0,
            socket_timeout=2.0,
            health_check_interval=30,
        )

    def configure(
        self,
        redis_url: str,
        max_history: int = 50,
        connect_retries: int = 3,
        retry_delay: float = 0.5,
    ) -> None:
        """Reconfigure Redis client settings."""
        self._redis_url = redis_url
        self._max_history = max(1, max_history)
        self._connect_retries = max(1, connect_retries)
        self._retry_delay = max(0.05, retry_delay)
        self._client = self._build_client(redis_url)

    @staticmethod
    def _messages_key(room_id: str) -> str:
        return f"cloudchat:room:{room_id}:messages"

    @staticmethod
    def _dedup_key(room_id: str) -> str:
        return f"cloudchat:room:{room_id}:dedup"

    def _execute_with_retry(self, operation_name: str, fn: Callable[[], T]) -> T:
        last_exc: Exception | None = None
        for attempt in range(1, self._connect_retries + 1):
            try:
                return fn()
            except RedisError as exc:
                last_exc = exc
                metrics.increment("redis_errors")
                logger.warning(
                    "Redis operation failed",
                    extra={
                        "operation": operation_name,
                        "attempt": attempt,
                        "max_attempts": self._connect_retries,
                        "redis_target": _redact_redis_url(self._redis_url),
                    },
                )
                if attempt < self._connect_retries:
                    time.sleep(self._retry_delay * attempt)
        if last_exc is not None:
            raise last_exc
        raise RedisError("Redis operation failed without an exception.")

    def ping(self) -> bool:
        """Verify Redis connectivity for readiness checks."""
        try:
            return bool(self._execute_with_retry("ping", self._client.ping))
        except RedisError:
            return False

    def ensure_default_rooms(self, default_rooms: list[str]) -> None:
        """Seed default rooms into Redis if reachable."""
        if not default_rooms:
            return

        def _seed() -> None:
            self._client.sadd(self.ROOMS_SET_KEY, *default_rooms)

        try:
            self._execute_with_retry("ensure_default_rooms", _seed)
        except RedisError:
            # Startup stays resilient even if Redis starts slightly later.
            logger.warning("Could not seed default rooms during startup")

    def register_room(self, room_id: str) -> None:
        """Persist a room ID in the known rooms set."""
        self._execute_with_retry(
            "register_room", lambda: self._client.sadd(self.ROOMS_SET_KEY, room_id)
        )

    def list_rooms(self, fallback_rooms: list[str] | None = None) -> list[str]:
        """Return sorted known room IDs from Redis, or fallback if Redis is down."""
        try:
            rooms = self._execute_with_retry(
                "list_rooms", lambda: self._client.smembers(self.ROOMS_SET_KEY)
            )
            combined = set(rooms)
            if fallback_rooms:
                combined.update(fallback_rooms)
            return sorted(combined)
        except RedisError:
            return sorted(fallback_rooms or [])

    def save_message(
        self,
        room_id: str,
        message: dict[str, Any],
        client_msg_id: str | None = None,
    ) -> tuple[dict[str, Any], bool]:
        """Persist a message in the bounded room list, deduplicating retries.

        Returns:
            (stored_message_dict, is_duplicate)
        """
        msg_key = self._messages_key(room_id)
        dedup_key = self._dedup_key(room_id)

        def _persist() -> tuple[dict[str, Any], bool]:
            if client_msg_id:
                existing_raw = self._client.hget(dedup_key, client_msg_id)
                if existing_raw:
                    return json.loads(existing_raw), True

            serialized = json.dumps(message, separators=(",", ":"))
            pipe = self._client.pipeline(transaction=True)
            pipe.sadd(self.ROOMS_SET_KEY, room_id)
            pipe.rpush(msg_key, serialized)
            pipe.ltrim(msg_key, -self._max_history, -1)
            if client_msg_id:
                pipe.hset(dedup_key, client_msg_id, serialized)
                pipe.expire(dedup_key, 300)
            pipe.execute()
            return message, False

        return self._execute_with_retry("save_message", _persist)

    def get_recent_messages(
        self, room_id: str, limit: int | None = None
    ) -> list[dict[str, Any]]:
        """Retrieve up to limit recent messages for room_id in chronological order."""
        effective_limit = (
            self._max_history if limit is None else max(1, min(limit, self._max_history))
        )
        msg_key = self._messages_key(room_id)

        def _fetch() -> list[str]:
            return self._client.lrange(msg_key, -effective_limit, -1)

        raw_items = self._execute_with_retry("get_recent_messages", _fetch)
        messages: list[dict[str, Any]] = []
        for item in raw_items:
            try:
                parsed = json.loads(item)
                if isinstance(parsed, dict):
                    messages.append(parsed)
            except json.JSONDecodeError:
                logger.warning("Skipped corrupt message entry in Redis", extra={"room_id": room_id})
        return messages

    def clear_room(self, room_id: str) -> None:
        """Delete stored history and dedup state for room_id (used in tests)."""
        self._execute_with_retry(
            "clear_room",
            lambda: self._client.delete(self._messages_key(room_id), self._dedup_key(room_id)),
        )
