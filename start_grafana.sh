#!/bin/bash
set -euo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DOCKER_DESKTOP_BIN="/Applications/Docker.app/Contents/Resources/bin"
if [[ -x "$DOCKER_DESKTOP_BIN/docker" ]]; then
  export PATH="$DOCKER_DESKTOP_BIN:$PATH"
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker Desktop is not installed. Install and start it, then retry." >&2
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "Docker Desktop is installed but its engine is not running. Start Docker Desktop and retry." >&2
  exit 1
fi

cd "$PROJECT_DIR"
docker compose up -d
printf '\nGrafana:    http://localhost:3000\nPrometheus: http://localhost:9090\n'
printf 'InfluxDB:   http://localhost:8086\n'
printf 'Grafana login: admin / password from .env (demo default: stapler-demo-change-me)\n'
