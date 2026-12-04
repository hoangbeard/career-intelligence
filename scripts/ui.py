#!/usr/bin/env python3
"""The local web dashboard of a workspace.

  career ui [--port 8765] [--no-open]

Serves a read-only dashboard on http://127.0.0.1:<port>: the pipeline by
status, scores, next steps, every job with its Decision Card, JD, analysis,
CV and PDF, the companies, the profile and the reports. It reads the workspace
on every request, so it always shows the files as they are. It listens on
this machine only and never writes. Stop it with Ctrl+C.
"""

from __future__ import annotations

import json
import mimetypes
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from lib.paths import PLUGIN_ROOT, resolve_data_root
from lib.snapshot import find_job, job_files, snapshot

STATIC = PLUGIN_ROOT / "scripts" / "ui"
FONTS = PLUGIN_ROOT / "scripts" / "cv" / "fonts"
DEFAULT_PORT = 8765
# Files the dashboard may show from the workspace. Everything else is refused.
ALLOWED_SUFFIXES = {".md", ".yml", ".yaml", ".json", ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".txt"}


def version() -> str:
    try:
        return json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return "?"


def make_handler(data_root: Path):
    class Handler(BaseHTTPRequestHandler):
        server_version = "career-ui"

        def log_message(self, format, *args):  # noqa: A002 - quiet by default
            pass

        def send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data:; style-src 'self'; style-src-attr 'unsafe-inline'; script-src 'self'; "
                "frame-src 'self'; object-src 'self'; base-uri 'none'; form-action 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, value, status: int = 200) -> None:
            self.send(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def not_found(self) -> None:
            self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

        def do_GET(self):  # noqa: N802 - http.server API
            # Only this machine: refuse a request that names another host
            # (protects against DNS rebinding from a web page).
            host = (self.headers.get("Host") or "").split(":")[0]
            if host not in ("127.0.0.1", "localhost"):
                self.send_json({"error": "forbidden host"}, HTTPStatus.FORBIDDEN)
                return
            path = unquote(urlparse(self.path).path)
            try:
                if path in ("/", "/index.html") or not path.startswith(("/api/", "/static/", "/fonts/", "/files/")):
                    self.static("index.html")
                elif path.startswith("/static/"):
                    self.static(path[len("/static/"):])
                elif path.startswith("/fonts/"):
                    self.font(path[len("/fonts/"):])
                elif path == "/api/snapshot":
                    data = snapshot(data_root)
                    data["version"] = version()
                    data["root"] = data_root.name
                    self.send_json(data)
                elif path.startswith("/api/job/"):
                    self.job(path[len("/api/job/"):])
                elif path.startswith("/api/text/"):
                    self.text(path[len("/api/text/"):])
                elif path.startswith("/files/"):
                    self.file(path[len("/files/"):])
                else:
                    self.not_found()
            except (ValueError, RuntimeError) as error:
                self.send_json({"error": str(error)}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def static(self, name: str) -> None:
            target = (STATIC / name).resolve()
            if not target.is_relative_to(STATIC.resolve()) or not target.is_file():
                self.not_found()
                return
            kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if kind.startswith("text/") or kind.endswith("javascript"):
                kind += "; charset=utf-8"
            self.send(200, target.read_bytes(), kind)

        def font(self, name: str) -> None:
            target = (FONTS / name).resolve()
            if not target.is_relative_to(FONTS.resolve()) or target.suffix != ".woff2" or not target.is_file():
                self.not_found()
                return
            self.send(200, target.read_bytes(), "font/woff2")

        def workspace_path(self, rel: str) -> Path | None:
            target = (data_root / rel).resolve()
            if not target.is_relative_to(data_root) or not target.is_file():
                return None
            if target.suffix.lower() not in ALLOWED_SUFFIXES:
                return None
            if any(part.startswith(".") for part in target.relative_to(data_root).parts):
                return None
            return target

        def job(self, key: str) -> None:
            data = snapshot(data_root)
            job = find_job(data_root, key, data["jobs"])
            if not job:
                self.not_found()
                return
            company = next((c for c in data["companies"] if c["slug"] == job.get("company_slug")), None)
            self.send_json({"job": job, "company": company, **job_files(data_root, job)})

        def text(self, rel: str) -> None:
            target = self.workspace_path(rel)
            if not target or target.suffix.lower() not in (".md", ".yml", ".yaml", ".txt", ".json"):
                self.not_found()
                return
            self.send_json({"path": rel, "text": target.read_text(encoding="utf-8", errors="replace")})

        def file(self, rel: str) -> None:
            target = self.workspace_path(rel)
            if not target:
                self.not_found()
                return
            kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            self.send(200, target.read_bytes(), kind)

    return Handler


def main(argv: list[str]) -> int:
    port = DEFAULT_PORT
    if "--port" in argv:
        i = argv.index("--port")
        port = int(argv[i + 1]) if i + 1 < len(argv) else DEFAULT_PORT
    data_root = resolve_data_root()
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(data_root))
    except OSError as error:
        print(f"ui: cannot listen on 127.0.0.1:{port} ({error}). Try: career ui --port {port + 1}", file=sys.stderr)
        return 1
    url = f"http://127.0.0.1:{server.server_address[1]}"
    print(f"Career Intelligence dashboard for {data_root}\n  {url}\nRead-only, this machine only. Ctrl+C to stop.")
    if "--no-open" not in argv:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (RuntimeError, ValueError) as error:
        print(f"ui: {error}", file=sys.stderr)
        sys.exit(1)
