# CloudChat

**CloudChat** is an enterprise-style real-time chat application built with **Flask**, **Flask-SocketIO**, **Redis**, **Docker**, **GitHub Actions**, and **Terraform** under a strict **₹0 budget**.

---

## 1. Project Introduction

CloudChat demonstrates how to design, secure, test, containerize, and prepare a production-oriented real-time WebSocket application for cloud deployment without incurring any cloud expenses. It pairs a single-process threaded Gunicorn + Flask-SocketIO backend with Redis AOF persistence and a clean responsive browser UI.

---

## 2. Features

- **Instant Real-Time Messaging:** Sub-second WebSocket delivery via Socket.IO v4.
- **Room Creation & Switching:** Create or join validated rooms (`#general`, `#engineering`, `#random`, or custom rooms) with strict server-side room isolation.
- **Online User Presence:** Live room member list with multi-tab deduplication (closing one browser tab keeps the user online if another tab remains open).
- **Persistent Message History:** Stores and serves the latest **50 messages per room** in Redis with AOF persistence across app and container restarts.
- **Idempotent Retries:** Optional `client_msg_id` deduplication prevents duplicate messages on network retries.
- **Automatic Reconnection:** Reconnects after transient network interruptions without duplicating event listeners.
- **Security Hardening:** Origin checks, input validation, `textContent` XSS defense, Content Security Policy headers, and sliding-window rate limiting.
- **Operational Visibility:** `/health`, `/ready`, protected `/metrics`, and structured JSON logs.

---

## 3. Technology Stack

- **Backend:** Python 3.12 / 3.14, Flask `3.1.3`, Flask-SocketIO `5.7.3`, python-socketio `5.20.0`, simple-websocket `1.1.0`, Gunicorn `27.0.1` (`gthread`), Redis client `8.2.1`
- **Frontend:** HTML5, CSS3, Vanilla ES6 JavaScript, vendored Socket.IO client `4.8.1`
- **Storage:** Redis `7-alpine` (`7.4.12`) with AOF (`appendonly yes`)
- **DevOps & QA:** Docker, Docker Compose, GitHub Actions, Pytest `9.2.0`, Ruff `0.15.10`, Bandit `1.9.4`, `pip-audit` `2.10.1`, Trivy
- **Cloud IaC (Prepared Only):** Terraform `>= 1.9.0` (`hashicorp/aws ~> 5.0`), Nginx reverse proxy with TLS

See [TECH_STACK.md](TECH_STACK.md) for rationale behind every dependency version.

---

## 4. Architecture

```
Browser (HTML5 + CSS3 + JS Socket.IO)
   |  WebSocket / HTTP
   v
Gunicorn (gthread, 1 worker, 100 threads)
   ├── Flask HTTP Routes (/, /api/rooms, /health, /ready, /metrics)
   ├── Flask-SocketIO Event Handlers (join_room, leave_room, send_message, request_history)
   ├── ConnectionManager (server-authoritative SID -> username & room membership)
   └── Validators & SlidingWindowRateLimiter
   |
   v  Internal Docker Network (TCP 6379)
Redis 7 (AOF enabled, named Docker volume `cloudchat_redis_data`)
```

Full module contracts and Socket.IO event schemas are documented in [ARCHITECTURE.md](ARCHITECTURE.md).

---

## 5. Folder Structure

```text
CloudChat/
├── app/
│   ├── __init__.py              # Flask factory, JSON logging, security headers
│   ├── config.py                # Environment-driven configuration
│   ├── extensions.py            # SocketIO & thread-safe MetricsCollector
│   ├── events.py                # Socket.IO handlers & validation enforcement
│   ├── connection_manager.py    # Multi-tab user presence & room membership
│   ├── redis_manager.py         # Redis retry logic, bounded 50-msg lists, dedup
│   ├── validators.py            # Input validation, sanitization, rate limiter
│   ├── routes/
│   │   ├── main.py              # GET / and GET /api/rooms
│   │   └── health.py            # GET /health, /ready, protected /metrics
│   ├── templates/index.html     # Responsive UI shell & identity modal
│   └── static/
│       ├── css/style.css        # Responsive 3-column dark slate layout
│       └── js/                  # chat.js + vendored socket.io.min.js
├── tests/                       # Pytest unit, socket, room, Redis & security tests
├── infrastructure/
│   ├── terraform/               # Static-validated AWS EC2 IaC (NOT provisioned)
│   ├── nginx/cloudchat.conf     # TLS + WebSocket reverse proxy config
│   └── AWS_DEPLOYMENT_GUIDE.md  # Future cloud guide & cost breakdown
├── monitoring/                  # CloudWatch config (disabled) & monitoring guide
├── scripts/                     # local-start.sh, local-stop.sh, health-check.sh, deploy-ec2.sh
├── .github/workflows/           # ci.yml, docker-build.yml, deploy.yml
├── Dockerfile                   # Non-root python:3.12-slim container
├── docker-compose.yml           # Web + Redis AOF + named volume + healthchecks
├── requirements.txt             # Pinned runtime packages
├── requirements-dev.txt         # Pinned QA & security packages
├── wsgi.py                      # Gunicorn / local runner entrypoint
├── SECURITY.md                  # Threat model & demo vs auth identity boundary
└── COST_CONTROL.md              # Strict ₹0 policy & deployment safety gate
```

