"""REST API & static web server for CodeGuard AI."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from app.config import PORT, PROJECT_ROOT
from app.database import list_recent_reviews
from app.reviewer import run_code_review

FRONTEND_INDEX = PROJECT_ROOT / "frontend" / "index.html"


class CodeGuardHandler(BaseHTTPRequestHandler):
    """Handles REST API endpoints and serves the frontend dashboard."""

    def _send_json(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html_path: Path) -> None:
        if not html_path.exists():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Frontend index.html not found"})
            return
        content = html_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_OPTIONS(self) -> None:
        self._send_json(HTTPStatus.NO_CONTENT, {})

    def do_GET(self) -> None:
        if self.path == "/" or self.path == "/index.html":
            self._send_html(FRONTEND_INDEX)
        elif self.path == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok", "service": "CodeGuard AI"})
        elif self.path.startswith("/api/history"):
            self._send_json(HTTPStatus.OK, {"items": list_recent_reviews(limit=10)})
        else:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Route not found"})

    def do_POST(self) -> None:
        if self.path != "/api/review":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Route not found"})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_length).decode("utf-8")
            payload = json.loads(raw_body or "{}")
            code = str(payload.get("code", ""))
            language = str(payload.get("language", "python"))
            report = run_code_review(code=code, language=language, persist=True)
            self._send_json(HTTPStatus.OK, report)
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except Exception as exc:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"Server error: {exc}"})

    def log_message(self, format: str, *args: Any) -> None:
        # Keep server console output clean
        return


def create_server(host: str = "127.0.0.1", port: int = PORT) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), CodeGuardHandler)


if __name__ == "__main__":
    server = create_server()
    print(f"CodeGuard AI running at http://127.0.0.1:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down CodeGuard AI server.")
        server.server_close()
