#!/usr/bin/env python3
"""The local web dashboard of a workspace.

  career ui [--port 8765] [--no-open]

Serves a dashboard on http://127.0.0.1:<port>: the pipeline by status,
scores, next steps, every job with its Decision Card, JD, analysis, CV
preview and PDF, the companies, the profile, the work history and the
reports. It reads the workspace on every request, so it always shows the files
as they are, and listens on this machine only.

It writes in one case only: the "Export PDF" button of a job without a PDF
runs `career export-cv` (which checks the CV first) and `career save`. Stop it
with Ctrl+C.
"""

from __future__ import annotations

import json
import mimetypes
import secrets
import subprocess
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from lib.flat_yaml import parse_front_matter
from lib.paths import PLUGIN_ROOT, resolve_data_root
from lib.snapshot import find_job, job_files, snapshot

STATIC = PLUGIN_ROOT / "scripts" / "ui"
FONTS = PLUGIN_ROOT / "scripts" / "cv" / "fonts"
DEFAULT_PORT = 8765
# Files the dashboard may show from the workspace. Everything else is refused.
ALLOWED_SUFFIXES = {".md", ".yml", ".yaml", ".json", ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".txt"}
CLI = PLUGIN_ROOT / "scripts" / "career.py"
# The CV preview runs its own pagination script, in a sandboxed frame.
PREVIEW_CSP = (
    "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; font-src data:; img-src data:; "
    "frame-ancestors 'self'; base-uri 'none'; form-action 'none'"
)
EXPORT_LOCK = threading.Lock()


def plugin_info() -> dict:
    """What the dashboard says about the plugin, from its manifest."""
    try:
        manifest = json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    keys = ("name", "version", "repository", "license", "author")
    return {"name": "career-intelligence", "version": "?", **{k: manifest[k] for k in keys if k in manifest}}


