#!/usr/bin/env python3
"""Keeps personal data out of the public plugin repository.

Personal data lives in each user's own workspace repository. The plugin repo
must never hold a workspace marker or data folders at its top.

  python3 scripts/guard.py [files...]   check the given paths (pre-commit passes staged files)
  python3 scripts/guard.py              check every file git tracks
"""

import subprocess
import sys

from lib.paths import LEGACY_INSTANCE_MARKER, PLUGIN_ROOT, WORKSPACE_MARKER

FORBIDDEN_FILES = {WORKSPACE_MARKER, LEGACY_INSTANCE_MARKER, "INDEX.md", "index.json", "memory.md", "instructions.md"}
FORBIDDEN_DIRS = ("data/", "jobs/", "profile/", "reports/", "knowledge/")


def forbidden_paths(paths: list[str], instance: bool = False) -> list[str]:
    """Paths that look like personal data at the top of the plugin repo.
    `instance` is kept for callers of the older signature: a data repo passes."""
    if instance:
        return []
    bad = []
    for p in paths:
        rel = p[2:] if p.startswith("./") else p
        if rel in FORBIDDEN_FILES or rel.rstrip("/") + "/" in FORBIDDEN_DIRS or rel.startswith(FORBIDDEN_DIRS):
            bad.append(p)
    return bad


def tracked_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=PLUGIN_ROOT, capture_output=True, text=True, check=True).stdout
    return [f for f in out.split("\0") if f]


if __name__ == "__main__":
    paths = sys.argv[1:] or tracked_files()
    bad = forbidden_paths(paths)
    if bad:
        more = f"\n  … and {len(bad) - 20} more" if len(bad) > 20 else ""
        print(
            "guard: personal data must not be committed to the career-intelligence plugin.\n  "
            + "\n  ".join(bad[:20])
            + more
            + "\nKeep your data in your own private workspace repository (career init).",
            file=sys.stderr,
        )
        sys.exit(1)
