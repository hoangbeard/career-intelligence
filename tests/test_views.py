"""The views: `career ui` (web dashboard), `career show` and `career status`
on a terminal. They read the demo workspace and must never write to it."""

from __future__ import annotations

import http.client
import json
import shutil
import threading
import unittest
from http.server import ThreadingHTTPServer

from helpers import REPO_ROOT, add_job, script, temp_dir

import ui
from lib.snapshot import find_job, job_files, snapshot
from lib.tui import Style, markdown, table, visible_len

DEMO = REPO_ROOT / "examples" / "demo-data"


class SnapshotTest(unittest.TestCase):
    def test_labels_bands_and_stats(self):
        data = snapshot(DEMO)
        job = data["jobs"][0]
        self.assertEqual(job["label"], "Interview")
        self.assertEqual(job["match_band"], "Strong")
        self.assertEqual(data["stats"]["open"], 1)
        self.assertEqual(sum(l["count"] for l in data["labels"]), data["stats"]["total"])

    def test_the_demo_job_shows_its_contacts(self):
        job = snapshot(DEMO)["jobs"][0]
        files = job_files(DEMO, job)
        self.assertEqual(
            [(c["name"], c["main"], c["count"]) for c in files["contacts"]],
            [("Jordan Blake", True, 7), ("Priya Raman", False, 3), ("Marco Silva", False, 1), ("Dana Whitlock", False, 2)],
        )
        self.assertTrue(all(m["contact"] for m in files["thread"]))

    def test_find_job_by_id_short_id_number_and_path(self):
        jobs = snapshot(DEMO)["jobs"]
        path = jobs[0]["path"]
        for key in ("JOB-2026-001", "2026-001", "1", path, path.split("/", 1)[1]):
            self.assertEqual(find_job(DEMO, key, jobs)["id"], "JOB-2026-001", key)
        self.assertIsNone(find_job(DEMO, "JOB-2026-999", jobs))


class WebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = temp_dir()
        shutil.copytree(DEMO, cls.root, dirs_exist_ok=True)
        (cls.root / ".secret.md").write_text("hidden", encoding="utf-8")
        (cls.root / "notes.sh").write_text("echo", encoding="utf-8")
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), ui.make_handler(cls.root, token="t0ken"))
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.root, ignore_errors=True)

    def get(self, path: str, host: str = "127.0.0.1", method: str = "GET", headers: dict | None = None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request(method, path, body=b"{}" if method == "POST" else None, headers={"Host": f"{host}:{self.port}", **(headers or {})})
        response = conn.getresponse()
        body = response.read()
        conn.close()
        return response, body

    def test_commands_run_on_the_dashboard_data_folder(self):
        result = ui.run_cli(self.root, "root")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), str(self.root))

    def test_page_and_static_files(self):
        response, body = self.get("/")
        self.assertEqual(response.status, 200)
        self.assertIn(b"Career Intelligence", body)
        for part in (b'id="topbar"', b'id="statusbar"', b'id="sidebar-toggle"', b'id="main"'):
            self.assertIn(part, body, part)
        self.assertIn("script-src 'self'", response.getheader("Content-Security-Policy"))
        for name in ("app.js", "app.css", "markdown.js"):
            self.assertEqual(self.get("/static/" + name)[0].status, 200, name)
        self.assertEqual(self.get("/fonts/Inter-Regular.woff2")[0].status, 200)

    def test_snapshot_and_job(self):
        data = json.loads(self.get("/api/snapshot")[1])
        self.assertEqual(data["jobs"][0]["id"], "JOB-2026-001")
        self.assertTrue(data["version"])
        self.assertEqual(data["plugin"]["version"], data["version"])
        self.assertTrue(data["plugin"]["repository"].startswith("https://"))
        job = json.loads(self.get("/api/job/JOB-2026-001")[1])
        self.assertIn("README.md", job["texts"])
        self.assertIn("jd.md", job["texts"])
        self.assertEqual(job["data"]["id"], "JOB-2026-001")
        self.assertEqual(job["company"]["slug"], "globex-cloud")
        self.assertEqual(self.get("/api/job/JOB-2026-404")[0].status, 404)

    def test_refuses_other_hosts(self):
        response, _ = self.get("/api/snapshot", host="attacker.example")
        self.assertEqual(response.status, 403)

    def test_refuses_paths_outside_the_workspace_and_hidden_or_other_files(self):
        for path in (
            "/files/../../../etc/passwd",
            "/files/%2e%2e/%2e%2e/etc/passwd",
            "/api/text/..%2f..%2fetc%2fpasswd",
            "/files/.secret.md",
            "/files/notes.sh",
            "/static/../ui.py",
            "/fonts/../export_cv.py",
        ):
            self.assertEqual(self.get(path)[0].status, 404, path)

    def test_text_and_files(self):
        text = json.loads(self.get("/api/text/profile/career-profile.md")[1])
        self.assertIn("text", text)
        response, body = self.get("/files/jobs/index.json")
        self.assertEqual(response.status, 200)
        self.assertEqual(json.loads(body)["jobs"][0]["id"], "JOB-2026-001")

    def test_a_message_comes_with_its_front_matter(self):
        folder = "jobs/globex-cloud/2026-10-application-security-lead/messages"
        record = json.loads(self.get(f"/api/text/{folder}/2026-10-28-round-1-hiring-manager.md")[1])
        self.assertEqual((record["meta"]["subject"], record["meta"]["direction"]), ("Round 1: hiring manager", "note"))
        self.assertEqual(json.loads(self.get("/api/text/jobs/index.json")[1])["meta"], {})
        (self.root / folder / "broken.md").write_text("---\nnot yaml\n---\nStill readable\n", encoding="utf-8")
        broken = json.loads(self.get(f"/api/text/{folder}/broken.md")[1])
        self.assertIn("Still readable", broken["text"])
        self.assertEqual(broken["meta"], {})
        (self.root / folder / "broken.md").unlink()

    def test_export_needs_the_page_token_and_origin(self):
        self.assertEqual(json.loads(self.get("/api/snapshot")[1])["token"], "t0ken")
        self.assertEqual(self.get("/api/export/1", method="POST")[0].status, 403)
        bad_origin = {"X-Career-Token": "t0ken", "Origin": "http://evil.example"}
        self.assertEqual(self.get("/api/export/1", method="POST", headers=bad_origin)[0].status, 403)
        other_host = {"X-Career-Token": "t0ken"}
        self.assertEqual(self.get("/api/export/1", host="evil.example", method="POST", headers=other_host)[0].status, 403)
        self.assertEqual(self.get("/api/export/JOB-2026-404", method="POST", headers=other_host)[0].status, 404)

    def test_download_and_preview_routes(self):
        response, _ = self.get("/files/jobs/index.json?download=1")
        self.assertIn("attachment", response.getheader("Content-Disposition"))
        self.assertEqual(self.get("/cv-preview/JOB-2026-404")[0].status, 404)

    def test_never_writes(self):
        before = sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*"))
        self.get("/api/snapshot")
        self.get("/api/job/1")
        after = sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*"))
        self.assertEqual(before, after)


