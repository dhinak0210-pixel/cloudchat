# CloudChat Security Policy & Threat Model

## 1. Identity Model: Demo Identity vs. Authenticated Identity

**Important:** CloudChat v1 uses a **username-only join screen** for low-friction real-time demonstration.

- **What Demo Identity provides:**
  - Server-side binding of a validated display username (`2–32` chars, `[A-Za-z0-9._-]`) to an active WebSocket session ID (`request.sid`).
  - Prevention of mid-session username spoofing on an active SID.
  - Authoritative server-side room membership checks (`ConnectionManager.is_in_room`) so clients cannot send messages or read history from rooms they have not joined.
- **What Demo Identity does NOT provide:**
  - It is **not** cryptographic user authentication or multi-tenant access control. Another user can choose the same display name if no password/OIDC layer is added.
  - **Production Recommendation:** Before internet-facing enterprise deployment, integrate password hashing (`argon2` / `bcrypt`) or OIDC/SSO with signed Flask sessions (`SESSION_COOKIE_HTTPONLY=True`, `SESSION_COOKIE_SECURE=True`, `SESSION_COOKIE_SAMESITE="Lax"`), and persist room ACLs. Never store plaintext passwords.

---

## 2. Implemented Security Controls

| Control | Implementation | Verification |
| :--- | :--- | :--- |
| **Input Validation** | Strict regex & length validation in `app/validators.py` for usernames (`2–32`), room IDs (`2–40`), messages (`1–1000`), and `client_msg_id` | Covered by `tests/test_security.py` |
| **XSS Prevention** | Null/control char stripping server-side; `chat.js` uses `textContent` exclusively (zero `innerHTML` with user data); CSP `script-src 'self'` | Static check + `tests/test_security.py` |
| **WebSocket Origin Check** | `CORS_ALLOWED_ORIGINS` enforced in both `SocketIO(...)` and `connect` handler (`validate_origin`) | `tests/test_security.py` |
| **Room Isolation & AuthZ** | Flask-SocketIO server-side rooms + `ConnectionManager.is_in_room` verification on `send_message`, `request_history`, and `leave_room` | `tests/test_rooms.py` |
| **Rate Limiting** | Thread-safe `SlidingWindowRateLimiter` (`15` messages / `10` seconds per SID by default) | `tests/test_security.py` |
| **Security Headers** | `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, strict `Content-Security-Policy` | `tests/test_routes.py` |
| **Secrets Management** | `.env` excluded in `.gitignore`/`.dockerignore`; runtime `SECRET_KEY` read from env with ephemeral CSPRNG fallback; Redis passwords redacted in logs | Bandit SAST + `.gitignore` |
| **Container Hardening** | Non-root user (`cloudchat`, UID `10001`), `no-new-privileges:true`, minimal `python:3.12-slim` image, Redis not exposed on public host ports | `Dockerfile`, `docker-compose.yml` |
| **Log Sanitization** | Structured JSON logs record event metadata (`sid`, `room_id`) without logging message contents or secrets | `app/__init__.py`, `app/redis_manager.py` |
| **TLS & Reverse Proxy** | Nginx config (`infrastructure/nginx/cloudchat.conf`) enforces HTTPS redirect, TLS 1.2/1.3, HSTS, and blocks external `/metrics` | Static review |

---

## 3. Reporting Security Issues

Do not open public issues with live credentials or exploit payloads against deployed systems. Report vulnerabilities privately to repository maintainers with reproduction steps.
