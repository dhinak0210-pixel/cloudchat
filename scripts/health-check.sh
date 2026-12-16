#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://127.0.0.1:5000}"

echo "Checking liveness: ${BASE_URL}/health"
curl -fsS "${BASE_URL}/health"
echo ""

echo "Checking readiness (Redis): ${BASE_URL}/ready"
curl -fsS "${BASE_URL}/ready"
echo ""

echo "Checking Docker Compose status:"
docker compose ps
