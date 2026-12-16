"""Server-authoritative connection and multi-tab room membership manager."""

from __future__ import annotations

import threading
from collections import defaultdict


class ConnectionManager:
    """Tracks active WebSocket sessions, bound usernames, and room memberships."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._sid_user: dict[str, str] = {}
        self._sid_rooms: dict[str, set[str]] = defaultdict(set)
        self._room_users: dict[str, dict[str, set[str]]] = defaultdict(
            lambda: defaultdict(set)
        )
        self._connected_sids: set[str] = set()

    def reset(self) -> None:
        """Clear all connection state (intended for test isolation)."""
        with self._lock:
            self._sid_user.clear()
            self._sid_rooms.clear()
            self._room_users.clear()
            self._connected_sids.clear()

    def register_connection(self, sid: str) -> None:
        """Record a new connected Socket.IO session ID."""
        with self._lock:
            self._connected_sids.add(sid)

    def get_active_connection_count(self) -> int:
        """Return the number of currently connected Socket.IO sessions."""
        with self._lock:
            return len(self._connected_sids)

    def get_username(self, sid: str) -> str | None:
        """Return the server-bound username for a session, if set."""
        with self._lock:
            return self._sid_user.get(sid)

    def is_in_room(self, sid: str, room_id: str) -> bool:
        """Verify whether the given session is currently a member of room_id."""
        with self._lock:
            return room_id in self._sid_rooms.get(sid, set())

    def get_rooms_for_sid(self, sid: str) -> list[str]:
        """Return sorted room IDs joined by the given session."""
        with self._lock:
            return sorted(self._sid_rooms.get(sid, set()))

    def get_room_users(self, room_id: str) -> list[str]:
        """Return deduplicated sorted usernames currently present in room_id."""
        with self._lock:
            users_map = self._room_users.get(room_id, {})
            return sorted(user for user, sids in users_map.items() if sids)

    def join_room(
        self, sid: str, username: str, room_id: str, max_users: int = 50
    ) -> tuple[bool, str, bool, list[str]]:
        """Bind username to session and add session to room_id.

        Returns:
            (ok, error_message, newly_visible_user_in_room, sorted_room_users)
        """
        with self._lock:
            self._connected_sids.add(sid)
            existing_user = self._sid_user.get(sid)
            if existing_user is not None and existing_user != username:
                return (
                    False,
                    "Session is already bound to a different username.",
                    False,
                    self.get_room_users(room_id),
                )

            room_map = self._room_users[room_id]
            active_user_count = sum(1 for sids in room_map.values() if sids)
            already_present = username in room_map and bool(room_map[username])

            if not already_present and active_user_count >= max_users:
                return (
                    False,
                    f"Room '{room_id}' has reached its capacity limit ({max_users} users).",
                    False,
                    self.get_room_users(room_id),
                )

            self._sid_user[sid] = username
            self._sid_rooms[sid].add(room_id)
            room_map[username].add(sid)

            newly_visible = not already_present
            return True, "", newly_visible, self.get_room_users(room_id)

    def leave_room(
        self, sid: str, room_id: str
    ) -> tuple[bool, str, str | None, bool, list[str]]:
        """Remove a session from room_id.

        Returns:
            (ok, error_message, username, fully_departed_from_room, sorted_room_users)
        """
        with self._lock:
            if room_id not in self._sid_rooms.get(sid, set()):
                return False, f"You are not a member of room '{room_id}'.", None, False, []

            username = self._sid_user.get(sid)
            self._sid_rooms[sid].discard(room_id)

            fully_departed = False
            if username is not None:
                room_map = self._room_users.get(room_id)
                if room_map and username in room_map:
                    room_map[username].discard(sid)
                    if not room_map[username]:
                        del room_map[username]
                        fully_departed = True
                if room_map is not None and not room_map:
                    self._room_users.pop(room_id, None)

            return True, "", username, fully_departed, self.get_room_users(room_id)

    def unregister_connection(
        self, sid: str
    ) -> tuple[str | None, list[tuple[str, bool, list[str]]]]:
        """Remove a disconnected session from all rooms.

        Returns:
            (username, list of (room_id, fully_departed, remaining_users))
        """
        with self._lock:
            self._connected_sids.discard(sid)
            rooms = list(self._sid_rooms.pop(sid, set()))
            username = self._sid_user.pop(sid, None)
            departures: list[tuple[str, bool, list[str]]] = []

            for room_id in rooms:
                fully_departed = False
                room_map = self._room_users.get(room_id)
                if room_map and username is not None and username in room_map:
                    room_map[username].discard(sid)
                    if not room_map[username]:
                        del room_map[username]
                        fully_departed = True
                if room_map is not None and not room_map:
                    self._room_users.pop(room_id, None)
                departures.append((room_id, fully_departed, self.get_room_users(room_id)))

            return username, departures
