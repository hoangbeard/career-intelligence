"""End-to-end tests for save.py and renumber_job.py with real git repos: one
bare "origin" and two clones standing in for two sessions (for example the
phone and the laptop)."""

import json
import unittest

from helpers import REPO_ROOT, add_job, git, script, temp_dir
from lib.paths import INSTANCE_MARKER, is_instance


def configure(repo, name):
    for key, value in (("user.name", name), ("user.email", f"{name}@example.com"), ("commit.gpgsign", "false")):
        git(repo, "config", key, value)


def two_sessions():
    """origin.git plus two clones, each with an instance marker and a data/ root."""
    base = temp_dir("career-intelligence-save-")
    origin = base / "origin.git"
    git(base, "init", "-q", "--bare", "-b", "main", str(origin))
    seed = base / "seed"
    git(base, "clone", "-q", str(origin), str(seed))
    configure(seed, "seed")
    (seed / INSTANCE_MARKER).write_text("")
    add_job(seed / "data", "acme", "2026-01-a", "JOB-2026-001")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "seed")
    git(seed, "push", "-q", "origin", "main")
    clones = []
    for name in ("phone", "laptop"):
        directory = base / name
        git(base, "clone", "-q", str(origin), str(directory))
        configure(directory, name)
        clones.append(directory)
    return clones


def index_jobs(repo):
    return json.loads((repo / "data" / "jobs" / "index.json").read_text(encoding="utf-8"))["jobs"]


