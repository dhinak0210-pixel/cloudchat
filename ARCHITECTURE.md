# CloudChat System Architecture

## 1. High-Level Overview

CloudChat is a single-instance real-time chat web application built with **Flask**, **Flask-SocketIO**, and **Redis**. It follows a modular layered architecture separating configuration, HTTP routes, WebSocket event handling, server-side connection/room state, validation/security, and Redis persistence.

```
+-----------------------+       WebSocket / HTTP        +------------------------------+
|  Browser Clients      | <---------------------------> |  Gunicorn (gthread, 1 worker)|
|  (HTML5/CSS3/JS +     |                               |  Flask + Flask-SocketIO      |
|   Socket.IO Client)   |                               |  - HTTP Routes (/ /health)   |
+-----------------------+                               |  - Socket.IO Event Handlers  |
                                                        |  - ConnectionManager         |
                                                        |  - Validators & RateLimiter  |
                                                        +--------------+---------------+
                                                                       |
                                                                       | TCP 6379 (internal)
                                                                       v
                                                        +--------------+---------------+
                                                        |  Redis 7 (AOF Enabled)       |
                                                        |  - Bounded Room Msg Lists    |
                                                        |  - Dedup ID Sets / Metadata  |
                                                        |  - Named Docker Volume       |
                                                        +------------------------------+
```

---

## 2. Module Responsibilities & Interfaces

| Module | Responsibility |
| :--- | :--- |
| `app/__init__.py` | Application factory (`create_app`), security headers, structured JSON logging, blueprint and Socket.IO registration |
| `app/config.py` | Environment-driven configuration (`Config`, `TestingConfig`), secret key handling, message/room limits, CORS allowed origins |
| `app/extensions.py` | Shared singleton extensions (`socketio`, `metrics_collector`) initialized via factory |
| `app/validators.py` | Strict validation & sanitization for usernames, room IDs/names, message payloads, and per-SID/IP sliding-window rate limiting |
| `app/connection_manager.py` | Server-authoritative tracking of `sid -> username`, `sid -> set(rooms)`, multi-tab deduplicated online user lists per room, and global online count |
| `app/redis_manager.py` | Redis connection management with retry/backoff, `save_message`, `get_recent_messages` (latest 50), room list metadata, and `ping()` health check |
| `app/events.py` | Socket.IO event handlers (`connect`, `disconnect`, `join_room`, `leave_room`, `send_message`, `request_history`) enforcing membership and returning acks |
| `app/routes/main.py` | Serves `GET /` (`index.html`) |
| `app/routes/health.py` | `GET /health` (liveness), `GET /ready` (Redis ping readiness), `GET /metrics` (token-protected or localhost-restricted operational metrics) |

---

## 3. Socket.IO Event Contract

### Client-to-Server Events

| Event | Payload | Validation & Behavior | Acknowledgement |
| :--- | :--- | :--- | :--- |
| `connect` | `auth`: `{ username }` or query/default | Validates origin; binds optional initial username or waits for `join_room`; increments connection metrics | Socket.IO connect accept/reject |
| `join_room` | `{ username, room_id }` | Validates username & room ID; enforces max room capacity; adds SID to Flask-SocketIO room; broadcasts `user_joined`, `active_users`, and emits `message_history` to caller | `{ ok: true, room_id, username, users }` or `{ ok: false, error }` |
| `leave_room` | `{ room_id }` | Verifies SID is in `room_id`; leaves Flask-SocketIO room; broadcasts `user_left` and updated `active_users` | `{ ok: true, room_id }` or `{ ok: false, error }` |
| `send_message` | `{ room_id, content, client_msg_id? }` | Verifies SID joined `room_id`; checks rate limit, non-empty, max length; generates server `id` & UTC ISO timestamp; persists to Redis; broadcasts `receive_message` to room | `{ ok: true, message }` or `{ ok: false, error }` |
| `request_history` | `{ room_id, limit? }` | Verifies SID joined `room_id`; fetches up to 50 recent messages from Redis; emits `message_history` to caller | `{ ok: true, count }` or `{ ok: false, error }` |

### Server-to-Client Events

| Event | Payload | Target |
| :--- | :--- | :--- |
| `receive_message` | `{ id, room_id, username, content, timestamp, client_msg_id? }` | Joined room (`to=room_id`) |
| `message_history` | `{ room_id, messages: [...] }` | Requesting client (`to=request.sid`) |
| `user_joined` | `{ room_id, username, timestamp }` | Joined room (`to=room_id`) |
| `user_left` | `{ room_id, username, timestamp }` | Joined room (`to=room_id`) |
| `active_users` | `{ room_id, users: [username, ...], count }` | Joined room (`to=room_id`) |
| `error_message` | `{ code, message, event? }` | Requesting client (`to=request.sid`) |

---

## 4. Redis Data Model

- **Room Messages List:** `cloudchat:room:{room_id}:messages` — Redis `LIST` storing JSON-serialized message objects (`RPUSH` + `LTRIM -50 -1`) so each room retains the latest 50 messages in chronological order.
- **Deduplication Key (Optional Retry Guard):** `cloudchat:room:{room_id}:dedup` — Redis `HASH` or bounded `ZSET` / `SET` with TTL (`EXPIRE 300`) mapping `client_msg_id -> message_id` to prevent duplicate persistence when a client retries a send.
- **Known Rooms Set:** `cloudchat:rooms` — Redis `SET` of active/created room IDs so rooms persist across restarts.
- **Persistence:** Redis runs with `--appendonly yes --appendfsync everysec` backed by a named Docker volume (`cloudchat_redis_data`).

---

## 5. Security & Identity Boundary

- **Demo Identity vs. Authenticated Identity:** CloudChat v1 uses a username-only join flow for real-time demonstration purposes. It does **not** authenticate user passwords or provide multi-tenant cryptographic user identity; instead, the server binds the validated username to the active WebSocket session ID (`request.sid`) and strictly enforces server-side room membership so a client cannot spoof another SID's room membership or inject unvalidated payloads.
- **XSS Protection:** All user-supplied text is validated server-side and rendered exclusively via `textContent` on the client (never `innerHTML`).

---

## 6. Future AWS EC2 Deployment Architecture (Prepared IaC Only — Not Provisioned)

```
Internet -> EC2 Security Group (80/443 only; optional restricted SSH)
         -> Nginx Reverse Proxy (TLS termination + WebSocket Upgrade headers)
         -> Docker Compose: Flask-SocketIO (127.0.0.1:5000) -> Redis (internal network)
         -> Encrypted EBS GP3 Volume (Docker named volume persistence)
```
