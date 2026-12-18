"""`jd.md` keeps the posting word for word: the two parts, `career format`, the
soft checks and the views. All names are made up."""

from __future__ import annotations

import shutil
import unittest
from pathlib import Path

from helpers import REPO_ROOT, add_job, script, temp_dir

from lib import jd
from lib.snapshot import find_job, job_files, snapshot

ORIGINAL = """\
### Kỹ sư an toàn thông tin (Security Engineer)

Chúng tôi la đang tìm người   (giữ nguyên lỗi chính tả).

## A. Yêu cầu công việc
• Việc 1, việc 2
• Ít nhất 3 năm kinh nghiệm với SAST/DAST

## B. Trách nhiệm
- Việc 3, việc 4


Equal opportunity employer.
""" + " ".join(f"word{i}" for i in range(30))

GLANCE = """\
## Job at a glance

| Field | From the JD |
|---|---|
| Company | Acme |
| Pay | Not stated |

Acme hires a security engineer.
"""


def file(original: str = ORIGINAL, glance: str = GLANCE, title: str = "# Engineer · engineer") -> str:
    return (
        f"{title}\n\n> **Job ID:** JOB-2026-001 · **Job Name:** `acme/2026-01-engineer`\n\n{glance}\n"
        "## Original job description\n\n"
        "> **Source:** https://acme.example/jobs/1 · received as url on 2026-01-05\n\n"
        f"{jd.START}\n\n{original}\n\n{jd.END}\n"
    )


