#!/usr/bin/env python3
"""Turns a folder (normally an empty git repository) into a career-intelligence
workspace: `career init [path]` (default: the current folder).

Creates the workspace marker, the data folders, the profile template and a few
files that tell agents and people what the repository is. Never overwrites an
existing file, so running it again only fills in what is missing.
"""

from __future__ import annotations

import json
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
    ".claude/settings.json": "workspace/claude-settings.json",
    "profile/career-profile.md": "career-profile.md",
}
FOLDERS = ("profile/work-history", "jobs", "reports")  # jobs/ and reports/ get a generated README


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
    for target, source in WORKSPACE_FILES.items():
        path = root / target
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(TEMPLATES / source, path)
            created.append(target)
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