def run_cli(data_root: Path, *args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    command = [sys.executable, str(CLI), "--data", str(data_root), *args]
    return subprocess.run(command, cwd=data_root, capture_output=True, text=True, timeout=timeout)


def make_handler(data_root: Path, token: str | None = None):
    token = token or secrets.token_urlsafe(24)

    class Handler(BaseHTTPRequestHandler):
        server_version = "career-ui"

        def log_message(self, format, *args):  # noqa: A002 - quiet by default
            pass

        def send(self, status: int, body: bytes, content_type: str, csp: str | None = None, headers: dict | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                csp
                or "default-src 'self'; img-src 'self' data:; style-src 'self'; style-src-attr 'unsafe-inline'; "
                "script-src 'self'; frame-src 'self'; object-src 'self'; base-uri 'none'; form-action 'none'",
            )
            for key, value in (headers or {}).items():
                self.send_header(key, value)
            try:
                self.end_headers()
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass  # the browser left the page before the answer arrived

        def send_json(self, value, status: int = 200) -> None:
            self.send(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def not_found(self) -> None:
            self.send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

        def local_host(self) -> bool:
            # Only this machine: refuse a request that names another host
            # (protects against DNS rebinding from a web page).
            host = (self.headers.get("Host") or "").split(":")[0]
            if host not in ("127.0.0.1", "localhost"):
                self.send_json({"error": "forbidden host"}, HTTPStatus.FORBIDDEN)
                return False
            return True

        def do_POST(self):  # noqa: N802 - http.server API
            if not self.local_host():
                return
            # Writes need the page's token (other sites cannot read it) and
            # must come from this page, not from another site's form.
            origin = self.headers.get("Origin")
            host = self.headers.get("Host") or ""
            if self.headers.get("X-Career-Token") != token or (origin and origin != f"http://{host}"):
                self.send_json({"error": "forbidden"}, HTTPStatus.FORBIDDEN)
                return
            path = unquote(urlparse(self.path).path)
            if path.startswith("/api/export/"):
                self.export(path[len("/api/export/"):])
            else:
                self.not_found()

        def do_GET(self):  # noqa: N802 - http.server API
            if not self.local_host():
                return
            url = urlparse(self.path)
            path = unquote(url.path)
            self.download = "download=1" in (url.query or "")
            try:
                if path in ("/", "/index.html") or not path.startswith(("/api/", "/static/", "/fonts/", "/files/", "/cv-preview/")):
                    self.static("index.html")
                elif path.startswith("/static/"):
                    self.static(path[len("/static/"):])
                elif path.startswith("/fonts/"):
                    self.font(path[len("/fonts/"):])
                elif path == "/api/snapshot":
                    data = snapshot(data_root)
                    data["plugin"] = plugin_info()
                    data["version"] = data["plugin"]["version"]
                    data["root"] = data_root.name
                    data["token"] = token
                    self.send_json(data)
                elif path.startswith("/cv-preview/"):
                    self.cv_preview(path[len("/cv-preview/"):])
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
            text = target.read_text(encoding="utf-8", errors="replace")
            try:
                meta = parse_front_matter(text)
            except ValueError:
                meta = {}  # shown without its details, never refused
            self.send_json({"path": rel, "text": text, "meta": meta})

        def file(self, rel: str) -> None:
            target = self.workspace_path(rel)
            if not target:
                self.not_found()
                return
            kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            headers = {}
            if getattr(self, "download", False):
                headers["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(target.name)}"
            self.send(200, target.read_bytes(), kind, headers=headers)

        def find(self, key: str) -> dict | None:
            return find_job(data_root, key, snapshot(data_root)["jobs"])

        def cv_preview(self, key: str) -> None:
            job = self.find(key)
            folder = data_root / job["path"] if job else None
            if not folder or not (folder / "cv" / "cv.md").is_file() and not (folder / "artifacts" / "cv.md").is_file():
                self.not_found()
                return
            try:
                result = run_cli(data_root, "export-cv", str(folder), "--html", timeout=120)
            except subprocess.TimeoutExpired:
                self.send_json({"error": "the preview took too long"}, HTTPStatus.SERVICE_UNAVAILABLE)
                return
            if result.returncode != 0:
                self.send_json({"error": (result.stderr or result.stdout).strip()}, HTTPStatus.SERVICE_UNAVAILABLE)
                return
            self.send(200, result.stdout.encode("utf-8"), "text/html; charset=utf-8", csp=PREVIEW_CSP)

        def export(self, key: str) -> None:
            job = self.find(key)
            if not job:
                self.not_found()
                return
            folder = data_root / job["path"]
            if not EXPORT_LOCK.acquire(blocking=False):
                self.send_json({"ok": False, "log": "Another export is running. Try again in a moment."}, HTTPStatus.CONFLICT)
                return
            try:
                result = run_cli(data_root, "export-cv", str(folder), "--no-preview")
                log = (result.stdout + result.stderr).strip()
                pdf = job_files(data_root, find_job(data_root, key, snapshot(data_root)["jobs"]) or job)
                cv_pdf = (pdf.get("data") or {}).get("cv_pdf")
                path = f"{job['path']}/{cv_pdf}" if cv_pdf else None
                if result.returncode != 0 or not path or not (data_root / path).is_file():
                    self.send_json({"ok": False, "log": log or "export failed"})
                    return
                saved = run_cli(data_root, "save", f"Export CV for {job['id']}")
                self.send_json(
                    {
                        "ok": True,
                        "pdf": path,
                        "saved": saved.returncode == 0,
                        "log": (log + "\n\n" + (saved.stdout + saved.stderr).strip()).strip(),
                    }
                )
            except subprocess.TimeoutExpired:
                self.send_json({"ok": False, "log": "The export took too long."})
            finally:
                EXPORT_LOCK.release()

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
    print(f"Career Intelligence dashboard for {data_root}\n  {url}\nThis machine only. Ctrl+C to stop.")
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
