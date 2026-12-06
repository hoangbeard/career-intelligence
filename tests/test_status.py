"""One status vocabulary everywhere, and the decision line of a job README
kept in step with job.yml."""

from __future__ import annotations

import shutil
import unittest

from helpers import add_job, script, temp_dir

from lib.status import EMOJI, LABELS, STATUS_TO_LABEL, decision_line, shown, sync_decision_line

JOB = {"status": "skipped", "recommendation": "Apply", "match_score": 76, "career_score": 84}


class StatusTest(unittest.TestCase):
    def test_every_status_has_a_label_and_mark(self):
        names = {name for name, _, _ in LABELS}
        for status, name in STATUS_TO_LABEL.items():
            self.assertIn(name, names, status)
            self.assertIn(name, EMOJI)
        self.assertEqual(shown("following"), "🟢 Following")
        self.assertEqual(shown("new"), "⚪ Analyzed")  # an old name still reads

    def test_old_free_text_status_becomes_the_label_and_keeps_the_note(self):
        text = "# R · C\n\n> **Job ID:** X\n\n**Apply** · Match **76** · Career **84** · Bạn bỏ qua (2026-12-03), chưa nộp\n"
        out = sync_decision_line(text, JOB)
        self.assertIn(
            "**Apply** · Match **76**/100 (Good) · Career **84**/100 (Strong) · Status **⚫ Skipped** · Bạn bỏ qua (2026-12-03), chưa nộp",
            out,
        )
        self.assertIsNone(sync_decision_line(out, JOB))  # already current

    def test_new_line_follows_a_status_change(self):
        text = decision_line({**JOB, "status": "following"}) + "\n"
        self.assertIn("Status **🔵 Applied**", sync_decision_line(text, {**JOB, "status": "applied"}))

    def test_recommendation_only_in_the_readme_is_kept(self):
        text = "**Low Priority** · Match **55** · Career **60** · Status **analyzed**\n"
        out = sync_decision_line(text, {"status": "skipped", "match_score": 55, "career_score": 60})
        self.assertTrue(out.startswith("**Low Priority** · Match **55**/100 (Weak)"))

    def test_unscored_line_with_a_status(self):
        out = sync_decision_line("Status **⚫ Skipped** · not scored\n", {"status": "declined"})
        self.assertEqual(out, "Status **🟠 Declined** · not scored\n")

    def test_index_rewrites_the_decision_line(self):
        root = temp_dir()
        (root / "profile").mkdir()
        job = add_job(root, "acme", "2026-11-engineer", "JOB-2026-001", "rejected", "match_score: 70\n")
        (job / "README.md").write_text("# E · Acme\n\n**Apply** · Match **70** · Status **applied**\n", encoding="utf-8")
        self.assertIn("decision line differs", script("build_index.py", ["--check"], root).stderr)
        script("build_index.py", [], root)
        self.assertIn("Status **🔴 Rejected**", (job / "README.md").read_text(encoding="utf-8"))
        self.assertEqual(script("build_index.py", ["--check"], root).code, 0)
        shutil.rmtree(root, ignore_errors=True)


class LegacyStatusTest(unittest.TestCase):
    def test_migrate_renames_old_status_values_and_status_reports_them(self):
        root = temp_dir()
        (root / "profile").mkdir()
        for i, old in enumerate(["new", "watching", "interviewing"], 1):
            add_job(root, "acme", f"2026-0{i}-x", f"JOB-2026-00{i}", old)
        self.assertIn("old status names", script("doctor.py", ["--plain"], root).stdout)
        from migrate import migrate_status

        self.assertEqual(len(migrate_status(root, write=False)), 3)
        migrate_status(root, write=True)
        statuses = sorted(
            p.read_text(encoding="utf-8").split('status: "')[1].split('"')[0] for p in root.glob("jobs/*/*/job.yml")
        )
        self.assertEqual(statuses, ["analyzed", "following", "interview"])
        self.assertNotIn("old status names", script("doctor.py", ["--plain"], root).stdout)
        shutil.rmtree(root, ignore_errors=True)


class DedupeTest(unittest.TestCase):
    def test_source_links_folded_into_jd_appear_once(self):
        from migrate import dedupe_links

        self.assertEqual(dedupe_links("| JD | [jd.md](jd.md) · [original](jd.md) |"), "| JD | [jd.md](jd.md) |")
        self.assertEqual(dedupe_links("see `jd.md` / `jd.md`."), "see `jd.md`.")
        self.assertEqual(dedupe_links("[a](jd.md)\n[b](jd.md)"), "[a](jd.md)\n[b](jd.md)")


if __name__ == "__main__":
    unittest.main()
