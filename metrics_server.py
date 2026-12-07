"""Expose live MES counters in Prometheus text format for Grafana."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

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

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()
