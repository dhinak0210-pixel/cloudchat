"""Socket.IO connection lifecycle, messaging, history, and multi-tab tests."""

from __future__ import annotations


def _events_by_name(received: list[dict], name: str) -> list[dict]:
    return [ev for ev in received if ev["name"] == name]


def test_connect_join_send_and_leave_lifecycle(app, make_socket_client):
    alice = make_socket_client()
    bob = make_socket_client()
    assert alice.is_connected()
    assert bob.is_connected()

    ack_a = alice.emit("join_room", {"username": "alice", "room_id": "general"}, callback=True)
    assert ack_a["ok"] is True
    assert ack_a["users"] == ["alice"]

    ack_b = bob.emit("join_room", {"username": "bob", "room_id": "general"}, callback=True)
    assert ack_b["ok"] is True
    assert ack_b["users"] == ["alice", "bob"]

    # Clear initial join notifications
    alice.get_received()
    bob.get_received()

    send_ack = alice.emit(
        "send_message",
        {"room_id": "general", "content": "Hello team!", "client_msg_id": "cid-1"},
        callback=True,
    )
    assert send_ack["ok"] is True
    msg = send_ack["message"]
    assert msg["username"] == "alice"
    assert msg["room_id"] == "general"
    assert msg["content"] == "Hello team!"
    assert "id" in msg and "timestamp" in msg

    bob_msgs = _events_by_name(bob.get_received(), "receive_message")
    assert len(bob_msgs) == 1
    assert bob_msgs[0]["args"][0]["content"] == "Hello team!"

    # Retry with same client_msg_id must deduplicate and not re-broadcast
    retry_ack = alice.emit(
        "send_message",
        {"room_id": "general", "content": "Hello team!", "client_msg_id": "cid-1"},
        callback=True,
    )
    assert retry_ack["ok"] is True
    assert retry_ack["duplicate"] is True
    assert retry_ack["message"]["id"] == msg["id"]
    assert _events_by_name(bob.get_received(), "receive_message") == []

    # Request history explicitly
    hist_ack = bob.emit("request_history", {"room_id": "general", "limit": 10}, callback=True)
    assert hist_ack["ok"] is True
    assert hist_ack["count"] == 1
    hist_events = _events_by_name(bob.get_received(), "message_history")
    assert len(hist_events) == 1
    assert hist_events[0]["args"][0]["messages"][0]["content"] == "Hello team!"

    # Leave room
    leave_ack = alice.emit("leave_room", {"room_id": "general"}, callback=True)
    assert leave_ack["ok"] is True
    bob_events = bob.get_received()
    assert len(_events_by_name(bob_events, "user_left")) == 1
    assert _events_by_name(bob_events, "active_users")[-1]["args"][0]["users"] == ["bob"]


def test_multi_tab_same_user_presence_stability(make_socket_client):
    tab1 = make_socket_client()
    tab2 = make_socket_client()
    observer = make_socket_client()

    observer.emit("join_room", {"username": "observer", "room_id": "engineering"}, callback=True)
    tab1.emit("join_room", {"username": "alice", "room_id": "engineering"}, callback=True)
    observer.get_received()

    # Second tab joins as same user: no duplicate user in active_users, no duplicate user_joined
    ack2 = tab2.emit("join_room", {"username": "alice", "room_id": "engineering"}, callback=True)
    assert ack2["users"] == ["alice", "observer"]
    obs_events = observer.get_received()
    assert _events_by_name(obs_events, "user_joined") == []

    # Closing first tab keeps Alice online because tab2 is still active
    tab1.disconnect()
    obs_after_tab1 = observer.get_received()
    assert _events_by_name(obs_after_tab1, "user_left") == []
    assert _events_by_name(obs_after_tab1, "active_users")[-1]["args"][0]["users"] == [
        "alice",
        "observer",
    ]

    # Closing second tab emits user_left and removes Alice
    tab2.disconnect()
    obs_after_tab2 = observer.get_received()
    assert len(_events_by_name(obs_after_tab2, "user_left")) == 1
    assert _events_by_name(obs_after_tab2, "active_users")[-1]["args"][0]["users"] == ["observer"]


def test_reconnection_recovers_history(make_socket_client):
    c1 = make_socket_client()
    c1.emit("join_room", {"username": "reconnector", "room_id": "general"}, callback=True)
    c1.emit("send_message", {"room_id": "general", "content": "Before disconnect"}, callback=True)
    c1.disconnect()

    c2 = make_socket_client()
    c2.emit("join_room", {"username": "reconnector", "room_id": "general"}, callback=True)
    events = c2.get_received()
    hist_events = _events_by_name(events, "message_history")
    assert len(hist_events) == 1
    assert hist_events[0]["args"][0]["messages"][0]["content"] == "Before disconnect"
