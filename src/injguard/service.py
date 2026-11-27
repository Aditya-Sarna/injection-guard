"""Local HTTP scoring service (stdlib only). POST /score {"task","channel","content"} -> verdict JSON."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .monitor import Monitor


def serve(mon: Monitor, host: str = "127.0.0.1", port: int = 8765, max_body: int = 2_000_000) -> ThreadingHTTPServer:
    class H(BaseHTTPRequestHandler):
        def _send(self, code: int, obj: dict) -> None:
            b = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):  # noqa: N802
            if self.path == "/health":
                return self._send(200, {"ok": True, "detector": mon.det.name})
            self._send(404, {"error": "not found"})

        def do_POST(self):  # noqa: N802
            if self.path != "/score":
                return self._send(404, {"error": "not found"})
            n = int(self.headers.get("Content-Length") or 0)
            if n > max_body:
                return self._send(413, {"error": "body too large"})
            try:
                req = json.loads(self.rfile.read(n) or b"{}")
                v = mon.check(str(req.get("task", "")), str(req["content"]), str(req.get("channel", "file")))
            except (ValueError, KeyError) as e:
                return self._send(400, {"error": f"bad request: {e}"})
            self._send(200, v.to_json())

        def log_message(self, *a):  # quiet
            return

    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("refusing to bind outside localhost: the service has no authentication")
    return ThreadingHTTPServer((host, port), H)
