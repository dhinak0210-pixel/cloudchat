"""Security validation tests: injection, oversized payloads, origins, and rate limits."""

from __future__ import annotations

from pathlib import Path


def test_rejects_oversized_and_empty_messages(make_socket_client):
    c = make_socket_client()
    c.emit("join_room", {"username": "sec_user", "room_id": "general"}, callback=True)

    empty_ack = c.emit(
        "send_message", {"room_id": "general", "content": "   \n\t  "}, callback=True
    )
    assert empty_ack["ok"] is False
    assert empty_ack["code"] == "INVALID_MESSAGE"

    oversized_ack = c.emit(
        "send_message", {"room_id": "general", "content": "x" * 1001}, callback=True
    )
    assert oversized_ack["ok"] is False
    assert oversized_ack["code"] == "INVALID_MESSAGE"


def test_rejects_malformed_payloads_and_invalid_identities(make_socket_client):
    c = make_socket_client()

    # Non-dict payloads
    for bad_payload in ["string", ["list"], 123, None]:
        ack = c.emit("join_room", bad_payload, callback=True)
        assert ack["ok"] is False
        assert ack["code"] == "INVALID_PAYLOAD"

    # Invalid usernames
    for bad_user in ["", "a", "<script>alert(1)</script>", "alice smith", "u" * 33]:
        ack = c.emit("join_room", {"username": bad_user, "room_id": "general"}, callback=True)
        assert ack["ok"] is False
        assert ack["code"] == "INVALID_USERNAME"

    # Invalid room names
    for bad_room in ["", "x", "../etc/passwd", "room with space", "<img src=x>"]:
        ack = c.emit("join_room", {"username": "valid_user", "room_id": bad_room}, callback=True)
        assert ack["ok"] is False
        assert ack["code"] == "INVALID_ROOM"

    # Identity spoofing attempt on same SID
    assert c.emit("join_room", {"username": "alice", "room_id": "general"}, callback=True)["ok"]
    spoof_ack = c.emit("join_room", {"username": "admin", "room_id": "engineering"}, callback=True)
    assert spoof_ack["ok"] is False
    assert spoof_ack["code"] == "JOIN_REJECTED"


def test_rejects_unauthorized_websocket_origin(app):
    from app.extensions import metrics, socketio

    client = socketio.test_client(app, headers={"Origin": "https://evil.example"})
    assert not client.is_connected()
    assert metrics.snapshot()["failed_connections"] == 1


def test_html_script_injection_is_neutralized(make_socket_client):
    c = make_socket_client()
    c.emit("join_room", {"username": "alice", "room_id": "general"}, callback=True)

    payload = "<script>alert('xss')</script>\x00"
    ack = c.emit("send_message", {"room_id": "general", "content": payload}, callback=True)
    assert ack["ok"] is True
    # Null byte stripped, content remains inert data (rendered with textContent in JS)
    assert "\x00" not in ack["message"]["content"]
    assert ack["message"]["content"] == "<script>alert('xss')</script>"

    # Verify frontend JS strictly avoids innerHTML and uses textContent
    js_source = Path(__file__).resolve().parents[1].joinpath("app/static/js/chat.js").read_text()
    assert "innerHTML" not in js_source
    assert "textContent" in js_source


def test_rate_limiting_blocks_message_floods(app, make_socket_client):
    app.extensions["rate_limiter"].configure(max_events=5, window_seconds=10)
    c = make_socket_client()
    c.emit("join_room", {"username": "flooder", "room_id": "general"}, callback=True)

    for idx in range(5):
        ack = c.emit("send_message", {"room_id": "general", "content": f"ok-{idx}"}, callback=True)
        assert ack["ok"] is True

    blocked_ack = c.emit(
        "send_message", {"room_id": "general", "content": "too-fast"}, callback=True
    )
    assert blocked_ack["ok"] is False
    assert blocked_ack["code"] == "RATE_LIMITED"


def test_ip_rate_limiting_persists_across_reconnects(app):
    from app.extensions import socketio

    app.extensions["rate_limiter"].configure(max_events=4, window_seconds=10)
    ip_headers = {"X-Forwarded-For": "198.51.100.42"}

    c1 = socketio.test_client(app, headers=ip_headers)
    c1.emit("join_room", {"username": "reconn_user", "room_id": "general"}, callback=True)
    for idx in range(3):
        assert c1.emit(
            "send_message", {"room_id": "general", "content": f"m1-{idx}"}, callback=True
        )["ok"]
    c1.disconnect()

    # Reconnect from same IP: only 1 remaining slot before IP limit trips
    c2 = socketio.test_client(app, headers=ip_headers)
    try:
        c2.emit("join_room", {"username": "reconn_user", "room_id": "general"}, callback=True)
        assert c2.emit(
            "send_message", {"room_id": "general", "content": "m2-ok"}, callback=True
        )["ok"]
        blocked = c2.emit(
            "send_message", {"room_id": "general", "content": "m2-blocked"}, callback=True
        )
        assert blocked["ok"] is False
        assert blocked["code"] == "RATE_LIMITED"
    finally:
        if c2.is_connected():
            c2.disconnect()
