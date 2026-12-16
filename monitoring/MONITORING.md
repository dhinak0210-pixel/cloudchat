# CloudChat Monitoring & Observability Guide

## 1. Local Monitoring (Zero-Cost Active)

CloudChat prioritizes free, local-first observability without external paid monitoring agents:

### Structured JSON Application Logs
- Configured in `app/__init__.py` (`JsonFormatter`) and output to `stdout`/`stderr` (captured by `docker compose logs`).
- Every log record emits UTC `timestamp`, `level`, `logger`, `message`, and structured metadata (`sid`, `room_id`, `operation`, `attempt`).
- **Privacy & Secret Safety:** Message text, user credentials, and Redis passwords are never logged (`_redact_redis_url` masks any password in Redis URLs).

### Health & Readiness Endpoints
- `GET /health` — Application liveness check (`200 OK`).
- `GET /ready` — Verifies Redis connectivity via `PING` (`200 OK` when connected, `503 Service Unavailable` when Redis is unreachable).

### Protected Operational Metrics (`GET /metrics`)
Tracked by thread-safe `MetricsCollector` (`app/extensions.py`):
- `active_connections` (current live WebSocket sessions)
- `total_connections`
- `total_disconnections`
- `failed_connections` (origin rejections / failed handshakes)
- `messages_sent`
- `messages_received`
- `redis_errors`
- `application_errors`
- `rate_limited_events`
- `redis_available` (boolean live ping)
- `uptime_seconds` & `started_at_utc`

**Access Control:**
- When `METRICS_TOKEN` is configured, callers must supply `Authorization: Bearer <METRICS_TOKEN>` (validated with `hmac.compare_digest`).
- When `METRICS_TOKEN` is empty, `/metrics` is restricted to loopback addresses (`127.0.0.1`, `::1`) and Nginx blocks external `/metrics` requests (`403 Forbidden`).

---

## 2. CloudWatch Preparation (Disabled by Default)

`monitoring/cloudwatch-config.json` provides a ready-to-use Amazon CloudWatch Agent configuration for future EC2 deployments.

> **Cost Guardrail:** CloudWatch log ingestion, log storage, and custom metrics incur charges beyond AWS Free Tier limits. CloudWatch integration is **disabled by default** (`enabled_by_default: false`, omitted from EC2 `user_data` and IAM policies) and must remain disabled unless zero cost is explicitly verified or a budget is approved.
