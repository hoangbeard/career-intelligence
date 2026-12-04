import json
import unittest

from helpers import add_job, script, temp_dir
from guard import forbidden_paths
from lib.paths import INSTANCE_MARKER
from migrate import migrate, migrate_metadata


class GuardTest(unittest.TestCase):
    def test_blocks_data_and_the_instance_marker_in_the_skeleton_only(self):
        paths = [
            "README.md",
            "data/profile/career-profile.md",
            "./data/jobs/x/metadata.yml",
            INSTANCE_MARKER,
            "examples/demo-data/INDEX.md",
        ]
        self.assertEqual(
            forbidden_paths(paths, False),
            ["data/profile/career-profile.md", "./data/jobs/x/metadata.yml", INSTANCE_MARKER],
        )
        self.assertEqual(forbidden_paths(paths, True), [])

    def test_passes_on_this_repository(self):
        r = script("guard.py")
        self.assertEqual(r.code, 0, r.stderr)


class MigrateTest(unittest.TestCase):
    def test_turns_v4_metadata_into_v5_and_keeps_everything_else(self):
        v4 = '# comment\nid: "JOB-2025-001"\nname: "a/2025-01-x"\neng_grc_ratio: "70/30"\nnotes: "kept"\n'
        text, notes = migrate_metadata(v4)
        self.assertEqual(
            text, '# comment\nschema: 5\nid: "JOB-2025-001"\nname: "a/2025-01-x"\nrole_mix: "70/30"\nnotes: "kept"\n'
        )
        self.assertEqual(notes, ["add schema: 5", "eng_grc_ratio -> role_mix"])
        self.assertEqual(migrate_metadata(text)[1], [], "second run changes nothing")

    def test_dry_run_writes_nothing_write_applies_second_run_is_a_no_op(self):
        root = temp_dir()
        job = add_job(root, "a", "2025-01-x", "JOB-2025-001", extra='eng_grc_ratio: "70/30"\n')
        meta = job / "metadata.yml"
        (job / "job.yml").rename(meta)
        meta.write_text(meta.read_text().replace("schema: 6\n", ""))
        (root / "profile/work-history").mkdir(parents=True)
        (root / "profile/career-profile.md").write_text("# Hồ sơ\n\nNội dung cũ [cv](cv/missing.md)\n", encoding="utf-8")
        (root / "profile/work-history/README.md").write_text("# Index\n")
        before = meta.read_text()

        dry = migrate(root, [])
        self.assertEqual(len(dry["changes"]), 4)
        self.assertEqual(dry["broken"], ["profile/career-profile.md -> cv/missing.md"])
        self.assertEqual(meta.read_text(), before, "dry run writes nothing")

        migrate(root, ["--write", "--name", "Mai Nguyen", "--language", "vi", "--timezone", "+07:00", "--currency", "VND"])
        profile = (root / "profile/career-profile.md").read_text(encoding="utf-8")
        self.assertTrue(
            profile.startswith('---\nname: "Mai Nguyen"\nlanguage: "vi"\ntimezone: "+07:00"\ncurrency: "VND"')
        )
        self.assertIn('cv_file_pattern: "MaiNguyen_<Company>_<Role>"', profile)
        self.assertIn("# Hồ sơ\n\nNội dung cũ", profile, "old text kept")
        self.assertTrue((root / "profile/work-history/_index.md").exists())
        self.assertFalse(meta.exists())
        data = (job / "job.yml").read_text()
        self.assertRegex(data, r"(?m)^schema: 6$")
        self.assertRegex(data, r'(?m)^role_mix: "70/30"$')
        self.assertEqual(migrate(root, ["--write"])["changes"], [], "second run is a no-op")

    def _old_company_layout(self):
        root = temp_dir()
        job = add_job(root, "acme", "2026-01-a", "JOB-2026-001")
        (root / "companies/acme").mkdir(parents=True)
        (root / "companies/acme/profile.md").write_text('---\ncompany: "Acme"\n---\nSee companies/client/profile.md\n')
        (root / "companies/client").mkdir()
        (root / "companies/client/profile.md").write_text('---\ncompany: "Client"\n---\n')
        (root / "reports").mkdir()
        (root / "reports/comparison.md").write_text("`companies/acme/profile.md`\n")
        (root / "memory.md").write_text("- see companies/acme/profile.md\n")
        (job / "report.md").write_text(
            "Profile: companies/acme/profile.md, [ITviec](https://itviec.com/companies/acme/profile.md)\n"
        )
        kept = {
            job / "source.md": "companies/acme/profile.md\n",
            job / "jd.md": "companies/acme/profile.md\n",
            job / "artifacts/sent.md": "companies/acme/profile.md\n",
        }
        (job / "artifacts").mkdir()
        for path, text in kept.items():
            path.write_text(text)
        return root, job, kept

    def test_moves_company_profiles_into_jobs_and_updates_paths(self):
        root, job, kept = self._old_company_layout()

        dry = migrate(root, [])
        self.assertIn("companies/acme/profile.md -> jobs/acme/company.md", dry["changes"])
        self.assertTrue((root / "companies/acme/profile.md").exists(), "dry run writes nothing")

        migrate(root, ["--write"])
        self.assertFalse((root / "companies").exists())
        self.assertIn("See jobs/client/README.md", (root / "jobs/acme/README.md").read_text())
        self.assertTrue((root / "jobs/client/README.md").exists(), "a company without a job moves too")
        self.assertEqual((root / "reports/comparison.md").read_text(), "`jobs/acme/README.md`\n")
        self.assertEqual((root / "memory.md").read_text(), "- see jobs/acme/README.md\n")
        self.assertEqual(
            (job / "analysis.md").read_text(),
            "Profile: jobs/acme/README.md, [ITviec](https://itviec.com/companies/acme/profile.md)\n",
            "external URLs stay as they are",
        )
        self.assertFalse((job / "source.md").exists(), "the JD as received goes: jd.md has it")
        self.assertEqual((job / "jd.md").read_text(), kept[job / "jd.md"], "jd.md is kept as it was")
        self.assertEqual((job / "files/sent.md").read_text(), kept[job / "artifacts/sent.md"], "sent files are kept as sent")
        self.assertEqual(migrate(root, ["--write"])["changes"], [], "second run is a no-op")

    def test_a_company_at_both_places_is_a_conflict_and_nothing_is_lost(self):
        root, job, _ = self._old_company_layout()
        (root / "jobs/acme/company.md").write_text("newer\n")

        result = migrate(root, ["--write"])
        self.assertEqual(len(result["conflicts"]), 1)
        self.assertEqual((root / "jobs/acme/README.md").read_text(), "newer\n")
        self.assertTrue((root / "companies/acme/profile.md").exists())
        self.assertIn("companies/acme/profile.md", (job / "analysis.md").read_text(), "path stays valid")
        self.assertTrue((root / "jobs/client/README.md").exists(), "other companies still move")
        self.assertRegex(script("doctor.py", [], root).stdout, r"still in companies/")


