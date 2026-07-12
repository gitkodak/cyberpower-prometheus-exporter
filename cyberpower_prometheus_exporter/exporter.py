"""Serve CyberPower metrics over HTTP for Prometheus to scrape.

This module is intentionally limited to HTTP delivery and process lifecycle.
Metric collection and rendering live in
:mod:`cyberpower_prometheus_exporter.metrics`.
"""

import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from cyberpower_prometheus_exporter.metrics import build_metrics
from cyberpower_prometheus_exporter.snmp import UPS_IP

# Configuration is read once when the process starts. Invalid values fail fast
# during import rather than producing a partially configured HTTP server.
PORT = int(os.environ.get("PORT", "9120"))


class Handler(BaseHTTPRequestHandler):
    """Handle HTTP requests for the Prometheus exposition endpoint."""

    def do_GET(self) -> None:
        """Return metrics for ``/`` and ``/metrics``; return 404 otherwise."""

        # Ignore query strings when selecting the endpoint. Prometheus normally
        # requests /metrics, while / is retained as a convenient manual alias.
        path = urlparse(self.path).path

        if path not in {"/", "/metrics"}:
            self.send_response(404)
            self.end_headers()
            return

        # Build metrics for each request so every scrape reflects current UPS
        # state rather than a cached value from process startup.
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
        """Suppress the default per-request stderr logging."""

        # Prometheus scrapes frequently, so BaseHTTPRequestHandler's default
        # access log would add noise without providing useful exporter state.
        return


def main() -> None:
    """Run the exporter until interrupted."""

    # ThreadingHTTPServer allows one slow SNMP scrape to avoid blocking another
    # incoming HTTP connection.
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
        # Ctrl-C is an expected operator action, not an error that needs a
        # traceback.
        print(
            "\nShutting down CyberPower Prometheus exporter.",
            flush=True,
        )
    finally:
        # serve_forever() has already been interrupted. Closing the listening
        # socket is sufficient here; shutdown() is designed to be called from
        # another thread while serve_forever() is still running.
        server.server_close()


if __name__ == "__main__":
    main()