---

## 6. Prerequisites (Ubuntu / Linux)

- Python 3.10+ (`python3-venv`, `pip`)
- Docker Engine & Docker Compose v2 (`docker compose`)
- Git
- Optional for IaC checks: Terraform `>= 1.9.0`
- Optional for container CVE scanning: Trivy

---

## 7. Installation Instructions

```bash
# 1. Navigate to the project root
cd /home/dhina/CloudChat

# 2. Create an isolated Python virtual environment
python3 -m venv .venv

# 3. Install pinned runtime and QA dependencies into .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
```

- `python3 -m venv .venv`: Creates a project-local Python environment so system packages are untouched.
- `pip install -r ...`: Installs exact pinned versions from `requirements.txt` and `requirements-dev.txt`.

---

## 8. Environment Configuration

```bash
# Copy the example environment file to .env (ignored by Git)
cp .env.example .env

# Generate a strong random SECRET_KEY for local/production sessions
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Edit `.env` and paste the generated value into `SECRET_KEY=`. Never commit `.env` or real secrets to version control.

---

## 9. Running Locally (Python + Docker Redis)

```bash
# 1. Start an isolated local Redis container with AOF persistence
docker run -d --name cloudchat-local-redis -p 127.0.0.1:6379:6379 \
  -v cloudchat_local_redis:/data redis:7-alpine \
  redis-server --appendonly yes --appendfsync everysec

# 2. Start CloudChat with Gunicorn (gthread + WebSocket support)
.venv/bin/gunicorn --worker-class gthread --workers 1 --threads 100 \
  --bind 127.0.0.1:5000 wsgi:app
```

- `docker run -d ... redis:7-alpine`: Runs Redis bound only to `127.0.0.1` so it is not exposed on your LAN.
- `gunicorn --worker-class gthread --workers 1 --threads 100`: Uses a single process (keeping in-memory room presence unified) with 100 threads for concurrent WebSocket connections.

Open **http://localhost:5000** in your browser.

---

## 10. Running Using Docker (Recommended)

```bash
# Start both Flask-SocketIO and Redis containers in the background
bash scripts/local-start.sh

# Verify container status and /health + /ready endpoints
bash scripts/health-check.sh

# View structured JSON logs
docker compose logs -f

# Stop containers cleanly WITHOUT deleting persisted Redis messages
bash scripts/local-stop.sh
```

- `docker compose up -d --build`: Builds the non-root `cloudchat:local` image and starts `cloudchat-redis` and `cloudchat-web` after healthchecks pass.
- `docker compose down`: Stops and removes containers while **preserving** the `cloudchat_redis_data` named volume. Never run `docker compose down -v` unless you intentionally want to wipe chat history.

---

## 11. Running Tests & Quality Checks

Run tests against an isolated Redis database (`DB 15` via `TEST_REDIS_URL`) so local chat data is untouched:

```bash
# 1. Start a temporary isolated Redis container for testing (if Redis isn't already on 6379)
docker run -d --name cloudchat-test-redis -p 127.0.0.1:6379:6379 redis:7-alpine

# 2. Run Pytest suite (unit, Socket.IO, 5-client concurrency, Redis, security)
TEST_REDIS_URL=redis://localhost:6379/15 .venv/bin/pytest -v

# 3. Run linter, security scanner, and dependency CVE audit
.venv/bin/ruff check app tests wsgi.py
.venv/bin/bandit -r app wsgi.py
.venv/bin/pip-audit -r requirements.txt