class TerminalTest(unittest.TestCase):
    def test_show_plain(self):
        result = script("show.py", ["1", "--plain"], DEMO)
        self.assertEqual(result.code, 0, result.stderr)
        self.assertIn("JOB-2026-001  Application Security Lead", result.stdout)
        self.assertIn("Overall Match", result.stdout)
        self.assertIn("→ Next:", result.stdout)
        self.assertNotIn("\033[", result.stdout)
        self.assertIn("Decision", result.stdout)

    def test_show_sections_and_errors(self):
        jd = script("show.py", ["JOB-2026-001", "jd", "--plain"], DEMO)
        self.assertEqual(jd.code, 0, jd.stderr)
        self.assertIn("Application Security Lead", jd.stdout)
        self.assertIn("status", script("show.py", ["JOB-2026-001", "data"], DEMO).stdout)
        self.assertEqual(script("show.py", ["JOB-2026-404"], DEMO).code, 1)
        self.assertEqual(script("show.py", ["1", "nope"], DEMO).code, 2)

    def test_markdown_views(self):
        out = script("show.py", ["1", "--markdown"], DEMO).stdout
        self.assertTrue(out.startswith("### JOB-2026-001 · Application Security Lead"))
        self.assertIn("| 🟣 Interview | **Apply** | **82** ▰▰▰▰▰▰▰▰▱▱ Strong", out)
        self.assertIn("> ➡️ **Next:**", out)
        self.assertNotIn("<!--", out)
        self.assertNotIn("](../", out)  # file links keep only their text
        self.assertNotIn("\033[", out)
        status = script("doctor.py", ["--markdown"], DEMO).stdout
        self.assertIn("**1 open**", status)
        self.assertIn("`JOB-2026-001`", status)

    def test_color_can_be_forced(self):
        self.assertIn("\033[", script("show.py", ["1", "--color"], DEMO).stdout)

    def test_status_is_plain_off_a_terminal(self):
        result = script("doctor.py", [], DEMO)
        self.assertIn("jobs: 1 total", result.stdout)
        self.assertNotIn("\033[", result.stdout)

    def test_blocker_shows_in_show(self):
        root = temp_dir()
        (root / "profile").mkdir()
        add_job(root, "acme", "2026-11-engineer", "JOB-2026-001", "applied", 'blocker: "salary unknown"\nmatch_score: 55\n')
        out = script("show.py", ["1", "--plain"], root).stdout
        self.assertIn("Clear this first: salary unknown", out)
        shutil.rmtree(root, ignore_errors=True)

    def test_table_and_markdown_fit_the_width(self):
        st = Style(False)
        rows = [["Area", "Notes"], ["Technical", "x" * 300]]
        lines = table(st, rows, max_width=80)
        self.assertTrue(all(visible_len(l) <= 80 for l in lines))
        out = markdown(st, "# Title\n\n- [x] done\n- [ ] todo\n\n> quote\n\n| a | b |\n|---|---|\n| 1 | 2 |\n")
        self.assertIn("✓ done", "\n".join(out))
        self.assertIn("│ quote", "\n".join(out))

    def test_colour_only_when_enabled(self):
        self.assertEqual(Style(False).gold("x"), "x")
        self.assertIn("\033[", Style(True).gold("x"))


if __name__ == "__main__":
    unittest.main()
