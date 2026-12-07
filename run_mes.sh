#!/bin/bash
set -euo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${MES_PYTHON:-python3}"

if [[ -f "$PROJECT_DIR/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$PROJECT_DIR/.env"
  set +a
fi

if command -v curl >/dev/null 2>&1 && curl -fsS --max-time 1 http://127.0.0.1:8000/metrics >/dev/null 2>&1; then
  echo "Stapler MES is already running (metrics: http://localhost:8000/metrics)."
  echo "Use the existing MES window, or close it before starting a new copy."
  exit 0
fi

cd "$PROJECT_DIR"
exec "$PYTHON" "$PROJECT_DIR/mes_hmi.py"