# 4. Clean up the temporary test Redis container
docker rm -f cloudchat-test-redis
```

---

## 12. GitHub Actions Explanation

Workflows in `.github/workflows/`:

- **`ci.yml`:** Runs on push/PR to `main`. Starts a `redis:7-alpine` service container, runs Python compilation, Ruff, Bandit, `pip-audit`, Pytest, Docker build, Compose validation, and static `terraform fmt`/`validate`. Uses `concurrency` cancellation to conserve runner minutes.
- **`docker-build.yml`:** Builds the Docker image and scans it with Trivy for `HIGH`/`CRITICAL` vulnerabilities. Pushing to GHCR is disabled unless `vars.ENABLE_GHCR_PUBLISH == 'true'`.
- **`deploy.yml`:** Manual `workflow_dispatch` only, gated behind `ENABLE_AWS_DEPLOYMENT == 'true'`, explicit confirmation string, `production` Environment approval, and GitHub OIDC (no static AWS keys).

---

## 13. Redis Persistence Explanation

Each room stores its latest **50 messages** in a Redis list (`cloudchat:room:<room_id>:messages`) via atomic `RPUSH` + `LTRIM -50 -1`. Retried messages carrying a `client_msg_id` are deduplicated using a 300-second TTL hash (`cloudchat:room:<room_id>:dedup`). Redis runs with `--appendonly yes --appendfsync everysec` backed by the named Docker volume `cloudchat_redis_data`, ensuring messages survive both Flask restarts and Redis container restarts.

---

## 14. AWS Architecture Explanation (Prepared IaC Only)

Terraform files in `infrastructure/terraform/` define a single-EC2 architecture (`Nginx TLS -> Flask-SocketIO -> Redis -> Encrypted EBS`) using IMDSv2, SSM Session Manager instead of open SSH, and private Flask/Redis ports. **Zero AWS resources have been provisioned** (`terraform apply` was never executed). See [infrastructure/AWS_DEPLOYMENT_GUIDE.md](infrastructure/AWS_DEPLOYMENT_GUIDE.md).

---

## 15. Monitoring

- **Liveness:** `GET /health` returns HTTP `200`.
- **Readiness:** `GET /ready` pings Redis and returns `200` (connected) or `503` (unavailable).
- **Protected Metrics:** `GET /metrics` exposes connection counts, message counts, rate-limit hits, Redis errors, and uptime (restricted to loopback or Bearer `METRICS_TOKEN`).
- **CloudWatch:** `monitoring/cloudwatch-config.json` is prepared for future use and **disabled by default** to preserve ₹0 cost.

---

## 16. Security Considerations

- **Demo Identity:** The username-only screen identifies chat sessions for demos; it is not password-authenticated identity. See [SECURITY.md](SECURITY.md) for the full threat model and production auth upgrade path.
- **XSS & Injection:** All dynamic text renders via `textContent` on the client, backed by `Content-Security-Policy: script-src 'self'`.
- **Non-Root Container:** `Dockerfile` runs as UID `10001` (`cloudchat`), and Redis is isolated inside `cloudchat_net`.

---

## 17. Cost Considerations

- **Current Spend:** **₹0.00 / $0.00**.
- **Strict Zero-Cost Policy:** No EC2, ALB, NAT Gateway, Elastic IP, RDS, ElastiCache, or paid CloudWatch resources exist. Review [COST_CONTROL.md](COST_CONTROL.md) before authorizing any future cloud deployment.

---

## 18. Troubleshooting

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| `GET /ready` returns `503` | Redis container is down or `REDIS_URL` is wrong | Run `docker compose ps` and check `REDIS_URL` |
| Port `5000` or `6379` already in use | Another local container/service occupies the port | Stop conflicting process (`docker ps`) before starting |
| WebSocket rejected on connect | Browser `Origin` missing from `CORS_ALLOWED_ORIGINS` | Add your URL (e.g. `http://localhost:5000`) to `CORS_ALLOWED_ORIGINS` |
| `/metrics` returns `403 Forbidden` | Request is non-loopback or missing `METRICS_TOKEN` | Access from `127.0.0.1` or pass `Authorization: Bearer <token>` |

---

## 19. Screenshots

*(Run `bash scripts/local-start.sh`, open `http://localhost:5000` on desktop and mobile viewports, and capture UI screenshots here if showcasing in a portfolio repository.)*

---

## 20. Future Improvements

- Add password-based or OIDC/OAuth2 user authentication with Argon2id hashing.
- Add Redis Pub/Sub adapter (`message_queue=REDIS_URL`) to scale horizontally across multiple Gunicorn workers or ECS/EC2 nodes.
- Add typing indicators, message search, and optional file/image attachments stored in S3 with presigned URLs.
