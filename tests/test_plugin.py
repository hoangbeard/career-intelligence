"""The plugin package: manifests for each harness agree, every component path
exists, and skills stay portable across harnesses."""

import json
import re
import unittest

from helpers import REPO_ROOT
from lib.flat_yaml import parse_front_matter

MANIFESTS = [".claude-plugin/plugin.json", ".codex-plugin/plugin.json", ".cursor-plugin/plugin.json"]
MARKETPLACES = [".claude-plugin/marketplace.json", ".cursor-plugin/marketplace.json", ".agents/plugins/marketplace.json"]


def load(path):
    return json.loads((REPO_ROOT / path).read_text(encoding="utf-8"))


class ManifestTest(unittest.TestCase):
    def test_environment_variables_are_read_by_literal_name(self):
        # The plugin directory refuses a name it cannot see (see lib/paths.py).
        by_variable = r"\benv(iron)?(\.get\(|\[)\s*[A-Za-z_]"
        for path in sorted((REPO_ROOT / "scripts").rglob("*.py")):
            self.assertNotRegex(path.read_text(encoding="utf-8"), by_variable, path.name)

    def test_every_manifest_has_the_same_name_and_version(self):
        manifests = [load(p) for p in MANIFESTS]
        self.assertEqual({m["name"] for m in manifests}, {"career-intelligence"})
        versions = {m["version"] for m in manifests}
        self.assertEqual(len(versions), 1, f"versions differ: {versions}")
        version = versions.pop()
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        self.assertIn(f"## {version}", (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))

    def test_marketplaces_list_the_plugin_at_the_repository_root(self):
        for path in MARKETPLACES:
            entry = next(p for p in load(path)["plugins"] if p["name"] == "career-intelligence")
            source = entry["source"]
            self.assertEqual(source if isinstance(source, str) else source["path"], "./", path)
            self.assertNotIn("version", entry, f"{path}: keep the version in plugin.json only")

    def test_component_paths_exist(self):
        for path in MANIFESTS:
            manifest = load(path)
            refs = [manifest.get(k) for k in ("skills", "hooks", "rules", "logo")]
            interface = manifest.get("interface", {})
            refs += [interface.get("logo"), interface.get("composerIcon")]
            for ref in filter(None, refs):
                self.assertTrue((REPO_ROOT / ref).exists(), f"{path}: {ref} does not exist")

    def test_session_hook_runs_the_cli(self):
        hooks = load("hooks/session-start.json")["hooks"]["SessionStart"][0]["hooks"][0]
        self.assertIn("scripts/career.py", hooks["command"])
        self.assertIn("--session-start", hooks["command"])
        self.assertFalse((REPO_ROOT / "hooks/hooks.json").exists(), "Cursor would load a Claude-format hooks.json")

    def test_no_bin_folder(self):
        self.assertFalse((REPO_ROOT / "bin").exists(), "the claude.ai plugin directory refuses files in bin/")

    def test_oh_my_pi_extension_runs_the_cli(self):
        entries = load("package.json")["omp"]["extensions"]
        self.assertEqual(entries, ["./extensions/omp.ts"])
        for entry in entries:
            self.assertTrue((REPO_ROOT / entry).is_file(), entry)
        source = (REPO_ROOT / entries[0]).read_text(encoding="utf-8")
        self.assertIn('"status", "--session-start"', source)
        self.assertIn("session_start", source)
        self.assertNotIn("version", load("package.json"), "keep the version in plugin.json only")


class SkillTest(unittest.TestCase):
    def skills(self):
        return sorted((REPO_ROOT / "skills").glob("*/SKILL.md"))

    def test_each_skill_has_matching_front_matter(self):
        self.assertGreaterEqual(len(self.skills()), 12)
        for path in self.skills():
            meta = parse_front_matter(path.read_text(encoding="utf-8"), str(path))
            self.assertEqual(meta.get("name"), path.parent.name, path)
            self.assertTrue(20 < len(meta.get("description") or "") <= 1024, f"{path}: description length")

    def test_skills_are_portable(self):
        for path in self.skills():
            text = path.read_text(encoding="utf-8")
            self.assertIn("references/conventions.md", text, path)
            for bad in (r"python3 scripts/", r"\$\{CLAUDE_", r"\$\{CURSOR_", r"\$\{PLUGIN_ROOT", r"AGENTS\.md", r"create-instance"):
                self.assertIsNone(re.search(bad, text), f"{path}: {bad}")

    def test_skill_references_to_other_skills_exist(self):
        names = {p.parent.name for p in self.skills()}
        for path in [*self.skills(), REPO_ROOT / "references/conventions.md"]:
            for name in re.findall(r"the `([a-z-]+)` skill", path.read_text(encoding="utf-8")):
                self.assertIn(name, names, f"{path}: unknown skill {name}")

    def test_template_references_exist(self):
        for path in [*self.skills(), REPO_ROOT / "references/conventions.md"]:
            for ref in re.findall(r"<plugin>/(templates/[\w./-]+\.(?:md|yml))", path.read_text(encoding="utf-8")):
                self.assertTrue((REPO_ROOT / ref).exists(), f"{path}: {ref}")


if __name__ == "__main__":
    unittest.main()
