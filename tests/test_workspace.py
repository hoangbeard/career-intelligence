"""Workspaces: `career init` in an empty repo, finding the workspace from any
folder inside it, the quiet session hook, and upgrading an old instance."""

import json
import os
import shutil
import subprocess
import sys
import unittest

from helpers import REPO_ROOT, add_job, git, temp_dir
from lib.paths import LEGACY_INSTANCE_MARKER, WORKSPACE_MARKER, find_workspace

CLI = REPO_ROOT / "scripts" / "career.py"


def career(cwd, *args, env_extra=None, cli=CLI):
    env = {k: v for k, v in os.environ.items() if k not in ("CAREER_INTELLIGENCE_DATA", "CLAUDE_PROJECT_DIR")}
    env.update(env_extra or {})
    return subprocess.run([sys.executable, str(cli), *args], cwd=cwd, env=env, capture_output=True, text=True)


def empty_repo():
    repo = temp_dir("career-workspace-")
    git(repo, "init", "-q", "-b", "main")
    for key, value in (("user.name", "t"), ("user.email", "t@example.com"), ("commit.gpgsign", "false")):
        git(repo, "config", key, value)
    return repo


class WorkspaceTest(unittest.TestCase):
    def test_init_turns_an_empty_repo_into_a_workspace_and_save_commits_it(self):
        repo = empty_repo()
        r = career(repo, "init")
        self.assertEqual(r.returncode, 0, r.stderr)
        for path in (WORKSPACE_MARKER, "AGENTS.md", "CLAUDE.md", ".gitignore", ".gitattributes",
                     "profile/career-profile.md", "jobs", "reports", "memory.md"):
            self.assertTrue((repo / path).exists(), path)
        self.assertEqual(json.loads((repo / WORKSPACE_MARKER).read_text())["data"], ".")
        r = career(repo, "save", "Set up workspace")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("jobs/README.md", git(repo, "ls-files"))

    def init_from(self, *where):
        """`career init` run by a copy of the plugin installed at `where`."""
        plugin = temp_dir().joinpath(*where)
        for name in ("scripts", "templates", ".claude-plugin"):
            shutil.copytree(REPO_ROOT / name, plugin / name, ignore=shutil.ignore_patterns("__pycache__"))
        repo = empty_repo()
        r = career(repo, "init", cli=plugin / "scripts" / "career.py")
        self.assertEqual(r.returncode, 0, r.stderr)
        return repo / ".claude/settings.json"

    def test_init_from_our_marketplace_names_it_and_grants_no_permissions(self):
        path = self.init_from("plugins", "cache", "career-intelligence", "career-intelligence", "1.0.0")
        settings = json.loads(path.read_text())
        self.assertIn("career-intelligence@career-intelligence", settings["enabledPlugins"])
        # The plugin never grants itself permissions: the user decides.
        self.assertNotIn("permissions", settings)

    def test_init_from_a_claude_ai_copy_does_not_add_the_plugin_a_second_time(self):
        path = self.init_from("plugins", "synced", "org_user", "career-intelligence~g1")
        self.assertFalse(path.exists())

    def test_init_adds_the_career_sync_workflow_pinned_to_this_plugin_version(self):
        repo = empty_repo()
        career(repo, "init")
        version = json.loads((REPO_ROOT / ".claude-plugin/plugin.json").read_text())["version"]
        text = (repo / ".github/workflows/career-sync.yml").read_text()
        self.assertIn(f'PLUGIN_VERSION: "{version}"', text)
        self.assertNotIn("{{version}}", text)
        self.assertRegex(text, r"\n# career-sync checksum: [0-9a-f]{64}\n$")

    def test_migrate_adds_updates_or_keeps_the_career_sync_workflow(self):
        repo = empty_repo()
        career(repo, "init")
        workflow = repo / ".github/workflows/career-sync.yml"
        current = workflow.read_text()
        self.assertNotIn("career-sync", career(repo, "migrate").stdout)

        workflow.unlink()
        r = career(repo, "migrate", "--write")
        self.assertIn("add .github/workflows/career-sync.yml", r.stdout)
        self.assertEqual(workflow.read_text(), current)

        # Written by an earlier version and never edited: replaced.
        import hashlib

        body = current[: current.index("\n# career-sync checksum:")].replace('PLUGIN_VERSION: "', 'PLUGIN_VERSION: "0.')
        workflow.write_text(f"{body}\n# career-sync checksum: {hashlib.sha256(body.encode()).hexdigest()}\n")
        r = career(repo, "migrate", "--write")
        self.assertIn("career-sync.yml: update to the current version", r.stdout)
        self.assertEqual(workflow.read_text(), current)

        # Edited by the user: kept.
        workflow.write_text(current.replace('KEEP_DAYS: "14"', 'KEEP_DAYS: "30"'))
        r = career(repo, "migrate", "--write")
        self.assertIn("you edited it, so it is kept", r.stdout)
        self.assertIn('KEEP_DAYS: "30"', workflow.read_text())

    def test_init_never_overwrites(self):
        repo = empty_repo()
        (repo / "AGENTS.md").write_text("mine")
        career(repo, "init")
        self.assertEqual((repo / "AGENTS.md").read_text(), "mine")

    def test_commands_find_the_workspace_from_a_subfolder(self):
        repo = empty_repo()
        career(repo, "init")
        job = add_job(repo, "acme", "2026-01-a", "JOB-2026-004")
        r = career(job, "next-id", "2026")
        self.assertEqual(r.stdout.strip(), "JOB-2026-005", r.stderr)
        self.assertEqual(find_workspace(job), (repo, repo))

    def test_session_hook_is_silent_in_other_projects(self):
        project = temp_dir("other-project-")
        (project / "main.py").write_text("print(1)\n")
        r = career(project, "status", "--session-start")
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_session_hook_offers_setup_in_an_empty_repo(self):
        r = career(empty_repo(), "status", "--session-start")
        self.assertEqual(r.returncode, 0)
        self.assertIn("set me up", r.stdout)

    def test_session_hook_json_shows_the_person_a_message(self):
        repo = empty_repo()
        r = career(repo, "status", "--session-start", "--hook-json")
        out = json.loads(r.stdout)
        self.assertIn("set me up", out["systemMessage"])
        self.assertIn("set me up", out["hookSpecificOutput"]["additionalContext"])
        career(repo, "init")
        add_job(repo, "acme", "2026-01-a", "JOB-2026-001", status="applied", extra='next_step: "Follow up on 2026-01-20"\n')
        out = json.loads(career(repo, "status", "--session-start", "--hook-json").stdout)
        self.assertIn("1 jobs", out["systemMessage"].replace("1 job;", "1 jobs;"))
        self.assertIn("next: Follow up on 2026-01-20", out["hookSpecificOutput"]["additionalContext"])

    def test_init_writes_the_generated_readmes_and_keeps_a_real_readme(self):
        repo = empty_repo()
        (repo / "README.md").write_text("# career-test\n")
        career(repo, "init")
        for name in ("README.md", "jobs/README.md", "jobs/index.json", "profile/README.md", "reports/README.md"):
            self.assertTrue((repo / name).exists(), name)
        self.assertIn("## Use it", (repo / "README.md").read_text(), "the GitHub stub is replaced")
        mine = empty_repo()
        (mine / "README.md").write_text("# Mine\n\nMy own words.\n\nMore.\n")
        career(mine, "init")
        self.assertTrue((mine / "README.md").read_text().startswith("# Mine"))
        r = career(mine, "index")
        self.assertIn("written by hand", r.stdout)

    def test_session_hook_uses_the_project_dir_from_the_harness(self):
        repo = empty_repo()
        career(repo, "init")
        r = career(temp_dir(), "status", "--session-start", env_extra={"CLAUDE_PROJECT_DIR": str(repo)})
        self.assertIn(f"data root: {repo}", r.stdout)

    def test_init_refuses_the_plugin_itself(self):
        self.assertEqual(career(REPO_ROOT, "init").returncode, 1)

    def test_unknown_command_fails(self):
        self.assertEqual(career(temp_dir(), "nope").returncode, 2)