class TempRoot(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.job = add_job(self.root, "acme", "2026-01-engineer", "JOB-2026-001")


class PartsTest(unittest.TestCase):
    def test_the_two_parts_are_read_apart(self):
        parts = jd.parse(file())
        self.assertEqual(parts["kind"], "marked")
        self.assertIn("Acme hires a security engineer.", parts["glance"])
        self.assertNotIn("Original job description", parts["glance"])
        self.assertEqual(parts["original"], ORIGINAL)
        self.assertEqual(parts["blocks"][0]["source"], "https://acme.example/jobs/1 · received as url on 2026-01-05")

    def test_more_copies_are_blocks_of_their_own(self):
        text = file() + f"\n### LinkedIn\n\n> **Source:** https://linkedin.example/1 · received as url on 2026-01-06\n\n{jd.START}\n\nShorter copy\n\n{jd.END}\n"
        blocks = jd.parse(text)["blocks"]
        self.assertEqual([b["label"] for b in blocks], ["", "LinkedIn"])
        self.assertEqual(blocks[1]["text"].strip(), "Shorter copy")
        self.assertEqual(jd.original_text(text), ORIGINAL)
        self.assertIn("### Also on: LinkedIn", jd.display(text))

    def test_an_older_file_is_read_as_it_is(self):
        old = "# Engineer · Acme\n\n> **Job ID:** JOB-2026-001 · **Job Name:** `acme/x`\n\n## The role\n\nDo things.\n"
        self.assertEqual(jd.parse(old)["kind"], "legacy")
        self.assertEqual(jd.display(old), old)
        self.assertEqual([k for k, _ in jd.problems(old)], ["legacy"])

    def test_problems(self):
        self.assertEqual(jd.problems(file()), [])
        self.assertEqual([k for k, _ in jd.problems(file(original=""))], ["empty"])
        self.assertEqual([k for k, _ in jd.problems(file(original="Only two lines\nof text"))], ["short"])
        self.assertEqual([k for k, _ in jd.problems(file().replace(jd.END, ""))], ["broken"])
        long_overview = GLANCE + " ".join(["overview"] * 400) + "\n"
        self.assertEqual([k for k, _ in jd.problems(file(glance=long_overview))], ["short"])

    def test_every_block_is_checked(self):
        copy = lambda body: f"\n### LinkedIn\n\n> **Source:** https://linkedin.example/1 · received as url on 2026-01-06\n\n{jd.START}\n\n{body}\n\n{jd.END}\n"
        self.assertEqual([k for k, _ in jd.problems(file() + copy(""))], ["empty"])
        found = jd.problems(file() + copy("Cut short"))
        self.assertEqual([k for k, _ in found], ["short"])
        self.assertIn("LinkedIn", found[0][1])
        self.assertEqual(jd.problems(file() + copy(ORIGINAL)), [])

    def test_the_template_has_both_parts_and_the_markers(self):
        text = (REPO_ROOT / "templates" / "jd.md").read_text(encoding="utf-8")
        parts = jd.parse(text)
        self.assertEqual(parts["kind"], "marked")
        self.assertTrue(parts["glance"].lstrip().startswith("| Field"))
        self.assertEqual(text.count(jd.START), 1, "the template's own notes must not hold a marker")

    def test_the_demo_workspace_is_in_the_new_format(self):
        text = (REPO_ROOT / "examples/demo-data/jobs/globex-cloud/2026-10-application-security-lead/jd.md").read_text(encoding="utf-8")
        self.assertEqual(jd.problems(text), [])
        source = (REPO_ROOT / "examples/jds/globex-cloud-appsec-lead.md").read_text(encoding="utf-8")
        words = lambda t: sorted(t.replace("#", " ").split())
        self.assertEqual(words(jd.original_text(text)), words(source), "the demo's original keeps every word of the posting")


class FormatTest(TempRoot):
    def test_format_never_touches_the_original(self):
        messy = GLANCE.replace("Acme hires", "• Acme hires").replace("| Pay | Not stated |", "| Pay | Not stated |\n\n\n")
        (self.job / "jd.md").write_text(file(glance=messy), encoding="utf-8")
        self.assertEqual(script("career.py", ["format", "--write"], self.root).code, 0)
        text = (self.job / "jd.md").read_text(encoding="utf-8")
        self.assertEqual(jd.parse(text)["original"], ORIGINAL, "the original is byte for byte the same")
        self.assertIn("• Việc 1, việc 2", text, "bullets inside the original stay as received")
        self.assertIn("- Acme hires", text, "the glance is tidied")
        self.assertIn("Chúng tôi la đang tìm", text)
        self.assertEqual(script("career.py", ["format", "--check"], self.root).code, 0, "a second run changes nothing")

    def test_a_lone_marker_leaves_the_file_alone(self):
        for broken in (file().replace(jd.END, ""), file().replace(jd.START, "")):
            text = broken.replace("## Original job description", "## Original job description\n\n## Requirements\n- b\n\n## About us\n- a")
            (self.job / "jd.md").write_text(text, encoding="utf-8")
            result = script("career.py", ["format", "--write"], self.root)
            self.assertIn("markers do not pair up", result.stdout)
            self.assertEqual((self.job / "jd.md").read_text(encoding="utf-8"), text)
            self.assertEqual(script("career.py", ["format", "--check"], self.root).code, 1)

    def test_a_file_without_markers_keeps_the_old_layout_rules(self):
        (self.job / "jd.md").write_text("# Engineer\n\nResponsibilities\n• Review designs\n", encoding="utf-8")
        self.assertEqual(script("career.py", ["format", "--write"], self.root).code, 0)
        self.assertIn("## Responsibilities", (self.job / "jd.md").read_text(encoding="utf-8"))


class WarningTest(TempRoot):
    def test_older_jd_is_a_warning_not_an_error(self):
        (self.job / "jd.md").write_text("# Engineer\n\nDo things.\n", encoding="utf-8")
        status = script("career.py", ["status", "--plain"], self.root)
        self.assertEqual(status.code, 0)
        self.assertIn("warning: 1 job(s) with jd.md without a jd:original block", status.stdout)
        self.assertNotIn("problem:", status.stdout)
        script("career.py", ["index"], self.root)
        check = script("career.py", ["index", "--check"], self.root)
        self.assertEqual(check.code, 0, check.stdout + check.stderr)
        self.assertIn("warning:", check.stdout)

    def test_a_good_jd_has_no_warning(self):
        (self.job / "jd.md").write_text(file(), encoding="utf-8")
        self.assertNotIn("warning:", script("career.py", ["status", "--plain"], self.root).stdout)

    def test_a_broken_or_short_original_is_reported(self):
        (self.job / "jd.md").write_text(file(original="Too short"), encoding="utf-8")
        self.assertIn("looks cut or too short", script("career.py", ["status", "--plain"], self.root).stdout)

    def test_migrate_leaves_jd_alone_and_says_so(self):
        old = "# Engineer\n\nTóm tắt: translated.\n"
        (self.job / "jd.md").write_text(old, encoding="utf-8")
        result = script("migrate.py", ["--write"], self.root)
        self.assertEqual(result.code, 0, result.stderr)
        self.assertIn("left as they are", result.stdout)
        self.assertEqual((self.job / "jd.md").read_text(encoding="utf-8"), old)


class ViewTest(TempRoot):
    def test_show_and_the_web_data_keep_the_parts_apart(self):
        (self.job / "jd.md").write_text(file(), encoding="utf-8")
        shown = script("show.py", ["1", "jd", "--markdown"], self.root).stdout
        self.assertLess(shown.index("Job at a glance"), shown.index("Original job description"))
        self.assertIn("Chúng tôi la đang tìm", shown)
        self.assertIn("Source:", shown)
        self.assertNotIn("jd:original", shown)
        data = snapshot(self.root)
        files = job_files(self.root, find_job(self.root, "JOB-2026-001", data["jobs"]))
        self.assertEqual(files["jd"]["kind"], "marked")
        self.assertEqual(files["jd"]["blocks"][0]["text"], ORIGINAL)
        self.assertNotIn("<!--", files["jd"]["glance"])
        self.assertEqual(files["jd"]["problems"], [])

    def test_a_lone_marker_reaches_the_web_data_as_a_problem(self):
        (self.job / "jd.md").write_text(file().replace(jd.END, ""), encoding="utf-8")
        data = snapshot(self.root)
        files = job_files(self.root, find_job(self.root, "1", data["jobs"]))
        self.assertEqual([p["kind"] for p in files["jd"]["problems"]], ["broken"])
        app = (REPO_ROOT / "scripts/ui/app.js").read_text(encoding="utf-8")
        self.assertIn('p.kind !== "legacy"', app, "the tab shows every problem but the older-format one")

    def test_an_older_file_has_no_blocks_in_the_web_data(self):
        (self.job / "jd.md").write_text("# Engineer\n\nDo things.\n", encoding="utf-8")
        data = snapshot(self.root)
        files = job_files(self.root, find_job(self.root, "1", data["jobs"]))
        self.assertEqual((files["jd"]["kind"], files["jd"]["blocks"]), ("legacy", []))


if __name__ == "__main__":
    unittest.main()
