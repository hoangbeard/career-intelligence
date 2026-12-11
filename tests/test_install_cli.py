"""`career install-cli`: a launcher on the user's PATH that runs the newest
installed plugin."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest

from helpers import REPO_ROOT, SCRIPTS, temp_dir


def run(home, *args, env_extra=None):
    env = {**os.environ, "HOME": str(home), "PATH": "/usr/bin:/bin", **(env_extra or {})}
    env.pop("CLAUDE_CONFIG_DIR", None)
    return subprocess.run([sys.executable, str(SCRIPTS / "career.py"), "install-cli", *args], env=env, capture_output=True, text=True)


@unittest.skipIf(os.name == "nt", "not on Windows")
class InstallCliTest(unittest.TestCase):
    def setUp(self):
        self.home = temp_dir()
        self.launcher = self.home / ".local" / "bin" / "career"

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def launch(self, *args):
        env = {**os.environ, "HOME": str(self.home)}
        env.pop("CLAUDE_CONFIG_DIR", None)
        env.pop("CAREER_INTELLIGENCE_PLUGIN", None)
        return subprocess.run([str(self.launcher), *args], env=env, capture_output=True, text=True)

    def test_installs_and_runs_this_copy(self):
        result = run(self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not on your PATH", result.stdout)
        self.assertTrue(os.access(self.launcher, os.X_OK))
        self.assertIn(f"plugin root: {REPO_ROOT}", self.launch("paths").stdout)

    def test_prefers_the_newest_cached_plugin(self):
        run(self.home)
        newer = self.home / ".claude" / "plugins" / "cache" / "mp" / "career-intelligence" / "99.0.0"
        shutil.copytree(SCRIPTS, newer / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        (newer / ".claude-plugin").mkdir(parents=True)
        (newer / ".claude-plugin" / "plugin.json").write_text(json.dumps({"version": "99.0.0"}), encoding="utf-8")
        self.assertIn(f"plugin root: {newer}", self.launch("paths").stdout)

    def test_a_fresh_install_beats_an_older_copy_with_a_higher_number(self):
        # The public releases restart at 1.0.0; an old 3.x copy must not win.
        run(self.home)
        base = self.home / ".claude" / "plugins" / "cache" / "mp" / "career-intelligence"
        roots = {}
        for number, age in (("3.9.0", 1000), ("1.0.0", 0)):
            root = base / number
            shutil.copytree(SCRIPTS, root / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
            (root / ".claude-plugin").mkdir(parents=True)
            manifest = root / ".claude-plugin" / "plugin.json"
            manifest.write_text(json.dumps({"version": number}), encoding="utf-8")
            stamp = manifest.stat().st_mtime - age
            os.utime(manifest, (stamp, stamp))
            roots[number] = root
        self.assertIn(f"plugin root: {roots['1.0.0']}", self.launch("paths").stdout)

    def test_finds_the_copy_synced_from_claude_ai(self):
        run(self.home)
        synced = self.home / ".claude" / "plugins" / "synced" / "org_user" / "career-intelligence~g1"
        shutil.copytree(SCRIPTS, synced / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        (synced / ".claude-plugin").mkdir(parents=True)
        (synced / ".claude-plugin" / "plugin.json").write_text(json.dumps({"version": "99.0.0"}), encoding="utf-8")
        self.assertIn(f"plugin root: {synced}", self.launch("paths").stdout)

    def test_finds_the_copy_installed_by_oh_my_pi(self):
        run(self.home)
        omp = self.home / ".omp" / "plugins" / "cache" / "plugins" / "career-intelligence___career-intelligence___99.0.0"
        shutil.copytree(SCRIPTS, omp / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        (omp / ".claude-plugin").mkdir(parents=True)
        (omp / ".claude-plugin" / "plugin.json").write_text(json.dumps({"version": "99.0.0"}), encoding="utf-8")
        self.assertIn(f"plugin root: {omp}", self.launch("paths").stdout)

    def test_keeps_a_foreign_file_and_uninstalls_only_its_own(self):
        self.launcher.parent.mkdir(parents=True)
        self.launcher.write_text("#!/bin/sh\necho mine\n", encoding="utf-8")
        self.assertEqual(run(self.home).returncode, 1)
        self.assertEqual(run(self.home, "--uninstall").returncode, 1)
        self.assertIn("mine", self.launcher.read_text(encoding="utf-8"))
        self.assertEqual(run(self.home, "--force").returncode, 0)
        self.assertEqual(run(self.home, "--uninstall").returncode, 0)
        self.assertFalse(self.launcher.exists())


if __name__ == "__main__":
    unittest.main()