class SaveTest(unittest.TestCase):
    def test_save_commits_pushes_and_the_other_session_sees_the_job(self):
        phone, laptop = two_sessions()
        add_job(phone / "data", "globex", "2026-02-b", "JOB-2026-002")
        r = script("save.py", ["Analyze Globex JD"], phone / "data")
        self.assertEqual(r.code, 0, r.stderr)
        self.assertIn("pushed", r.stdout)
        git(laptop, "pull", "-q")
        self.assertEqual([j["id"] for j in index_jobs(laptop)], ["JOB-2026-001", "JOB-2026-002"])

    def test_two_sessions_that_pick_the_same_id_the_later_save_renumbers_its_job(self):
        phone, laptop = two_sessions()
        add_job(phone / "data", "globex", "2026-02-b", "JOB-2026-002")
        job = add_job(laptop / "data", "initech", "2026-02-c", "JOB-2026-002")
        (job / "report.md").write_text("# Report\n\n> **Job ID:** JOB-2026-002 · **Job Name:** `initech/2026-02-c`\n")
        (laptop / "data/jobs/initech/company.md").write_text("| 2026-02 | Engineer | JOB-2026-002 | new |\n")
        self.assertEqual(script("save.py", ["phone job"], phone / "data").code, 0)

        # Both sessions changed the generated index too: that conflict is solved by rebuilding it.
        r = script("save.py", ["laptop job"], laptop / "data")
        self.assertEqual(r.code, 0, r.stderr)
        self.assertIn("JOB-2026-002 was taken, now JOB-2026-003", r.stdout)

        git(phone, "pull", "-q")
        self.assertEqual(
            [f"{j['id']} {j['name']}" for j in index_jobs(phone)],
            ["JOB-2026-001 acme/2026-01-a", "JOB-2026-002 globex/2026-02-b", "JOB-2026-003 initech/2026-02-c"],
        )
        report = (phone / "data/jobs/initech/2026-02-c/report.md").read_text()
        self.assertIn("**Job ID:** JOB-2026-003", report)
        profile = (phone / "data/jobs/initech/company.md").read_text()
        self.assertIn("JOB-2026-003", profile, "the company profile follows the new ID")

    def test_two_sessions_appending_to_memory_both_lines_are_kept(self):
        phone, laptop = two_sessions()
        for repo in (phone, laptop):
            (repo / ".gitattributes").write_text((REPO_ROOT / ".gitattributes").read_text())
            (repo / "data" / "memory.md").write_text("# Memory\n\n- seed\n")
        git(phone, "add", "-A")
        git(phone, "commit", "-q", "-m", "memory file")
        git(phone, "push", "-q")
        git(laptop, "fetch", "-q")
        git(laptop, "reset", "-q", "--hard", "origin/main")

        with (phone / "data" / "memory.md").open("a") as f:
            f.write("- phone fact\n")
        self.assertEqual(script("save.py", ["phone memory"], phone / "data").code, 0)
        with (laptop / "data" / "memory.md").open("a") as f:
            f.write("- laptop fact\n")
        r = script("save.py", ["laptop memory"], laptop / "data")
        self.assertEqual(r.code, 0, r.stderr)

        git(phone, "pull", "-q")
        memory = (phone / "data" / "memory.md").read_text()
        self.assertIn("- phone fact", memory)
        self.assertIn("- laptop fact", memory)
        self.assertNotIn("<<<<<<<", memory)

    def test_a_real_conflict_stops_save_and_keeps_the_local_commit(self):
        phone, laptop = two_sessions()

        def notes(repo):
            return repo / "data/jobs/acme/2026-01-a/notes.md"

        notes(phone).write_text("phone version\n")
        self.assertEqual(script("save.py", ["phone notes"], phone / "data").code, 0)
        notes(laptop).write_text("laptop version\n")
        r = script("save.py", ["laptop notes"], laptop / "data")
        self.assertEqual(r.code, 1)
        self.assertIn("conflict in data/jobs/acme/2026-01-a/notes.md", r.stderr)
        self.assertEqual(git(laptop, "log", "-1", "--format=%s"), "laptop notes")
        self.assertEqual(git(laptop, "status", "--porcelain"), "")

    def test_a_rejecting_hook_is_reported_without_blaming_signing(self):
        phone, _ = two_sessions()
        # Even with signing on, a hook runs first and git never gets to sign.
        for key, value in (("commit.gpgsign", "true"), ("core.hooksPath", ".git/hooks")):
            git(phone, "config", key, value)
        hook = phone / ".git" / "hooks" / "pre-commit"
        add_job(phone / "data", "globex", "2026-02-b", "JOB-2026-002")
        for body, expected in (("echo 'blocked: secret found' >&2", "blocked: secret found"), (":", "(no output")):
            hook.write_text(f"#!/bin/sh\n{body}\nexit 1\n")
            hook.chmod(0o755)
            r = script("save.py", ["add job"], phone / "data")
            self.assertEqual(r.code, 1)
            self.assertIn("git hook rejected it", r.stderr)
            self.assertIn(expected, r.stderr)
            self.assertNotIn("signing", r.stderr)

    def test_a_signing_failure_says_to_unlock_the_signing_agent(self):
        phone, _ = two_sessions()
        # A signing program that always fails, like a locked agent.
        for key, value in (("commit.gpgsign", "true"), ("gpg.format", "openpgp"), ("gpg.program", "false")):
            git(phone, "config", key, value)
        add_job(phone / "data", "globex", "2026-02-b", "JOB-2026-002")
        r = script("save.py", ["add job"], phone / "data")
        self.assertEqual(r.code, 1)
        self.assertIn("commit signing failed", r.stderr)

    def test_save_stops_on_a_value_it_cannot_read_and_commits_nothing(self):
        phone, _ = two_sessions()
        add_job(phone / "data", "globex", "2026-02-b", "JOB-2026-002", extra='location: "said "later" today"\n')
        r = script("save.py", ["add job"], phone / "data")
        self.assertEqual(r.code, 1)
        self.assertIn("jobs/globex/2026-02-b/job.yml:9:", r.stderr)
        self.assertEqual(git(phone, "log", "-1", "--format=%s"), "seed")

    # Cloud sessions: a work branch (claude/...) is saved to itself, carries
    # the default branch, and `career merge` brings it onto the default branch.

    def test_save_on_a_new_work_branch_pushes_it_and_merges_the_default_branch_in(self):
        phone, laptop = two_sessions()
        git(phone, "checkout", "-q", "-b", "claude/analyze-globex")
        add_job(laptop / "data", "initech", "2026-02-c", "JOB-2026-002")
        self.assertEqual(script("save.py", ["laptop job"], laptop / "data").code, 0)

        add_job(phone / "data", "globex", "2026-02-b", "JOB-2026-003")
        r = script("save.py", ["Analyze Globex JD"], phone / "data")
        self.assertEqual(r.code, 0, r.stderr)
        self.assertIn("pushed to origin/claude/analyze-globex", r.stdout)
        git(phone, "merge-base", "--is-ancestor", "origin/main", "HEAD")  # raises if main is not in the branch
        self.assertEqual([j["id"] for j in index_jobs(phone)], ["JOB-2026-001", "JOB-2026-002", "JOB-2026-003"])

        # On the default branch the work branch fast-forwards.
        git(laptop, "fetch", "-q")
        r = script("merge_branch.py", ["origin/claude/analyze-globex"], laptop / "data")
        self.assertEqual(r.code, 0, r.stderr)
        self.assertEqual(git(laptop, "rev-parse", "HEAD"), git(laptop, "rev-parse", "origin/claude/analyze-globex"))

    def test_merge_gives_the_work_branch_job_a_new_id_when_main_took_it_first(self):
        phone, laptop = two_sessions()
        git(phone, "checkout", "-q", "-b", "claude/analyze-globex")
        add_job(phone / "data", "globex", "2026-02-b", "JOB-2026-002")
        self.assertEqual(script("save.py", ["phone job"], phone / "data").code, 0)
        # Main moved on after the branch was saved, with the same ID.
        add_job(laptop / "data", "initech", "2026-02-c", "JOB-2026-002")
        self.assertEqual(script("save.py", ["laptop job"], laptop / "data").code, 0)

        r = script("merge_branch.py", ["origin/claude/analyze-globex"], laptop / "data")
        self.assertEqual(r.code, 0, r.stderr)
        self.assertIn("JOB-2026-002 was taken, now JOB-2026-003", r.stdout)
        self.assertEqual(
            [f"{j['id']} {j['name']}" for j in index_jobs(laptop)],
            ["JOB-2026-001 acme/2026-01-a", "JOB-2026-002 initech/2026-02-c", "JOB-2026-003 globex/2026-02-b"],
        )
        self.assertEqual(git(laptop, "status", "--porcelain"), "")

    def test_a_real_conflict_with_main_saves_the_branch_and_merge_changes_nothing(self):
        phone, laptop = two_sessions()
        notes = "data/jobs/acme/2026-01-a/notes.md"
        git(phone, "checkout", "-q", "-b", "claude/notes")
        (phone / notes).write_text("phone version\n")
        self.assertEqual(script("save.py", ["phone notes"], phone / "data").code, 0)
        (laptop / notes).write_text("laptop version\n")
        self.assertEqual(script("save.py", ["laptop notes"], laptop / "data").code, 0)

        (phone / "data/memory.md").write_text("# Memory\n")
        r = script("save.py", ["more phone work"], phone / "data")
        self.assertEqual(r.code, 0, r.stderr)
        self.assertIn("pushed to origin/claude/notes", r.stdout)
        self.assertIn(f"conflict in {notes}", r.stdout)
        self.assertEqual(git(phone, "status", "--porcelain"), "")

        head = git(laptop, "rev-parse", "HEAD")
        git(laptop, "fetch", "-q")
        r = script("merge_branch.py", ["origin/claude/notes"], laptop / "data")
        self.assertEqual(r.code, 1)
        self.assertIn(f"conflict in {notes}", r.stderr)
        self.assertEqual(git(laptop, "rev-parse", "HEAD"), head)
        self.assertEqual(git(laptop, "status", "--porcelain"), "")

    # Only in the skeleton: in a private instance <repo>/data is the user's
    # real data, and this test must never save it.
    @unittest.skipIf(is_instance(), "running inside a private instance")
    def test_save_refuses_to_run_in_the_plugin_repository(self):
        # With no data root variable the data root is <repo>/data, which does not exist here.
        r = script("save.py", ["x"], "")
        self.assertEqual(r.code, 1)
        self.assertRegex(r.stderr, r"No career-intelligence workspace|plugin itself")

    def test_save_keeps_a_merge_from_the_skeleton_upstream(self):
        phone, laptop = two_sessions()
        # An unrelated "upstream" history merged into the instance, like a skeleton update.
        upstream = phone.parent / "upstream"
        git(phone.parent, "init", "-q", "-b", "main", str(upstream))
        configure(upstream, "up")
        (upstream / "SKELETON.md").write_text("skeleton\n")
        git(upstream, "add", "-A")
        git(upstream, "commit", "-q", "-m", "skeleton")
        skeleton_head = git(upstream, "rev-parse", "HEAD")
        git(phone, "fetch", "-q", str(upstream), "main:refs/remotes/upstream/main")
        git(phone, "merge", "-q", "--allow-unrelated-histories", "--no-edit", "upstream/main")

        # Another session pushes first, so the merge must be carried over a new remote commit.
        add_job(laptop / "data", "globex", "2026-02-b", "JOB-2026-002")
        self.assertEqual(script("save.py", ["laptop job"], laptop / "data").code, 0)

        add_job(phone / "data", "initech", "2026-02-c", "JOB-2026-003")
        r = script("save.py", ["phone job after skeleton merge"], phone / "data")
        self.assertEqual(r.code, 0, r.stderr)
        # The skeleton commit is still an ancestor: future upstream merges stay clean.
        git(phone, "merge-base", "--is-ancestor", skeleton_head, "HEAD")
        subjects = git(phone, "log", "--format=%s").split("\n")
        self.assertEqual(subjects.count("skeleton"), 1, "skeleton commit not duplicated")

    def test_save_pushes_without_rebasing_when_the_remote_has_nothing_new(self):
        phone, _ = two_sessions()
        git(phone, "commit", "-q", "--allow-empty", "-m", "local only")
        before = git(phone, "rev-parse", "HEAD")
        add_job(phone / "data", "globex", "2026-02-b", "JOB-2026-002")
        self.assertEqual(script("save.py", ["add job"], phone / "data").code, 0)
        git(phone, "merge-base", "--is-ancestor", before, "HEAD")


if __name__ == "__main__":
    unittest.main()
