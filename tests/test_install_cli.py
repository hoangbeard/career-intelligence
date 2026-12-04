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
