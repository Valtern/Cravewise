"""Barebones, loopback-only key management and GPU window control."""

import json
import secrets
import subprocess
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from config import ConfigError, load_config

ROOT = Path(__file__).resolve().parents[1]
PORT = 8788
ORIGIN = f"http://127.0.0.1:{PORT}"
NONCE = secrets.token_urlsafe(32)
CONFIG = None
WORKER = None
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass  # Paths and response bodies may contain private study data.

    def send(self, value, status=200, mime="application/json"):
        raw = value.encode() if isinstance(value, str) else json.dumps(value).encode()
        self.send_response(status)
        for key, item in {
            "Content-Type": mime + "; charset=utf-8",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'self'; script-src 'nonce-"
            + NONCE
            + "'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
        }.items():
            self.send_header(key, item)
        self.end_headers()
        self.wfile.write(raw)

    def handle_request(self):
        global WORKER
        if self.headers.get("Host") != f"127.0.0.1:{PORT}":
            return self.send({"error": "Invalid local host"}, 403)
        if self.command == "GET" and self.path == "/":
            return self.send(
                (ROOT / "admin/index.html").read_text(encoding="utf-8").replace("__NONCE__", NONCE),
                mime="text/html",
            )
        if (
            self.command != "POST"
            or self.headers.get("Origin") != ORIGIN
            or not secrets.compare_digest(self.headers.get("X-Local-Nonce", ""), NONCE)
        ):
            return self.send({"error": "Local dashboard authorization required"}, 403)
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= 4096:
            return self.send({"error": "Invalid request size"}, 413)
        value = json.loads(self.rfile.read(length))
        if self.path == "/camber":
            if value.get("action") != "status":
                return self.send({"error": "Camber cutover is blocked; status is read-only"}, 422)
            from camber_status import inspect_account

            return self.send(inspect_account())
        if self.path == "/gpu":
            with LOCK:
                if value.get("action") == "start" and (not WORKER or WORKER.poll() is not None):
                    log = (ROOT / ".sites-runtime/worker.log").open("w", encoding="utf-8")
                    WORKER = subprocess.Popen(
                        [
                            str(ROOT / ".gpu-venv/Scripts/python.exe"),
                            str(ROOT / "gpu/worker.py"),
                            "--parent",
                            str(__import__("os").getpid()),
                        ],
                        cwd=ROOT.parent,
                        stdout=log,
                        stderr=log,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                    )
                    log.close()
                elif value.get("action") == "stop" and WORKER and WORKER.poll() is None:
                    WORKER.terminate()
                    WORKER.wait(timeout=20)
            return self.send(
                {
                    "running": bool(WORKER and WORKER.poll() is None),
                    "studyUrl": CONFIG["url"],
                    "message": (
                        "First startup loads the models. "
                        "Study intake opens when the worker is ready."
                    ),
                }
            )
        action = value.get("action")
        routes = {
            "keys": ("GET", "keys"),
            "create": ("POST", "keys"),
            "revoke": ("DELETE", "keys/" + str(value.get("id", ""))),
            "summary": ("GET", "summary"),
            "export": ("GET", "export"),
            "intake": ("POST", "intake"),
            "purge": ("POST", "purge-expired"),
            "withdraw": ("POST", "withdraw-participant"),
        }
        if self.path != "/api" or action not in routes:
            return self.send({"error": "Unknown operation"}, 404)
        method, path = routes[action]
        if action == "export" and value.get("searchId"):
            if not __import__("re").fullmatch(r"[a-f0-9-]{36}", value["searchId"]):
                return self.send({"error": "Invalid search identity"}, 422)
            path += "?searchId=" + value["searchId"]
        if action == "revoke" and not __import__("re").fullmatch(
            r"[a-f0-9-]{36}", value.get("id", "")
        ):
            return self.send({"error": "Invalid key identity"}, 422)
        data = json.dumps(value).encode() if method != "GET" else None
        request = urllib.request.Request(
            CONFIG["url"].rstrip("/") + "/api/study/admin/" + path,
            data=data,
            method=method,
            headers={
                "Authorization": "Bearer " + CONFIG["admin"],
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "CraveWise-Study-Admin/1.0",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                self.send(json.loads(response.read()))
        except urllib.error.HTTPError as error:
            self.send(json.loads(error.read()), error.code)

    def do_GET(self):
        try:
            self.handle_request()
        except Exception:
            self.send(
                {"error": "Local admin could not connect. Check the study URL and connection."}, 503
            )

    do_POST = do_GET


if __name__ == "__main__":
    try:
        CONFIG = load_config()
    except ConfigError as error:
        raise SystemExit(str(error)) from None
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"CraveWise local key dashboard: {ORIGIN}", flush=True)
    try:
        server.serve_forever()
    finally:
        if WORKER and WORKER.poll() is None:
            WORKER.terminate()
        server.server_close()
