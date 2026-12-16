#!/usr/bin/env bash
# EC2 Deployment Script for Future Authorized Use Only.
# Do NOT run locally expecting AWS provisioning; this script executes ON the target EC2 host.
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/cloudchat}"

echo "Deploying CloudChat inside ${APP_DIR}..."
cd "$APP_DIR"

if [ ! -f ".env" ]; then
  echo "ERROR: ${APP_DIR}/.env is missing. Create it from .env.example with a strong SECRET_KEY and CORS_ALLOWED_ORIGINS." >&2
  exit 1
fi

echo "Building and starting Docker Compose services..."
docker compose --env-file .env up -d --build

echo "Waiting for CloudChat readiness..."
for attempt in $(seq 1 20); do
  if curl -fsS http://127.0.0.1:5000/ready >/dev/null 2>&1; then
    echo "CloudChat is healthy and ready behind Nginx."
    docker compose ps
    exit 0
  fi
  sleep 2
done

echo "ERROR: CloudChat failed readiness verification." >&2
docker compose logs --tail=40
exit 1
