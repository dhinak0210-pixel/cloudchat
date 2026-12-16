"""Room isolation, unauthorized actions, capacity, and 5-client concurrency tests."""

from __future__ import annotations


def _messages(received: list[dict]) -> list[dict]:
    return [ev["args"][0] for ev in received if ev["name"] == "receive_message"]


def test_room_isolation_between_rooms(make_socket_client):
    alpha_client = make_socket_client()
    beta_client = make_socket_client()

    alpha_client.emit(
        "join_room", {"username": "alpha_user", "room_id": "room-alpha"}, callback=True
    )
    beta_client.emit(
        "join_room", {"username": "beta_user", "room_id": "room-beta"}, callback=True
    )
    alpha_client.get_received()
    beta_client.get_received()

    alpha_client.emit(
        "send_message",
        {"room_id": "room-alpha", "content": "Secret alpha update"},
        callback=True,
    )

    assert len(_messages(alpha_client.get_received())) == 1
    assert _messages(beta_client.get_received()) == []


def test_unauthorized_room_operations_rejected(make_socket_client):
    client = make_socket_client()
    client.emit("join_room", {"username": "alice", "room_id": "general"}, callback=True)
    client.get_received()

    # Attempt sending to a room not joined
    ack_send = client.emit(
        "send_message", {"room_id": "engineering", "content": "Unauthorized"}, callback=True
    )
    assert ack_send["ok"] is False
    assert ack_send["code"] == "NOT_IN_ROOM"

    # Attempt requesting history for a room not joined
    ack_hist = client.emit("request_history", {"room_id": "engineering"}, callback=True)
    assert ack_hist["ok"] is False
    assert ack_hist["code"] == "NOT_IN_ROOM"

    # Attempt leaving a room not joined
    ack_leave = client.emit("leave_room", {"room_id": "engineering"}, callback=True)
    assert ack_leave["ok"] is False
    assert ack_leave["code"] == "NOT_IN_ROOM"


def test_room_capacity_limit_enforced(app, make_socket_client):
    app.config["MAX_USERS_PER_ROOM"] = 2
    c1 = make_socket_client()
    c2 = make_socket_client()
    c3 = make_socket_client()

    assert c1.emit("join_room", {"username": "u1", "room_id": "small-room"}, callback=True)["ok"]
    assert c2.emit("join_room", {"username": "u2", "room_id": "small-room"}, callback=True)["ok"]
    ack3 = c3.emit("join_room", {"username": "u3", "room_id": "small-room"}, callback=True)
    assert ack3["ok"] is False
    assert ack3["code"] == "JOIN_REJECTED"


def test_five_simultaneous_clients_across_multiple_rooms(make_socket_client):
    # 3 clients in room-one, 2 clients in room-two
    clients_r1 = [make_socket_client() for _ in range(3)]
    clients_r2 = [make_socket_client() for _ in range(2)]

    for idx, c in enumerate(clients_r1):
        ack = c.emit(
            "join_room", {"username": f"r1_user_{idx}", "room_id": "room-one"}, callback=True
        )
        assert ack["ok"] is True

    for idx, c in enumerate(clients_r2):
        ack = c.emit(
            "join_room", {"username": f"r2_user_{idx}", "room_id": "room-two"}, callback=True
        )
        assert ack["ok"] is True

    for c in clients_r1 + clients_r2:
        c.get_received()

    # Each client sends a message in its own room
    for idx, c in enumerate(clients_r1):
        ack = c.emit(
            "send_message",
            {"room_id": "room-one", "content": f"r1-msg-{idx}"},
            callback=True,
        )
        assert ack["ok"] is True

    for idx, c in enumerate(clients_r2):
        ack = c.emit(
            "send_message",
            {"room_id": "room-two", "content": f"r2-msg-{idx}"},
            callback=True,
        )
        assert ack["ok"] is True

    # Every room-one client receives only the 3 room-one messages
    for c in clients_r1:
        contents = [m["content"] for m in _messages(c.get_received())]
        assert contents == ["r1-msg-0", "r1-msg-1", "r1-msg-2"]

    # Every room-two client receives only the 2 room-two messages
    for c in clients_r2:
        contents = [m["content"] for m in _messages(c.get_received())]
        assert contents == ["r2-msg-0", "r2-msg-1"]
