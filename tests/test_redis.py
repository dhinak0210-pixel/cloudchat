"""Redis persistence, bounded history limit, restart survival, and outage handling tests."""

from __future__ import annotations

from app import create_app
from app.config import TestingConfig
from app.extensions import socketio


def test_redis_stores_and_caps_history_at_50_messages(app):
    redis_manager = app.extensions["redis_manager"]
    for i in range(65):
        redis_manager.save_message(
            "cap-room",
            {
                "id": f"id-{i}",
                "room_id": "cap-room",
                "username": "tester",
                "content": f"msg-{i}",
                "timestamp": "2026-12-16T00:00:00+00:00",
            },
        )

    history = redis_manager.get_recent_messages("cap-room")
    assert len(history) == 50
    assert history[0]["content"] == "msg-15"
    assert history[-1]["content"] == "msg-64"


def test_messages_survive_new_app_instance(app, make_socket_client):
    c1 = make_socket_client()
    c1.emit("join_room", {"username": "alice", "room_id": "persist-room"}, callback=True)
    c1.emit(
        "send_message",
        {"room_id": "persist-room", "content": "Survives app restart"},
        callback=True,
    )
    c1.disconnect()

    # Simulate Flask restart by creating a fresh app instance pointing to same Redis test DB
    restarted_app = create_app(TestingConfig)
    c2 = socketio.test_client(restarted_app)
    try:
        c2.emit("join_room", {"username": "bob", "room_id": "persist-room"}, callback=True)
        events = c2.get_received()
        hist = [ev["args"][0] for ev in events if ev["name"] == "message_history"]
        assert len(hist) == 1
        assert [m["content"] for m in hist[0]["messages"]] == ["Survives app restart"]
    finally:
        if c2.is_connected():
            c2.disconnect()
        restarted_app.extensions["connection_manager"].reset()


def test_redis_unavailable_handled_gracefully():
    class DownRedisConfig(TestingConfig):
        REDIS_URL = "redis://127.0.0.1:6399/15"
        REDIS_CONNECT_RETRIES = 1
        REDIS_RETRY_DELAY_SECONDS = 0.05

    down_app = create_app(DownRedisConfig)
    client = socketio.test_client(down_app)
    try:
        join_ack = client.emit(
            "join_room", {"username": "alice", "room_id": "general"}, callback=True
        )
        assert join_ack["ok"] is True

        send_ack = client.emit(
            "send_message", {"room_id": "general", "content": "Should fail safely"}, callback=True
        )
        assert send_ack["ok"] is False
        assert send_ack["code"] == "STORAGE_UNAVAILABLE"

        hist_ack = client.emit("request_history", {"room_id": "general"}, callback=True)
        assert hist_ack["ok"] is False
        assert hist_ack["code"] == "STORAGE_UNAVAILABLE"
    finally:
        if client.is_connected():
            client.disconnect()
        down_app.extensions["connection_manager"].reset()
