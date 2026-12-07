#!/bin/bash
set -euo pipefail

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DOCKER_DESKTOP_BIN="/Applications/Docker.app/Contents/Resources/bin"
if [[ -x "$DOCKER_DESKTOP_BIN/docker" ]]; then
  export PATH="$DOCKER_DESKTOP_BIN:$PATH"
fi
if [[ -f "$PROJECT_DIR/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$PROJECT_DIR/.env"
  set +a
fi

GRAFANA_URL="${GRAFANA_URL:-http://127.0.0.1:3000}"
PROMETHEUS_URL="${PROMETHEUS_URL:-http://127.0.0.1:9090}"
INFLUXDB_URL="${INFLUXDB_URL:-http://127.0.0.1:8086}"
GRAFANA_ADMIN_PASSWORD="${GRAFANA_ADMIN_PASSWORD:-stapler-demo-change-me}"
INFLUXDB_ORG="${INFLUXDB_ORG:-stapler}"
INFLUXDB_BUCKET="${INFLUXDB_BUCKET:-stapler}"
INFLUXDB_TOKEN="${INFLUXDB_TOKEN:-stapler-demo-influx-token-change-me}"
export GRAFANA_URL PROMETHEUS_URL INFLUXDB_URL GRAFANA_ADMIN_PASSWORD INFLUXDB_ORG INFLUXDB_BUCKET INFLUXDB_TOKEN

fail() { printf 'FAIL: %s\n' "$1" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || fail "Required command not found: $1"; }
wait_for() {
  local name="$1" url="$2"
  for _ in {1..30}; do
    if curl --silent --show-error --fail --max-time 2 "$url" >/dev/null 2>&1; then
      printf 'PASS: %s is responding\n' "$name"
      return 0
    fi
    sleep 2
  done
  fail "$name did not become ready at $url. Check Docker Compose logs."
}

need docker
need curl
need python3
docker info >/dev/null 2>&1 || fail "Docker engine is not running. Start Docker Desktop, then retry."

if ! curl --silent --show-error --fail --max-time 2 http://127.0.0.1:8000/metrics >/dev/null 2>&1; then
  fail "Stapler HMI metrics endpoint is unavailable. Start the HMI first (VS Code task: Stapler MES: Start HMI)."
fi
printf 'PASS: Stapler HMI metrics endpoint is responding\n'

wait_for "InfluxDB" "$INFLUXDB_URL/health"
wait_for "Prometheus" "$PROMETHEUS_URL/-/healthy"
wait_for "Grafana" "$GRAFANA_URL/api/health"

check_datasource() {
  local uid="$1" name="$2" result
  result="$(curl --silent --show-error --fail --max-time 8 \
    --user "admin:${GRAFANA_ADMIN_PASSWORD}" \
    "$GRAFANA_URL/api/datasources/uid/$uid/health")" || fail "$name data source health request failed; check Grafana login and provisioning."
  printf '%s' "$result" | python3 -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if d.get("status")=="OK" else 1)' \
    || fail "$name data source is not healthy: $result"
  printf 'PASS: Grafana data source %s is healthy\n' "$name"
}
check_datasource stapler-prometheus Prometheus
check_datasource stapler-influxdb InfluxDB

DASHBOARDS="$(curl --silent --show-error --fail --max-time 8 \
  --user "admin:${GRAFANA_ADMIN_PASSWORD}" "$GRAFANA_URL/api/search?type=dash-db")" \
  || fail "Could not read provisioned dashboards from Grafana."
printf '%s' "$DASHBOARDS" | python3 -c 'import json,sys; got={d.get("uid") for d in json.load(sys.stdin)}; want={"stapler-mes-production","stapler-mes-influxdb"}; sys.exit(0 if want <= got else 1)' \
  || fail "One or both Stapler dashboards are missing from Grafana."
printf 'PASS: Prometheus and InfluxDB dashboards are provisioned\n'

TARGETS="$(curl --silent --show-error --fail --max-time 8 "$PROMETHEUS_URL/api/v1/targets?state=active")" \
  || fail "Could not read Prometheus scrape targets."
printf '%s' "$TARGETS" | python3 -c 'import json,sys; data=json.load(sys.stdin)["data"]["activeTargets"]; ok=any(t.get("labels",{}).get("job")=="stapler-mes" and t.get("health")=="up" for t in data); sys.exit(0 if ok else 1)' \
  || fail "Prometheus is not scraping the Stapler HMI successfully."
printf 'PASS: Prometheus is scraping the Stapler HMI\n'

ORG_ENCODED="$(python3 -c 'import os,urllib.parse; print(urllib.parse.quote(os.environ["INFLUXDB_ORG"], safe=""))')"
FLUX_QUERY="from(bucket: \"${INFLUXDB_BUCKET}\") |> range(start: -10m) |> filter(fn: (r) => r._measurement == \"stapler_mes\") |> limit(n: 1)"
INFLUX_RESULT="$(curl --silent --show-error --fail --max-time 8 \
  --request POST "$INFLUXDB_URL/api/v2/query?org=$ORG_ENCODED" \
  --header "Authorization: Token ${INFLUXDB_TOKEN}" \
  --header 'Accept: application/csv' \
  --header 'Content-Type: application/vnd.flux' \
  --data-binary "$FLUX_QUERY")" || fail "InfluxDB query failed; check token, organization, and bucket."
printf '%s' "$INFLUX_RESULT" | python3 -c 'import sys; s=sys.stdin.read(); sys.exit(0 if "stapler_mes" in s else 1)' \
  || fail "InfluxDB is reachable but has no Stapler MES snapshot from the last 10 minutes. Start production and retry."
printf 'PASS: InfluxDB contains recent Stapler MES snapshots\n'
printf '\nGrafana verification passed. Open %s\n' "$GRAFANA_URL"
