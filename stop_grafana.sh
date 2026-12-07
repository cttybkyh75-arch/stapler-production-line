#!/bin/bash
set -euo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DOCKER_DESKTOP_BIN="/Applications/Docker.app/Contents/Resources/bin"
if [[ -x "$DOCKER_DESKTOP_BIN/docker" ]]; then
  export PATH="$DOCKER_DESKTOP_BIN:$PATH"
fi
cd "$PROJECT_DIR"
docker compose down