class MigrateInstanceTest(unittest.TestCase):
    def old_instance(self):
        repo = empty_repo()
        for name in ("AGENTS.md", "README.md", "scripts/save.py", "skills/x.md", ".claude/settings.json"):
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            (repo / name).write_text("skeleton\n")
        (repo / LEGACY_INSTANCE_MARKER).write_text("")
        (repo / "notes-of-mine.txt").write_text("mine\n")
        add_job(repo / "data", "acme", "2026-01-a", "JOB-2026-001")
        (repo / "data/memory.md").write_text("# Memory\n")
        (repo / "data/README.md").write_text("# my data\n\nNotes I wrote.\n\n- one\n- two\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "old instance")
        return repo

    def test_dry_run_changes_nothing(self):
        repo = self.old_instance()
        r = career(repo, "migrate")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("data/jobs -> jobs", r.stdout)
        self.assertEqual(git(repo, "status", "--porcelain"), "")

    def test_write_moves_data_to_the_top_and_drops_the_skeleton(self):
        repo = self.old_instance()
        r = career(repo, "migrate", "--write")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((repo / "jobs/acme/2026-01-a/job.yml").exists())
        self.assertTrue((repo / "README.md").read_text().startswith("# my data\n"), "the data README wins")
        self.assertFalse((repo / "data").exists())
        self.assertFalse((repo / "scripts").exists())
        self.assertFalse((repo / LEGACY_INSTANCE_MARKER).exists())
        self.assertTrue((repo / WORKSPACE_MARKER).exists())
        self.assertEqual((repo / "notes-of-mine.txt").read_text(), "mine\n")
        self.assertIn("career-intelligence", (repo / "AGENTS.md").read_text())
        r = career(repo, "save", "Upgrade to the plugin workspace")
        self.assertEqual(r.returncode, 0, r.stderr)
        renamed = git(repo, "show", "--stat", "-M", "--format=", "HEAD")
        self.assertIn("=> jobs", renamed, "history follows the move")
        self.assertIn("Nothing to migrate", career(repo, "migrate").stdout)


if __name__ == "__main__":
    unittest.main()
