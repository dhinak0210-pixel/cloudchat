# CloudChat Development Plan

## 1. Mission & Strict Zero-Cost Policy

Build **CloudChat**, an enterprise-style real-time chat application with Flask, Flask-SocketIO, Redis persistence, responsive frontend UI, automated test suite, Docker containerization, GitHub Actions CI/CD, and validated AWS EC2 Terraform infrastructure-as-code—while maintaining a **strict ₹0 budget**.

- **Zero-Cost Guarantee:** No AWS resources are provisioned (`terraform apply` and `terraform destroy` are strictly prohibited). All runtime verification happens locally using Python virtual environments and local Docker containers.
- **No Placeholders:** Every required feature, validator, handler, test, and workflow must be complete and verified with real command output.

---

## 2. Six-Agent Engineering Organization

| Agent | Role | Primary Ownership |
| :--- | :--- | :--- |
| **Agent 1** | Project Architect | Architecture, folder structure, module contracts, `DEVELOPMENT_PLAN.md`, `ARCHITECTURE.md`, `TASK_TRACKER.md`, `DECISIONS.md` |
| **Agent 2** | Python Backend Engineer | Flask factory, Flask-SocketIO events, room & connection management, Redis persistence, health/readiness/metrics endpoints |
| **Agent 3** | Frontend Engineer | `index.html`, `style.css`, `chat.js`, Socket.IO client state, XSS-safe DOM updates, responsive layout |
| **Agent 4** | DevOps Engineer | `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `.github/workflows/*`, `scripts/*` |
| **Agent 5** | AWS Cloud Engineer | `infrastructure/terraform/*`, Nginx/TLS deployment scripts & guides, `monitoring/cloudwatch-config.json` (IaC validation only) |
| **Agent 6** | QA and Security Engineer | `tests/*`, Ruff, Bandit, dependency audit, Trivy container scan, `SECURITY.md`, final audit & QA reports |

---

## 3. Staged Execution Roadmap

| Stage | Title | Lead Agent(s) | Exit Criteria |
| :--- | :--- | :--- | :--- |
| **Stage 0** | Environment Inspection | Agent 1 | OS, Python, Git, Docker, Compose, Terraform, Ruff, Pytest, Trivy inspected; Redis Docker check passed; planning docs created; missing tool install permission requested |
| **Stage 1** | Architecture & Project Structure | Agent 1 | Exact directory tree created with `LICENSE`, `.gitignore`, `.env.example`, `requirements.txt`, and module skeletons |
| **Stage 2** | Flask Backend | Agent 2 | Flask app factory, `/`, `/health`, `/ready`, `/metrics`, Socket.IO handlers, validators, structured logging |
| **Stage 3** | Redis Persistence | Agent 2, Agent 4 | Local Redis Docker AOF persistence, bounded 50-message lists, restart survival verified |
| **Stage 4** | Frontend Development | Agent 3 | Responsive chat UI, rooms sidebar, online users, timestamps, connection status, XSS-safe `textContent` rendering |
| **Stage 5** | Automated Testing | Agent 6 | Unit, WebSocket, Redis, security, and 5-client integration tests passing via `pytest` |
| **Stage 6** | Docker Containerization | Agent 4 | Non-root `Dockerfile`, `docker-compose.yml` with named volume & healthchecks verified end-to-end |
| **Stage 7** | GitHub & CI/CD | Agent 4, Agent 6 | `.gitignore` verified; `ci.yml`, `docker-build.yml`, `deploy.yml` (manual + disabled AWS by default) created & linted |
| **Stage 8** | AWS EC2 Infrastructure Preparation | Agent 5 | Terraform files, Nginx TLS config, EC2 script, AWS guide created; `terraform fmt -check` and `terraform validate` pass; ₹0 deployed |
| **Stage 9** | Security Audit | Agent 6 | `SECURITY.md` and `SECURITY_AUDIT_REPORT.md` documenting validation, origin checks, XSS, rate limiting, auth boundaries |
| **Stage 10** | Monitoring | Agent 2, Agent 5 | Local metrics tracking, structured JSON logs, protected metrics endpoint, disabled CloudWatch config |
| **Stage 11** | Final Quality Assurance | Agent 6 | Full re-run of compile, Ruff, Bandit, Pytest, Docker, Terraform; `FINAL_TEST_REPORT.md`, `DEPLOYMENT_READINESS.md`, `COST_AUDIT.md`, `README.md` |