class LayoutMigrationTest(unittest.TestCase):
    """Schema 5 job folders -> schema 6."""

    def old_job(self):
        root = temp_dir()
        (root / "profile").mkdir()
        (root / "profile/career-profile.md").write_text('---\nname: "Mai"\ncv_file_pattern: "MaiNguyen_<Company>_<Role>"\n---\n')
        job = add_job(root, "acme", "2026-01-a", "JOB-2026-001",
                      extra='report: "jobs/acme/2026-01-a/report.md"\ncv_markdown: "jobs/acme/2026-01-a/artifacts/cv.md"\n'
                            'cv_pdf: "jobs/acme/2026-01-a/artifacts/MaiNguyen_Acme_Lead.pdf"\ninterview_prep: null\n')
        meta = job / "metadata.yml"
        (job / "job.yml").rename(meta)
        meta.write_text(meta.read_text().replace("schema: 6", "schema: 5"))
        (root / "jobs/acme/company.md").write_text('---\ncompany: "Acme"\n---\n# Acme\n')
        (job / "jd.md").write_text("# JD\n")
        (job / "source.pdf").write_bytes(b"%PDF")
        (job / "source-2026-02-01.md").write_text("A repost with a new benefit.\n")
        (job / "report.md").write_text("# Report\n\n[CV](artifacts/cv.md) · [company](../company.md) · [JD](source.pdf)\n")
        (job / "CONTEXT.md").write_text("# CONTEXT\n\n> **Job ID:** JOB-2026-001\n\n## Now\n\n- Next: call Sam on 2026-01-20\n- Blocker: none\n")
        (job / "notes.md").write_text("# Notes\n\n- floor 100\n")
        (job / "artifacts/cv-preview").mkdir(parents=True)
        (job / "artifacts/cv-preview/page-01.png").write_bytes(b"png")
        (job / "artifacts/cv.md").write_text("---\nname: A\nheader:\n  - text: x\n---\n")
        (job / "artifacts/MaiNguyen_Acme_Lead.pdf").write_bytes(b"%PDF")
        (job / "artifacts/linkedin-reply-sam.md").write_text("Hi Sam\n")
        (job / "artifacts/offer-letter.pdf").write_bytes(b"%PDF")
        (root / "INDEX.md").write_text("old\n")
        (root / "memory.md").write_text("- see jobs/acme/company.md and INDEX.md\n")
        return root, job

    def test_job_folder_moves_to_the_new_layout(self):
        root, job = self.old_job()
        dry = migrate(root, [])
        self.assertTrue(any("metadata.yml -> job.yml" in c for c in dry["changes"]), dry["changes"])
        self.assertTrue((job / "metadata.yml").exists(), "dry run writes nothing")

        migrate(root, ["--write"])
        names = sorted(p.relative_to(job).as_posix() for p in job.rglob("*") if p.is_file())
        self.assertEqual(names, [
            "analysis.md", "cv/MaiNguyen_Acme_Lead.pdf", "cv/cv.md", "files/offer-letter.pdf", "jd.md", "job.yml",
            "messages/linkedin-reply-sam.md", "notes.md",
        ])
        data = (job / "job.yml").read_text()
        self.assertIn("schema: 6", data)
        self.assertIn('cv_pdf: "cv/MaiNguyen_Acme_Lead.pdf"', data)
        self.assertIn('next_step: "call Sam on 2026-01-20"', data)
        self.assertIn("blocker: null", data)
        for gone in ("report:", "cv_markdown:", "interview_prep:"):
            self.assertNotIn(gone, data)
        self.assertIn("A repost with a new benefit.", (job / "jd.md").read_text(), "extra copies join jd.md")
        notes = (job / "notes.md").read_text()
        self.assertIn("- floor 100", notes)
        self.assertIn("## Agent brief", notes)
        self.assertEqual((job / "analysis.md").read_text(), "# Report\n\n[CV](cv/cv.md) · [company](../README.md) · [JD](jd.md)\n")
        self.assertTrue((root / "jobs/acme/README.md").exists())
        self.assertFalse((root / "INDEX.md").exists())
        self.assertEqual((root / "memory.md").read_text(), "- see jobs/acme/README.md and jobs/README.md\n")
        self.assertEqual(migrate(root, ["--write"])["changes"], [], "second run is a no-op")
        self.assertEqual(script("build_index.py", [], root).code, 0)
        self.assertEqual(script("build_index.py", ["--check"], root).code, 0)


class DoctorTest(unittest.TestCase):
    def test_reports_profile_open_jobs_with_next_steps_and_the_next_id(self):
        root = temp_dir()
        self.assertEqual(script("init.py", [str(root)]).code, 0)
        job = add_job(root, "acme", "2026-01-a", "JOB-2026-004", status="interviewing")
        (job / "CONTEXT.md").write_text(
            "# CONTEXT\n\n## Now\n\n- Status: interviewing\n- Next: 2026-11-03 panel interview\n"
        )
        r = script("doctor.py", [], root)
        self.assertEqual(r.code, 0, r.stderr)
        self.assertIn("career profile: not filled in yet", r.stdout)
        self.assertIn("work history: empty", r.stdout)
        self.assertRegex(r.stdout, r"JOB-2026-004 interviewing .*next: 2026-11-03 panel interview")
        self.assertRegex(r.stdout, r"next ID JOB-\d{4}-\d{3}")

    def test_never_fails_at_session_start_even_without_data(self):
        r = script("doctor.py", ["--session-start"], "/nonexistent/career-intelligence-data")
        self.assertEqual(r.code, 0)
        self.assertRegex(r.stdout, r"problem|onboarding")


if __name__ == "__main__":
    unittest.main()
