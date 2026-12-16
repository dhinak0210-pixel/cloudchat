# CloudChat Technology Stack & Dependency Selection

All dependencies are open-source, free, and explicitly pinned for reproducible builds across local development, CI/CD, and Docker containers.

---

## 1. Host Environment Inspected (Stage 0)

| Component | Detected Version | Notes |
| :--- | :--- | :--- |
| Operating System | Ubuntu 26.04.1 LTS (Linux `7.0.0-48-generic`, `x86_64`) | Local workstation |
| Python (Host) | `3.14.4` (`pip 26.2.2`, `venv` available) | Virtual environment will isolate project deps |
| Docker | `29.1.3` | Running and accessible |
| Docker Compose | `2.40.3+ds1-0ubuntu1` | Compose v2 CLI |
| Git | `2.53.0` | Ready |
| Terraform | `v1.9.8` | Static `fmt` and `validate` only |
| Ruff | `0.17.6` | Linter & formatter |
| Pytest | `9.1.1` (host) / `9.2.0` (pinned in venv) | Automated test runner |
| Trivy | Installed (`/home/dhina/.local/bin/trivy`) | Container vulnerability scanning |
| GitHub CLI (`gh`) | Installed (`/home/dhina/.local/bin/gh`) | Repository tooling |
| Redis Docker Image | `redis:7-alpine` (`Redis server v=7.4.12`) | Cached locally, verified runnable |
| Python Docker Image | `python:3.12-slim` | Cached locally for reproducible container builds |

---

## 2. Pinned Python Dependencies (`requirements.txt`)

Versions were queried directly from PyPI during Stage 0 (`python3 -m pip index versions`) and selected for Python 3.12+ / 3.14 compatibility without legacy C-extension monkeypatching (`eventlet` is deliberately avoided because it is unmaintained and incompatible with modern Python 3.12+/3.14).

| Package | Pinned Version | Purpose | Selection Rationale |
| :--- | :--- | :--- | :--- |
| `Flask` | `3.1.3` | Web framework & HTTP routes | Latest stable Flask 3.1 release; clean app factory & blueprint support |
| `Flask-SocketIO` | `5.7.3` | WebSocket & Socket.IO server integration | Latest stable 5.x release supporting `threading` + `simple-websocket` |
| `python-socketio` | `5.20.0` | Core Socket.IO protocol engine | Matches `Flask-SocketIO==5.7.3` protocol v5 |
| `python-engineio` | `4.15.3` | Engine.IO transport layer | Compatible Engine.IO v4 transport for `python-socketio==5.20.0` |
| `simple-websocket` | `1.1.0` | Pure-Python WebSocket transport | Enables real WebSockets with Werkzeug dev server and Gunicorn `gthread` on Python 3.12–3.14 |
| `Werkzeug` | `3.1.9` | WSGI utilities & dev server | Latest 3.1.x compatible with `Flask==3.1.3` |
| `redis` | `8.2.1` | Official Redis Python client | Latest stable release supporting Redis 7.4 commands & connection pools |
| `gunicorn` | `27.0.1` | Production WSGI server | Paired with `--worker-class gthread --workers 1 --threads 100` for WebSocket concurrency |

### Development & Security Tooling (`requirements-dev.txt`)

| Package | Pinned Version | Purpose |
| :--- | :--- | :--- |
| `pytest` | `9.2.0` | Unit, integration, WebSocket, and security tests |
| `ruff` | `0.15.0+` / host `0.17.6` | Fast Python linter and style checker |
| `bandit` | `1.9.4` | Static application security testing (SAST) |
| `pip-audit` | `2.10.1` | Dependency CVE vulnerability scanner |

---

## 3. Frontend & Infrastructure Stack

| Layer | Technology | Rationale |
| :--- | :--- | :--- |
| Frontend UI | HTML5, CSS3, Vanilla JS (ES6+) | Zero build-step overhead, fast load, direct `textContent` XSS safety |
| Socket.IO Client | Socket.IO Client `4.8.x` (pinned CDN with SRI or vendored local fallback) | Matches `python-socketio==5.20.0` (Engine.IO v4); vendoring locally removes external CDN failure modes |
| Data Store | Redis `7-alpine` (`7.4.12`) | Fast in-memory lists with AOF durability on Docker named volume |
| Containerization | `python:3.12-slim` + `redis:7-alpine` | Small attack surface, non-root execution, cached locally |
| CI/CD | GitHub Actions | Free tier for public repos / minimal runner footprint |
| Cloud IaC | Terraform (`>= 1.9.0`, AWS provider `~> 5.0`) + Nginx | Static validation only (`fmt`, `validate`) under strict ₹0 policy |
