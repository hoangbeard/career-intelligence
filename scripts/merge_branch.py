#!/usr/bin/env python3
"""Merges a work branch into the current branch of the workspace:

  career merge <ref>     for example: career merge origin/claude/analyze-acme

The workspace's career-sync workflow runs it on the default branch each time an
agent pushes a work branch, so the data a cloud session saved reaches the
default branch without a pull request. It fixes what save fixes: conflicts
limited to the generated index (rebuilt), and a job ID used on both sides (the
job from the work branch gets a new ID). Any other conflict stops the merge and
changes nothing. Pushing is left to the caller.
"""

from __future__ import annotations

import os
import sys

from lib.git import git, repo_top
from lib.paths import resolve_data_root
from save import MergeConflict, SaveError, build_index, commit, has_staged_changes, merge_ref


def merge(ref: str) -> list[str]:
    data_root = resolve_data_root()
    top = repo_top(data_root)
    if not top:
        raise SaveError(f"{data_root} is not in a git repository")
    if git(top, ["rev-parse", "-q", "--verify", f"{ref}^{{commit}}"], allow_fail=True) is None:
        raise SaveError(f"{ref} is not a branch or commit here; fetch it first")
    log = merge_ref(top, data_root, ref, renumber="theirs")
    build_index(data_root)
    git(top, ["add", "-A", "--", os.path.relpath(data_root, top)])
    if has_staged_changes(top):
        commit(top, "Rebuild index after merge")
    return log or [f"{ref} merged"]


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: career merge <branch or ref>", file=sys.stderr)
        sys.exit(2)
    try:
        for line in merge(sys.argv[1]):
            print(line)
    except MergeConflict as conflict:
        print(f"merge: {conflict}. Nothing changed: merge it by hand, or run `career save` on that branch.", file=sys.stderr)
        sys.exit(1)
    except (RuntimeError, ValueError) as error:
        print(f"merge: {error}", file=sys.stderr)
        sys.exit(1)
