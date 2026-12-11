#!/usr/bin/env python3
"""Turns a folder (normally an empty git repository) into a career-intelligence
workspace: `career init [path]` (default: the current folder).

Creates the workspace marker, the data folders, the profile template and a few
files that tell agents and people what the repository is. Never overwrites an
existing file, so running it again only fills in what is missing.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

from lib.paths import PLUGIN_ROOT, WORKSPACE_FORMAT, WORKSPACE_MARKER

TEMPLATES = PLUGIN_ROOT / "templates"
WORKSPACE_FILES = {
    # target in the workspace: source under templates/
    "AGENTS.md": "workspace/AGENTS.md",
    "CLAUDE.md": "workspace/CLAUDE.md",
    "instructions.md": "workspace/instructions.md",
    "memory.md": "workspace/memory.md",
    ".gitignore": "workspace/gitignore",
    ".gitattributes": "workspace/gitattributes",
    "profile/career-profile.md": "career-profile.md",
}
# Points Claude Code at this repository's marketplace (see workspace_files).
SETTINGS_FILE = ".claude/settings.json"
FOLDERS = ("profile/work-history", "jobs", "reports")  # jobs/ and reports/ get a generated README

# Merges the branches of cloud agents into the default branch (see the file).
SYNC_WORKFLOW = ".github/workflows/career-sync.yml"
SYNC_TEMPLATE = "workspace/career-sync.yml"
CHECKSUM = re.compile(r"\n# career-sync checksum: ([0-9a-f]{64})\n\Z")


def sync_workflow() -> str:
    """The workflow for this plugin version. Its last line holds a checksum of
    the rest, so `career migrate` can tell whether the user edited it."""
    from build_index import plugin_version

    body = (TEMPLATES / SYNC_TEMPLATE).read_text(encoding="utf-8").replace("{{version}}", plugin_version())
    return f"{body}\n# career-sync checksum: {hashlib.sha256(body.encode()).hexdigest()}\n"


def sync_workflow_state(text: str) -> str:
    """"current", "old" (written by an earlier version, unedited) or "edited"."""
    if text == sync_workflow():
        return "current"
    m = CHECKSUM.search(text)
    body = text[: m.start()] if m else ""
    return "old" if m and hashlib.sha256(body.encode()).hexdigest() == m.group(1) else "edited"


def from_own_marketplace(plugin: Path = PLUGIN_ROOT) -> bool:
    """Whether this copy was installed from this repository's marketplace, which
    puts it in .../cache/career-intelligence/career-intelligence/<version>."""
    return plugin.parts[-4:-1] == ("cache", "career-intelligence", "career-intelligence")


def workspace_files() -> dict[str, str]:
    """The files a new workspace gets. Only a copy from our own marketplace adds
    the Claude Code settings that name it: a copy from another place, such as
    claude.ai, would otherwise get the plugin a second time."""
    if from_own_marketplace():
        return {**WORKSPACE_FILES, SETTINGS_FILE: "workspace/claude-settings.json"}
    return WORKSPACE_FILES


def init(root: Path) -> list[str]:
    root.mkdir(parents=True, exist_ok=True)
    created = []
    marker = root / WORKSPACE_MARKER
    if not marker.exists():
        marker.write_text(json.dumps({"workspace": WORKSPACE_FORMAT, "data": "."}, indent=2) + "\n", encoding="utf-8")
        created.append(WORKSPACE_MARKER)
    for folder in FOLDERS:
        path = root / folder
        if not path.exists():
            path.mkdir(parents=True)
            if folder == "profile/work-history":
                (path / ".gitkeep").write_text("")
            created.append(f"{folder}/")
    for target, source in workspace_files().items():
        path = root / target
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(TEMPLATES / source, path)
            created.append(target)
    workflow = root / SYNC_WORKFLOW
    if not workflow.exists():
        workflow.parent.mkdir(parents=True, exist_ok=True)
        workflow.write_text(sync_workflow(), encoding="utf-8", newline="")
        created.append(SYNC_WORKFLOW)
    # README.md, jobs/README.md, profile/README.md, reports/README.md, jobs/index.json.
    from build_index import build, owned_by_user, today_utc

    for target, text in build(root, today_utc()).items():
        path = root / target
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="")
            created.append(target)
        elif target == "README.md" and len(path.read_text(encoding="utf-8").strip().splitlines()) <= 3:
            # The stub GitHub adds to a new repository ("# my-career").
            path.write_text(text, encoding="utf-8", newline="")
            created.append(f"{target} (replaced the stub)")
        elif owned_by_user(path):
            created.append(f"{target} kept (yours; delete it to get the generated overview)")
    return created


def main(argv: list[str]) -> int:
    root = Path(argv[0] if argv else ".").resolve()
    if root == PLUGIN_ROOT or PLUGIN_ROOT in root.parents:
        print("init: this is the plugin itself; create the workspace in your own private repository", file=sys.stderr)
        return 1
    created = init(root)
    if created:
        print(f"Workspace ready in {root}. Created:\n  " + "\n  ".join(created))
    else:
        print(f"{root} is already a workspace; nothing to add.")
    print('\nNext: fill in profile/career-profile.md and the work history (onboarding skill), then run: career save "Set up workspace"')
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
