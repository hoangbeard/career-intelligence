"""Interview files: the "Past rounds" and "What you told them" sections, the
round records they link to, and those links in the web UI. All names are made up."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest

from helpers import REPO_ROOT, add_job, script, temp_dir

from lib.messages import conversations
from lib.snapshot import job_files, snapshot

DEMO = REPO_ROOT / "examples" / "demo-data"
UI = REPO_ROOT / "scripts" / "ui"
HEAD = "# Interview: acme / Engineer\n\n> **Job ID:** JOB-2026-001 · **Job Name:** `acme/2026-01-engineer`\n\n"
PROCESS = "## Process\n\n| Round | Format |\n|---|---|\n| 1 | Video |\n\n"
ROUNDS = (
    "### Past rounds\n\n| Round | Date | Interviewer | Record | Review |\n|---|---|---|---|---|\n"
    "| 1: hiring manager | 2026-01-20 | Pat Lee | [record](messages/2026-01-20-round-1-hiring-manager.md) | — |\n\n"
)
TOLD = (
    "## What you told them\n\n| Item | What was stated | When and where |\n|---|---|---|\n"
    "| Expected pay | USD 2 **(latest)** | 2026-01-20, round 1 |\n| Expected pay | USD 1 | 2026-01-10, application |\n\n"
    "### Not claimed\n\n- Direct reports\n\n"
)
REST = "## 1. Common questions\n\n### hire · Why you?\n\n- Point\n\n## 3. Questions to ask them\n\n- What is next?\n"


def headings(text: str) -> list[str]:
    text = re.sub(r"<!--[\s\S]*?-->", "", text)
    return re.findall(r"^##+ .*$", text, flags=re.M)


class FormatTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(shutil.rmtree, self.root, True)
        self.path = add_job(self.root, "acme", "2026-01-engineer", "JOB-2026-001") / "interview.md"

    def format(self, text: str) -> str:
        self.path.write_text(text, encoding="utf-8")
        result = script("career.py", ["format", "--write"], self.root)
        self.assertEqual(result.code, 0, result.stderr)
        self.assertNotIn("Left alone", result.stdout)
        return self.path.read_text(encoding="utf-8")

    def test_both_sections_stay_where_they_are(self):
        text = HEAD + PROCESS + ROUNDS + TOLD + REST
        self.assertEqual(self.format(text), text)

    def test_a_section_out_of_order_moves_with_its_list(self):
        self.assertEqual(self.format(HEAD + PROCESS + ROUNDS + REST + "\n" + TOLD), HEAD + PROCESS + ROUNDS + TOLD + REST)

    def test_a_file_without_them_stays_valid(self):
        text = HEAD + PROCESS + REST
        self.assertEqual(self.format(text), text)

    def test_the_template_is_in_the_standard_order(self):
        template = (REPO_ROOT / "templates" / "interview.md").read_text(encoding="utf-8")
        found = headings(template)
        self.assertLess(found.index("### Past rounds"), found.index("## What you told them"))
        self.assertEqual(found[found.index("## What you told them") + 1], "### Not claimed")
        self.assertEqual(headings(self.format(template)), found)


class RoundRecordTest(unittest.TestCase):
    def test_a_round_is_one_note_with_its_questions(self):
        root = temp_dir()
        self.addCleanup(shutil.rmtree, root, True)
        (root / "m").mkdir()
        front = '---\ndate: 2026-01-20\ndirection: note\nchannel: video\ncontact: Pat Lee\nsubject: "{}"\n---\n\n'
        (root / "m/a.md").write_text(front.format("Round 1: hiring manager") + "## Why us?\n\nThe product.\n\n## Pay?\n\nUSD 2\n", encoding="utf-8")
        (root / "m/a-review.md").write_text(front.format("Review of round 1: hiring manager") + "Good.\n", encoding="utf-8")
        thread, people = conversations(root, ["m/a-review.md", "m/a.md"], "Sam Roe")
        self.assertEqual([(m["subject"], m["direction"]) for m in thread], [("Round 1: hiring manager", "note"), ("Review of round 1: hiring manager", "note")])
        self.assertIn("## Pay?", thread[0]["body"])
        self.assertEqual([(p["name"], p["count"]) for p in people], [("Sam Roe", 0), ("Pat Lee", 2)])


class DemoTest(unittest.TestCase):
    def setUp(self):
        self.job = snapshot(DEMO)["jobs"][0]
        self.text = job_files(DEMO, self.job)["texts"]["interview.md"]

    def test_it_shows_both_sections_and_every_link_opens(self):
        self.assertIn("### Past rounds", self.text)
        self.assertIn("## What you told them", self.text)
        links = re.findall(r"\]\((messages/[^)]+)\)", self.text)
        self.assertTrue(any(link.endswith("-review.md") for link in links))
        for link in links:
            self.assertTrue((DEMO / self.job["path"] / link).is_file(), link)

    def test_the_file_has_the_standard_layout(self):
        self.assertNotIn("interview.md", script("career.py", ["format"], DEMO).stdout)

    def test_it_never_states_the_private_pay_figures(self):
        profile = (DEMO / "profile/career-profile.md").read_text(encoding="utf-8")
        private = re.findall(r"^- (?:Floor|Target|Current package): USD ([\d,]+)", profile, flags=re.M)
        self.assertEqual(len(private), 3)
        for figure in private:
            self.assertNotIn(figure, self.text)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class WebLinkTest(unittest.TestCase):
    """Runs the dashboard's own renderer and link function."""

    def render(self, text: str, base: str) -> str:
        source = (UI / "app.js").read_text(encoding="utf-8")
        link_for = re.search(r"^  function linkFor\(path\) \{\n[\s\S]*?^  \}\n", source, flags=re.M).group(0)
        code = (
            "globalThis.window = {};\n" + (UI / "markdown.js").read_text(encoding="utf-8")
            + "\nconst state = { data: { jobs: [{ id: 'JOB-2026-001', path: 'jobs/acme/2026-01-engineer' }] } };\n" + link_for
            + f"\nconsole.log(window.Markdown.render({json.dumps(text)}, {json.dumps(base)}, linkFor));"
        )
        return subprocess.run(["node", "-"], input=code, capture_output=True, text=True, encoding="utf-8", check=True).stdout

    def test_past_rounds_link_to_the_record_and_the_review(self):
        folder = "jobs/acme/2026-01-engineer"
        table = "| Round | Record |\n|---|---|\n| 1 | [record](messages/2026-01-20-round-1.md) · [review](./messages/2026-01-20-round-1-review.md#pay) |\n"
        html = self.render(table, folder)
        self.assertIn(f'<a href="#/doc/{folder}/messages/2026-01-20-round-1.md">record</a>', html)
        self.assertIn(f'<a href="#/doc/{folder}/messages/2026-01-20-round-1-review.md">review</a>', html)

    def test_a_review_links_to_its_record_and_back_to_the_interview_tab(self):
        html = self.render("[record](round-1.md) [prep](../interview.md)", "jobs/acme/2026-01-engineer/messages")
        self.assertIn('href="#/doc/jobs/acme/2026-01-engineer/messages/round-1.md"', html)
        self.assertIn('href="#/job/JOB-2026-001/interview"', html)


if __name__ == "__main__":
    unittest.main()
