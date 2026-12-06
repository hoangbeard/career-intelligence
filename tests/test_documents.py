"""Job documents: the messages timeline, the shared knowledge library and
answers, and `career format`. All names are made up."""

from __future__ import annotations

import shutil
import unittest

from helpers import add_job, script, temp_dir

from lib.knowledge import compose_interview, referenced
from lib.messages import parse, timeline


def put(root, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class TempRoot(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(shutil.rmtree, self.root, True)


class MessagesTest(TempRoot):
    def test_front_matter_describes_the_message(self):
        [message] = parse(
            '---\ndate: 2026-01-05\ntime: "9:30"\ndirection: received\nchannel: email\nfrom: Pat Recruiter\n---\nHello there, can we talk?\n',
            "email.md",
        )
        self.assertEqual(
            (message["date"], message["time"], message["direction"], message["channel"], message["from"]),
            ("2026-01-05", "09:30", "received", "email", "Pat Recruiter"),
        )
        self.assertNotIn("---", message["body"])

    def test_older_files_are_read_from_their_name(self):
        [message] = parse("Thank you, I will pass.\n", "linkedin-decline-pat-2026-01-07.md")
        self.assertEqual((message["date"], message["direction"], message["channel"]), ("2026-01-07", "sent", "linkedin"))

    def test_timeline_is_newest_first_and_shows_a_copy_once(self):
        put(self.root, "m/thread.md", "## 2026-01-02 10:00 · received · Pat\n\nHi\n\n## 2026-01-03 · sent · Sam\n\nYes please\n")
        put(self.root, "m/reply-2026-01-03.md", "---\ndate: 2026-01-03\ndirection: sent\n---\nYes please\n")
        put(self.root, "m/note-2026-01-04.md", "Call went well.\n")
        found = timeline(self.root, ["m/note-2026-01-04.md", "m/reply-2026-01-03.md", "m/thread.md"])
        self.assertEqual([m["date"] for m in found], ["2026-01-04", "2026-01-03", "2026-01-02"])
        self.assertEqual(found[1]["path"], "m/thread.md")


class KnowledgeTest(TempRoot):
    def test_a_job_file_refers_to_topics_by_link(self):
        put(self.root, "knowledge/sast.md", '---\ntitle: "SAST"\n---\n# SAST\n')
        put(self.root, "knowledge/dast.md", "# DAST\n")
        text = "[x](../../../knowledge/sast.md) and [gone](../../../knowledge/missing.md)"
        self.assertEqual([t["title"] for t in referenced(self.root, text)], ["SAST"])

    def test_shared_answers_are_merged_and_the_job_block_wins(self):
        put(
            self.root,
            "profile/interview/common-answers.md",
            "# Common answers\n\n### intro · Tell me about yourself\n\n- shared intro\n\n### company · About us?\n\n- shared company\n",
        )
        interview = (
            "# Interview\n\n## 1. Common questions\n\n[answers](../../../profile/interview/common-answers.md)\n\n"
            "### company · About us?\n\n- job company\n\n## 2. Role questions\n\n### Why? · `sast`\n"
        )
        shown = compose_interview(self.root, interview)
        self.assertIn("- shared intro", shown)
        self.assertIn("- job company", shown)
        self.assertNotIn("- shared company", shown)
        self.assertLess(shown.index("- shared intro"), shown.index("- job company"))
        self.assertIn("## 2. Role questions", shown)

    def test_without_the_link_the_file_is_shown_as_it_is(self):
        put(self.root, "profile/interview/common-answers.md", "### intro · Hi\n\n- shared\n")
        interview = "## 1. Common questions\n\n### intro · Hi\n\n- own\n"
        self.assertEqual(compose_interview(self.root, interview), interview)

    def test_index_lists_the_topics_and_their_jobs(self):
        job = add_job(self.root, "acme", "2026-01-engineer", "JOB-2026-001")
        put(self.root, "knowledge/sast.md", "# SAST\n")
        (job / "study-guide.md").write_text("[SAST](../../../knowledge/sast.md)\n", encoding="utf-8")
        result = script("build_index.py", [], self.root)
        self.assertEqual(result.code, 0, result.stderr)
        readme = (self.root / "knowledge" / "README.md").read_text(encoding="utf-8")
        self.assertIn("sast.md", readme)
        self.assertIn("[`JOB-2026-001`](../jobs/acme/2026-01-engineer/)", readme)


class FormatTest(TempRoot):
    def test_layout_changes_once_and_keeps_every_word(self):
        job = add_job(self.root, "acme", "2026-01-engineer", "JOB-2026-001")
        (job / "jd.md").write_text(
            "# Engineer\n\nResponsibilities\n• Review designs\n• Fix findings\n\nQualifications\n• Five years\n", encoding="utf-8"
        )
        dry = script("career.py", ["format", "--check"], self.root)
        self.assertEqual(dry.code, 1, dry.stdout)
        self.assertIn("• Review", (job / "jd.md").read_text(encoding="utf-8"))
        self.assertEqual(script("career.py", ["format", "--write"], self.root).code, 0)
        text = (job / "jd.md").read_text(encoding="utf-8")
        for expected in ("## Responsibilities", "## Requirements", "- Review designs", "- Five years", "JOB-2026-001"):
            self.assertIn(expected, text)
        self.assertEqual(script("career.py", ["format", "--check"], self.root).code, 0)


if __name__ == "__main__":
    unittest.main()
