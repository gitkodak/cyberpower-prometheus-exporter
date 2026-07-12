"""HTTP server for the CyberPower Prometheus exporter."""

import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from cyberpower_prometheus_exporter.metrics import build_metrics
from cyberpower_prometheus_exporter.snmp import UPS_IP

PORT = int(os.environ.get("PORT", "9120"))


class Handler(BaseHTTPRequestHandler):
    """Serve the Prometheus metrics endpoint."""

    def do_GET(self) -> None:
        path = urlparse(self.path).path

        if path not in {"/", "/metrics"}:
            self.send_response(404)
            self.end_headers()
            return

        data = build_metrics().encode("utf-8")

        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8",
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(
        self,
        format_string: str,
        *args: object,
    ) -> None:
        return


def main() -> None:
    """Run the CyberPower Prometheus exporter HTTP server."""

    server = ThreadingHTTPServer(
        ("0.0.0.0", PORT),
        Handler,
    )

    print(
        f"Serving CyberPower SNMP metrics on :{PORT}/metrics for {UPS_IP}",
        flush=True,
    )

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print(
            "\nShutting down CyberPower Prometheus exporter.",
            flush=True,
        )
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
