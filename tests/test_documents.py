"""Job documents: the messages timeline, the shared knowledge library and
answers, and `career format`. All names are made up."""

from __future__ import annotations

import shutil
import unittest

from helpers import add_job, script, temp_dir

from lib.knowledge import compose_interview, referenced
from lib.messages import conversations, parse, timeline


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

    def test_each_person_has_their_own_conversation(self):
        put(self.root, "m/linkedin-pat-lee.md", "---\ndirection: received\nfrom: Pat Lee (Recruiter, Acme)\n---\n## 2026-01-02 10:00 · received · Pat Lee\n\nA role for you\n\n## 2026-01-02 11:00 · sent · Sam\n\nTell me more\n")
        put(self.root, "m/linkedin-robin.md", "## 2026-01-02 12:00 · received · Robin Trần\n\nSame role\n\n## 2026-01-02 13:00 · sent · Sam → Robin\n\nThank you\n")
        put(self.root, "m/linkedin-decline-robin-2026-01-03.md", "Thank you\n")
        put(self.root, "m/note-2026-01-04.md", "---\ndirection: note\ncontact: Ana\n---\nCalled about the role\n")
        paths = ["m/linkedin-pat-lee.md", "m/linkedin-robin.md", "m/linkedin-decline-robin-2026-01-03.md", "m/note-2026-01-04.md"]
        thread, people = conversations(self.root, paths, "Pat Lee (Acme) — https://example.com/pat")
        self.assertEqual([p["name"] for p in people], ["Pat Lee", "Robin Trần", "Ana"])
        self.assertEqual([p["main"] for p in people], [True, False, False])
        self.assertEqual([p["count"] for p in people], [2, 3, 1])
        self.assertEqual(people[0]["role"], "Acme")
        self.assertEqual({m["contact"] for m in thread if "linkedin-robin" in m["path"]}, {"Robin Trần"})

    def test_a_name_in_any_script_is_a_contact(self):
        names = ["李伟", "Анна Иванова", "प्रिया", "かな", "がな"]
        for n, name in enumerate(names):
            put(self.root, f"m/{n}.md", f"---\ndirection: received\nfrom: {name}\ndate: 2026-01-0{n + 1}\n---\nHello from {n}\n")
        put(self.root, "m/b.md", "---\ndirection: sent\nto: Do Anh\ndate: 2026-01-07\n---\nHi\n")
        thread, people = conversations(self.root, [f"m/{n}.md" for n in range(len(names))] + ["m/b.md"], "Đỗ Anh")
        self.assertEqual([p["name"] for p in people], ["Đỗ Anh", *names])
        self.assertEqual([p["count"] for p in people], [1] * 6)
        self.assertTrue(all(m["contact"] for m in thread))

    def test_an_arrow_names_the_sender_and_the_addressee(self):
        put(self.root, "m/t.md", "## 2026-01-02 10:00 · sent · Sam → Pat Lee\n\nHi\n")
        [message], _ = conversations(self.root, ["m/t.md"])
        self.assertEqual((message["from"], message["to"], message["contact"]), ("Sam", "Pat Lee", "Pat Lee"))

    def test_one_person_written_in_several_ways_is_one_contact(self):
        put(self.root, "m/a.md", "---\ndirection: received\nfrom: Jay\ndate: 2026-01-02\n---\nHello\n")
        put(self.root, "m/b.md", "---\ndirection: sent\nfrom: Sam\nto: Jane Doe\ndate: 2026-01-03\n---\nHi\n")
        _, people = conversations(self.root, ["m/a.md", "m/b.md"], "Jane Doe (Jay), Talent Lead; interview feedback from Lee")
        self.assertEqual([(p["name"], p["main"], p["count"]) for p in people], [("Jane Doe", True, 2)])

    def test_a_main_contact_without_messages_is_listed(self):
        _, people = conversations(self.root, [], "Pat (Recruiter)")
        self.assertEqual([(p["name"], p["main"], p["count"]) for p in people], [("Pat", True, 0)])
        self.assertEqual(conversations(self.root, [], "")[1], [])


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
