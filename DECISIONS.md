# CloudChat Architecture & Engineering Decisions Log

## ADR-001: Use `threading` + `simple-websocket` + Gunicorn `gthread` instead of `eventlet`
- **Status:** Accepted (Stage 0)
- **Context:** CloudChat runs on Python 3.14.4 locally and `python:3.12-slim` in Docker. `eventlet` is deprecated and suffers from SSL/asyncio incompatibilities on Python 3.12+.
- **Decision:** Configure `Flask-SocketIO` with `async_mode="threading"` and `simple-websocket==1.1.0`, served in production/Docker via `gunicorn --worker-class gthread --workers 1 --threads 100`.
- **Consequences:** Single-process in-memory `ConnectionManager` stays consistent across all concurrent threads, real WebSockets work out-of-the-box, and there is zero monkeypatching fragility.

## ADR-002: Vendor Socket.IO Client JS Locally (Zero External Runtime Dependency)
- **Status:** Accepted (Stage 0)
- **Context:** Relying solely on a third-party CDN for `socket.io.min.js` can break offline local demos or introduce supply-chain/CSP friction.
- **Decision:** Bundle or serve the compatible Socket.IO v4 client cleanly alongside static assets (or fallback), ensuring strict Content-Security-Policy (`script-src 'self'`) works without external script execution.
- **Consequences:** Stronger CSP (`script-src 'self'`), works completely offline in Docker, and eliminates external CDN availability risks.

## ADR-003: Bounded Redis Lists (`LTRIM -50 -1`) + Short-TTL Client Message ID Deduplication
- **Status:** Accepted (Stage 0)
- **Context:** Requirement specifies keeping the latest 50 messages per room and preventing accidental duplicate messages on client retries.
- **Decision:** Store each room's message history in a Redis `LIST` trimmed to the last 50 items, and track optional `client_msg_id` values in a short-lived Redis hash/key (`EXPIRE 300`) so retried `send_message` calls return the existing persisted message instead of appending a duplicate.
- **Consequences:** Constant memory per room (`O(50)`), chronological retrieval via `LRANGE`, and idempotent retry handling.

## ADR-004: Strict Zero-Cost AWS Policy (IaC Validation Only)
- **Status:** Accepted (Stage 0)
- **Context:** Project rules mandate an exact ₹0 budget and prohibit launching EC2 instances, NAT Gateways, ALBs, or running `terraform apply`.
- **Decision:** Author complete Terraform configurations (`infrastructure/terraform/*.tf`), Nginx TLS proxy configs, and deployment scripts, but restrict verification strictly to `terraform fmt -check` and `terraform validate`, with `deploy.yml` disabled by default behind manual `workflow_dispatch` and explicit approval gates.
- **Consequences:** Full interview-ready AWS IaC portfolio with guaranteed ₹0 cloud spend.
