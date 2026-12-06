"""The lifecycle of a job (one stepper for every view), the job tabs, the
renamed job files and the kinds of report."""

from __future__ import annotations

import shutil
import unittest

from helpers import add_job, script, temp_dir

from lib.snapshot import JOB_TABS, job_files, snapshot
from lib.status import lifecycle, lifecycle_text


def states(job, has=frozenset()):
    flow = lifecycle(job, has)
    return [s["state"] for s in flow["steps"]], flow["end"]


class LifecycleTest(unittest.TestCase):
    def test_open_jobs_mark_the_current_stage(self):
        self.assertEqual(states({"status": "analyzed"})[0], ["current", "todo", "todo", "todo", "todo"])
        self.assertEqual(states({"status": "interview"})[0], ["done", "done", "current", "todo", "todo"])
        self.assertEqual(lifecycle({"status": "following"})["steps"][0]["label"], "Following")

    def test_accepted_walks_the_whole_path(self):
        self.assertEqual(states({"status": "accepted"})[0], ["done"] * 5)
        self.assertIsNone(states({"status": "accepted"})[1])

    def test_declined_branches_off_where_the_job_really_was(self):
        # Declined right after the analysis: never applied, so no Applied date.
        job = {"status": "declined", "status_history": ["2026-12-05 | analyzed", "2026-12-05 | declined"], "contacted_at": "2026-12-02T14:42:00+07:00"}
        steps, end = states(job)
        self.assertEqual(steps, ["done", "off", "off", "off", "off"])
        self.assertEqual((end["key"], end["after"], end["date"]), ("declined", 0, "2026-12-05"))
        self.assertEqual(lifecycle_text(job), "✓ Analyzed → ✕ Declined")
        self.assertEqual(lifecycle_text({"status": "declined"}), "✓ Analyzed → ✕ Declined")
        # Declined an offer: the branch leaves after Offer, Accepted is never done.
        steps, end = states({"status": "declined"}, {"offer.md"})
        self.assertEqual(steps, ["done", "done", "done", "done", "off"])
        self.assertEqual(end["after"], 3)
        self.assertEqual(states({"status": "declined", "cv_used": "cv/x.pdf"})[1]["after"], 1)

    def test_closed_jobs_stop_after_the_furthest_stage(self):
        job = {"status": "rejected", "status_history": ["2026-11-01 | analyzed", "2026-11-03 | applied", "2026-11-10 | interview", "2026-11-20 | rejected"]}
        steps, end = states(job)
        self.assertEqual(steps, ["done", "done", "done", "off", "off"])
        self.assertEqual((end["key"], end["after"]), ("rejected", 2))
        self.assertEqual(lifecycle(job)["steps"][1]["date"], "2026-11-03")
        self.assertEqual(end["date"], "2026-11-20")
        self.assertEqual(lifecycle_text(job), "✓ Analyzed → ✓ Applied → ✓ Interview → ✕ Rejected")
        # Without a history: a rejected job was applied to; a skipped one was not.
        self.assertEqual(lifecycle({"status": "rejected"})["end"]["after"], 1)
        self.assertEqual(lifecycle({"status": "skipped"})["end"]["after"], 0)
        # interview.md is preparation, not proof of an interview; an offer file is proof.
        self.assertEqual(lifecycle({"status": "skipped", "cv_used": "cv/x.pdf"}, {"interview.md"})["end"]["after"], 1)
        self.assertEqual(lifecycle({"status": "skipped", "unemployment_reported": "2026-11"})["end"]["after"], 0)
        self.assertEqual(lifecycle({"status": "rejected"}, {"offer.md"})["end"]["after"], 3)
        # An analysis written after the application does not date the first stage.
        job = {"status": "applied", "parsed_at": "2026-09-18", "status_history": ["2026-09-15 | applied"]}
        self.assertIsNone(lifecycle(job)["steps"][0]["date"])
        self.assertEqual(lifecycle({"status": "skipped", "conversation_history": ["3 interview rounds"]})["end"]["after"], 0)

    def test_old_status_names_in_the_history_still_count(self):
        self.assertEqual(lifecycle({"status": "rejected", "status_history": ["2026-01-02 | interviewing"]})["reached"], 2)


class JobViewsTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir()
        self.addCleanup(shutil.rmtree, self.root, True)

    def test_snapshot_has_flow_tabs_and_report_kinds(self):
        folder = add_job(self.root, "acme", "2026-01-lead", "JOB-2026-001", status="applied")
        (folder / "study-plan.md").write_text("# Study\n", encoding="utf-8")  # an older name still shows
        (self.root / "reports").mkdir()
        (self.root / "reports" / "comparison-2026-01-a.md").write_text("# A\n", encoding="utf-8")
        (self.root / "reports" / "activity-2026-01-b.md").write_text("# B\n", encoding="utf-8")
        data = snapshot(self.root)
        job = data["jobs"][0]
        self.assertEqual(job["flow"]["steps"][1]["state"], "current")
        self.assertEqual(job["docs"], ["study-guide.md"])
        self.assertEqual([t["label"] for t in data["job_tabs"]], [label for _, label, _ in JOB_TABS])
        self.assertEqual({r["file"]: r["kind"] for r in data["reports"]}, {"comparison-2026-01-a.md": "comparison", "activity-2026-01-b.md": "activity"})
        self.assertIn("study-guide.md", job_files(self.root, job)["texts"])

    def test_show_prints_the_lifecycle(self):
        add_job(self.root, "acme", "2026-01-lead", "JOB-2026-001", status="interview")
        out = script("career.py", ["show", "1", "--plain"], self.root)
        self.assertEqual(out.code, 0, out.stderr)
        self.assertIn("✓ Analyzed → ✓ Applied → ● Interview → ○ Offer → ○ Accepted", out.stdout)
        md = script("career.py", ["show", "1", "--markdown"], self.root).stdout
        self.assertIn("**Stage:** ✓ Analyzed", md)

    def test_migrate_renames_old_job_files_and_their_links(self):
        folder = add_job(self.root, "acme", "2026-01-lead", "JOB-2026-001")
        (folder / "interview-prep.md").write_text("# Prep\n", encoding="utf-8")
        (folder / "README.md").write_text("# R\n\n[prep](interview-prep.md) · `interview-prep.md`\n", encoding="utf-8")
        dry = script("career.py", ["migrate"], self.root)
        self.assertIn("interview-prep.md -> interview.md", dry.stdout)
        self.assertTrue((folder / "interview-prep.md").exists())
        script("career.py", ["migrate", "--write"], self.root)
        self.assertTrue((folder / "interview.md").exists())
        self.assertFalse((folder / "interview-prep.md").exists())
        self.assertEqual((folder / "README.md").read_text(encoding="utf-8"), "# R\n\n[prep](interview.md) · `interview.md`\n")


if __name__ == "__main__":
    unittest.main()
