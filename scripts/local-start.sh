#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"
echo "Starting CloudChat (Flask-SocketIO + Redis) via Docker Compose..."
docker compose up -d --build
echo "Waiting for service health..."
sleep 3
docker compose ps
echo "CloudChat is available at http://localhost:5000"
