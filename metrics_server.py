"""Expose live MES counters in Prometheus text format for Grafana."""

from __future__ import annotations

import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from mes import LineStatus, MES


def _label(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path not in ("/metrics", "/metrics/"):
            self.send_error(404)
            return

        mes: MES = self.server.mes  # type: ignore[attr-defined]
        rows = [
            "# HELP stapler_produced_total Accepted staplers produced by work order.",
            "# TYPE stapler_produced_total counter",
            "# HELP stapler_rejected_total Rejected parts and staplers by work order.",
            "# TYPE stapler_rejected_total counter",
            "# HELP stapler_order_target Target quantity configured for a work order.",
            "# TYPE stapler_order_target gauge",
            "# HELP stapler_order_status Work order status as a one-hot gauge.",
            "# TYPE stapler_order_status gauge",
            "# HELP stapler_yield_percent Accepted units divided by all recorded outcomes.",
            "# TYPE stapler_yield_percent gauge",
        ]
        for order_number, data in mes.lines.items():
            name = _label(data.name)
            labels = f'order="{name}",order_number="{order_number}"'
            rows.append(f"stapler_produced_total{{{labels}}} {data.produced}")
            rows.append(f"stapler_rejected_total{{{labels}}} {data.rejected}")
            rows.append(f"stapler_order_target{{{labels}}} {data.target}")
            rows.append(f"stapler_yield_percent{{{labels}}} {data.yield_pct()}")
            for status in LineStatus:
                active = 1 if data.status is status else 0
                rows.append(f'stapler_order_status{{{labels},status="{_label(status.name.lower())}"}} {active}')

        body = ("\n".join(rows) + "\n").encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format: str, *_args) -> None:
        return


class MetricsServer:
    """Small background HTTP server that exposes one MES instance."""

    def __init__(self, mes: MES, host: str = "0.0.0.0", port: int = 8000):
        self._server = ThreadingHTTPServer((host, port), _Handler)
        self._server.mes = mes  # type: ignore[attr-defined]
        self._thread = Thread(target=self._server.serve_forever, daemon=True)
        self._stop = Event()
        self._influx_thread = Thread(target=self._write_influx_loop, daemon=True)
        self._influx_url = os.getenv("INFLUXDB_URL", "http://127.0.0.1:8086").rstrip("/")
        self._influx_org = os.getenv("INFLUXDB_ORG", "stapler")
        self._influx_bucket = os.getenv("INFLUXDB_BUCKET", "stapler")
        self._influx_token = os.getenv("INFLUXDB_TOKEN", "stapler-demo-influx-token-change-me")
        self._last_influx_error = 0.0

    def start(self) -> None:
        self._thread.start()
        self._influx_thread.start()

    @staticmethod
    def _escape_tag(value: str) -> str:
        return value.replace("\\", "\\\\").replace(" ", "\\ ").replace(",", "\\,").replace("=", "\\=")

    def _write_influx_snapshot(self) -> None:
        mes: MES = self._server.mes  # type: ignore[attr-defined]
        status_codes = {
            LineStatus.IDLE: 0,
            LineStatus.RUNNING: 1,
            LineStatus.DONE: 2,
            LineStatus.STOPPED: 3,
            LineStatus.FAULTED: 4,
        }
        rows = []
        for order_number, data in list(mes.lines.items()):
            order = self._escape_tag(data.name)
            rows.append(
                f"stapler_mes,order={order},order_number={order_number} "
                f"produced={data.produced}i,rejected={data.rejected}i,target={data.target}i,"
                f"yield_percent={data.yield_pct()},status_code={status_codes.get(data.status, 0)}i"
            )
        if not rows:
            return
        query = urlencode({"org": self._influx_org, "bucket": self._influx_bucket, "precision": "s"})
        request = Request(
            f"{self._influx_url}/api/v2/write?{query}",
            data=("\n".join(rows) + "\n").encode("utf-8"),
            headers={"Authorization": f"Token {self._influx_token}", "Content-Type": "text/plain; charset=utf-8"},
            method="POST",
        )
        with urlopen(request, timeout=2):
            pass

    def _write_influx_loop(self) -> None:
        while not self._stop.wait(2):
            try:
                self._write_influx_snapshot()
                self._last_influx_error = 0.0
            except (OSError, URLError) as exc:
                now = time.monotonic()
                if now - self._last_influx_error > 30:
                    print(f"InfluxDB unavailable; metrics will retry: {exc}", flush=True)
                    self._last_influx_error = now

    def close(self) -> None:
        self._stop.set()
        self._server.shutdown()
        self._server.server_close()
