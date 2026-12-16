"""Socket.IO event handlers enforcing validation, room isolation, and persistence."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from flask import current_app, request
from flask_socketio import emit
from flask_socketio import join_room as sio_join_room
from flask_socketio import leave_room as sio_leave_room
from redis.exceptions import RedisError

from app.extensions import metrics, socketio
from app.validators import (
    extract_client_ip,
    sanitize_and_validate_message,
    validate_client_msg_id,
    validate_origin,
    validate_room_id,
    validate_username,
)

logger = logging.getLogger("cloudchat.events")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _emit_error(code: str, message: str, event_name: str | None = None) -> dict[str, Any]:
    """Send a structured error_message event to the caller and return an ack payload."""
    payload: dict[str, Any] = {"code": code, "message": message}
    if event_name:
        payload["event"] = event_name
    emit("error_message", payload, to=request.sid)
    return {"ok": False, "code": code, "error": message}


def register_socket_events() -> None:
    """Register Socket.IO handlers on the shared socketio instance."""

    @socketio.on("connect")
    def handle_connect(auth: Any = None):
        origin = request.environ.get("HTTP_ORIGIN")
        allowed = current_app.config["CORS_ALLOWED_ORIGINS"]
        if not validate_origin(origin, allowed):
            metrics.increment("failed_connections")
            logger.warning("Rejected WebSocket connection due to unauthorized origin")
            return False

        connection_manager = current_app.extensions["connection_manager"]
        connection_manager.register_connection(request.sid)
        metrics.increment("total_connections")
        logger.info("Client connected", extra={"sid": request.sid})
        return True

    @socketio.on("disconnect")
    def handle_disconnect():
        connection_manager = current_app.extensions["connection_manager"]
        rate_limiter = current_app.extensions["rate_limiter"]
        rate_limiter.clear(f"sid:{request.sid}")

        username, departures = connection_manager.unregister_connection(request.sid)
        metrics.increment("total_disconnections")

        for room_id, fully_departed, users in departures:
            sio_leave_room(room_id)
            if fully_departed and username:
                emit(
                    "user_left",
                    {
                        "room_id": room_id,
                        "username": username,
                        "timestamp": _utc_now_iso(),
                    },
                    to=room_id,
                )
            emit(
                "active_users",
                {"room_id": room_id, "users": users, "count": len(users)},
                to=room_id,
            )

        logger.info("Client disconnected", extra={"sid": request.sid})

    @socketio.on("join_room")
    def handle_join_room(data: Any):
        if not isinstance(data, dict):
            return _emit_error("INVALID_PAYLOAD", "Payload must be a JSON object.", "join_room")

        ok_user, username, err_user = validate_username(data.get("username"))
        if not ok_user:
            return _emit_error("INVALID_USERNAME", err_user, "join_room")

        ok_room, room_id, err_room = validate_room_id(data.get("room_id"))
        if not ok_room:
            return _emit_error("INVALID_ROOM", err_room, "join_room")

        connection_manager = current_app.extensions["connection_manager"]
        redis_manager = current_app.extensions["redis_manager"]
        max_users = current_app.config["MAX_USERS_PER_ROOM"]

        joined_ok, join_err, newly_visible, users = connection_manager.join_room(
            request.sid, username, room_id, max_users=max_users
        )
        if not joined_ok:
            return _emit_error("JOIN_REJECTED", join_err, "join_room")

        sio_join_room(room_id)

        history: list[dict[str, Any]] = []
        history_warning: str | None = None
        try:
            redis_manager.register_room(room_id)
            history = redis_manager.get_recent_messages(
                room_id, limit=current_app.config["MAX_ROOM_HISTORY"]
            )
        except RedisError:
            history_warning = "Message history temporarily unavailable (Redis offline)."
            logger.error("Failed to load room history on join", extra={"room_id": room_id})

        emit(
            "message_history",
            {"room_id": room_id, "messages": history},
            to=request.sid,
        )

        if history_warning:
            emit(
                "error_message",
                {"code": "STORAGE_UNAVAILABLE", "message": history_warning, "event": "join_room"},
                to=request.sid,
            )

        if newly_visible:
            emit(
                "user_joined",
                {"room_id": room_id, "username": username, "timestamp": _utc_now_iso()},
                to=room_id,
            )

        emit(
            "active_users",
            {"room_id": room_id, "users": users, "count": len(users)},
            to=room_id,
        )

        return {
            "ok": True,
            "room_id": room_id,
            "username": username,
            "users": users,
        }

    @socketio.on("leave_room")
    def handle_leave_room(data: Any):
        if not isinstance(data, dict):
            return _emit_error("INVALID_PAYLOAD", "Payload must be a JSON object.", "leave_room")

        ok_room, room_id, err_room = validate_room_id(data.get("room_id"))
        if not ok_room:
            return _emit_error("INVALID_ROOM", err_room, "leave_room")

        connection_manager = current_app.extensions["connection_manager"]
        left_ok, left_err, username, fully_departed, users = connection_manager.leave_room(
            request.sid, room_id
        )
        if not left_ok:
            return _emit_error("NOT_IN_ROOM", left_err, "leave_room")

        sio_leave_room(room_id)

        if fully_departed and username:
            emit(
                "user_left",
                {"room_id": room_id, "username": username, "timestamp": _utc_now_iso()},
                to=room_id,
            )
        emit(
            "active_users",
            {"room_id": room_id, "users": users, "count": len(users)},
            to=room_id,
        )
        return {"ok": True, "room_id": room_id}

    @socketio.on("send_message")
    def handle_send_message(data: Any):
        if not isinstance(data, dict):
            return _emit_error("INVALID_PAYLOAD", "Payload must be a JSON object.", "send_message")

        ok_room, room_id, err_room = validate_room_id(data.get("room_id"))
        if not ok_room:
            return _emit_error("INVALID_ROOM", err_room, "send_message")

        connection_manager = current_app.extensions["connection_manager"]
        if not connection_manager.is_in_room(request.sid, room_id):
            return _emit_error(
                "NOT_IN_ROOM",
                f"You must join room '{room_id}' before sending messages.",
                "send_message",
            )

        username = connection_manager.get_username(request.sid)
        if not username:
            return _emit_error(
                "UNAUTHENTICATED_SESSION", "Session has no username.", "send_message"
            )

        rate_limiter = current_app.extensions["rate_limiter"]
        client_ip = extract_client_ip(request.environ)
        if not (
            rate_limiter.allow(f"sid:{request.sid}")
            and rate_limiter.allow(f"ip:{client_ip}")
        ):
            metrics.increment("rate_limited_events")
            return _emit_error(
                "RATE_LIMITED",
                "You are sending messages too quickly. Please wait a moment.",
                "send_message",
            )

        ok_msg, cleaned_content, err_msg = sanitize_and_validate_message(
            data.get("content"), max_length=current_app.config["MAX_MESSAGE_LENGTH"]
        )
        if not ok_msg:
            return _emit_error("INVALID_MESSAGE", err_msg, "send_message")

        ok_cid, client_msg_id, err_cid = validate_client_msg_id(data.get("client_msg_id"))
        if not ok_cid:
            return _emit_error("INVALID_CLIENT_MSG_ID", err_cid, "send_message")

        message_payload: dict[str, Any] = {
            "id": str(uuid.uuid4()),
            "room_id": room_id,
            "username": username,
            "content": cleaned_content,
            "timestamp": _utc_now_iso(),
        }
        if client_msg_id:
            message_payload["client_msg_id"] = client_msg_id

        redis_manager = current_app.extensions["redis_manager"]
        try:
            saved_message, is_duplicate = redis_manager.save_message(
                room_id, message_payload, client_msg_id=client_msg_id
            )
        except RedisError:
            metrics.increment("application_errors")
            return _emit_error(
                "STORAGE_UNAVAILABLE",
                "Message storage is currently unavailable. Please try again shortly.",
                "send_message",
            )

        if not is_duplicate:
            metrics.increment("messages_sent")
            recipient_count = len(connection_manager.get_room_users(room_id))
            metrics.increment("messages_received", max(1, recipient_count))
            emit("receive_message", saved_message, to=room_id)

        return {"ok": True, "message": saved_message, "duplicate": is_duplicate}

    @socketio.on("request_history")
    def handle_request_history(data: Any):
        if not isinstance(data, dict):
            return _emit_error(
                "INVALID_PAYLOAD", "Payload must be a JSON object.", "request_history"
            )

        ok_room, room_id, err_room = validate_room_id(data.get("room_id"))
        if not ok_room:
            return _emit_error("INVALID_ROOM", err_room, "request_history")

        connection_manager = current_app.extensions["connection_manager"]
        if not connection_manager.is_in_room(request.sid, room_id):
            return _emit_error(
                "NOT_IN_ROOM",
                f"You must join room '{room_id}' before requesting history.",
                "request_history",
            )

        raw_limit = data.get("limit", current_app.config["MAX_ROOM_HISTORY"])
        if not isinstance(raw_limit, int) or isinstance(raw_limit, bool):
            limit = current_app.config["MAX_ROOM_HISTORY"]
        else:
            limit = max(1, min(raw_limit, current_app.config["MAX_ROOM_HISTORY"]))

        redis_manager = current_app.extensions["redis_manager"]
        try:
            messages = redis_manager.get_recent_messages(room_id, limit=limit)
        except RedisError:
            return _emit_error(
                "STORAGE_UNAVAILABLE",
                "Could not retrieve message history because Redis is unavailable.",
                "request_history",
            )

        emit("message_history", {"room_id": room_id, "messages": messages}, to=request.sid)
        return {"ok": True, "room_id": room_id, "count": len(messages)}
