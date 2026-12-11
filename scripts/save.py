#!/usr/bin/env python3
"""Saves the data root to git so any other session (another machine, a cloud
agent, the phone) continues from the same state.

  career save "<what changed>"

Steps: rebuild the index, commit the data root, rebase on origin, fix the two
conflicts that can be fixed by machine (generated index files, a job ID taken
by another session), then push. Anything else stops with a clear message and
leaves your commit in place.

On a work branch (any branch other than the remote's default, such as the
`claude/...` branch of a cloud session), save also merges the default branch
in, so the branch carries the latest data and the workspace's career-sync
workflow can move it onto the default branch. A branch with no upstream yet is
pushed and tracked on the first save.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from lib.git import GitError, conflicted_files, current_branch, git, has_remote, repo_top, upstream_ref
from lib.jobs import duplicate_groups, load_jobs
from lib.paths import PLUGIN_ROOT, REPO_ROOT, resolve_data_root
from lib.layout import GENERATED, LEGACY_GENERATED
from renumber_job import renumber_job


class SaveError(RuntimeError):
    pass


class MergeConflict(SaveError):
    def __init__(self, ref: str, files: list[str], output: str = ""):
        what = f"conflict in {', '.join(files)}" if files else f"git could not merge ({output or 'no output'})"
        super().__init__(f"{ref} not merged: {what}")
        self.ref = ref
        self.files = files


def build_index(data_root: Path) -> None:
    result = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "build_index.py")],
        env={**os.environ, "CAREER_INTELLIGENCE_DATA": str(data_root)},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    if result.returncode != 0:
        raise SaveError(f"build_index failed: {result.stderr.strip()}")


def rebase_in_progress(top: Path) -> bool:
    git_dir = Path(git(top, ["rev-parse", "--git-dir"]))
    if not git_dir.is_absolute():
        git_dir = top / git_dir
    return (git_dir / "rebase-merge").exists() or (git_dir / "rebase-apply").exists()


def rebase(top: Path, data_rel: str) -> None:
    """Rebase on the remote. Conflicts limited to the generated index are
    solved by taking the remote copy for now; save() rebuilds it once IDs are
    fixed. Any other conflict aborts the rebase and raises."""
    generated = generated_paths(data_rel)
    # Nothing new on the remote: push as is. Rebasing here would replay merge
    # commits (such as a merge from the skeleton upstream) as new commits.
    if git(top, ["merge-base", "--is-ancestor", "@{u}", "HEAD"], allow_fail=True) is not None:
        return
    # --rebase-merges keeps merge commits, so the upstream history stays shared.
    if git(top, ["rebase", "--rebase-merges", "@{u}"], allow_fail=True) is not None:
        return
    env = {**os.environ, "GIT_EDITOR": "true"}
    for _ in range(50):
        if not rebase_in_progress(top):
            break
        conflicts = conflicted_files(top)
        other = [f for f in conflicts if f not in generated]
        if other:
            git(top, ["rebase", "--abort"], allow_fail=True)
            raise SaveError(
                f"conflict in {', '.join(other)}. Your commit is kept locally. "
                "Pull, merge those files by hand (or ask the agent), then run save again."
            )
        if conflicts:
            git(top, ["checkout", "--ours", "--", *conflicts])
            git(top, ["add", "--", *conflicts])
        if git(top, ["rebase", "--continue"], allow_fail=True, env=env) is None:
            # Either the next commit conflicts (loop again) or there was nothing left to commit.
            if rebase_in_progress(top) and not conflicted_files(top):
                git(top, ["rebase", "--skip"], allow_fail=True, env=env)


def generated_paths(data_rel: str) -> set[str]:
    return {f if data_rel == "." else f"{data_rel}/{f}" for f in [*GENERATED, *LEGACY_GENERATED]}


def fix_duplicate_ids(top: Path, data_root: Path, base: str = "@{u}") -> list[str]:
    """Jobs that reuse an ID already taken get a new ID. The jobs renumbered are
    the ones whose files changed in base..HEAD (by default: added locally, so
    the session that pushed first keeps its ID)."""
    changed = set((git(top, ["diff", "--name-only", f"{base}..HEAD"], allow_fail=True) or "").split("\n"))
    notes = []
    for group in duplicate_groups(load_jobs(data_root, allow_duplicates=True)):
        local = [j for j in group if os.path.relpath(data_root / j["_path"] / j["_file"], top) in changed]
        keep = next((j for j in group if j not in local), group[0])
        for job in group:
            if job is keep:
                continue
            r = renumber_job(data_root, data_root / job["_path"])
            notes.append(f"{r['job_path']}: {r['old_id']} was taken, now {r['new_id']}")
            notes.extend(f"warning: {w}" for w in r["warnings"])
    return notes


def has_staged_changes(top: Path) -> bool:
    return git(top, ["diff", "--cached", "--quiet"], allow_fail=True) is None


def commit(top: Path, message: str) -> None:
    """Commits the staged files. A hook and a signing problem both make git
    fail, so only mention signing when git says it could not write the commit."""
    try:
        git(top, ["commit", "-q", "-m", message])
    except GitError as error:
        output = error.output or "(no output; check the git hooks of this repository)"
        signs = git(top, ["config", "--type=bool", "--get", "commit.gpgsign"], allow_fail=True) == "true"
        if signs and "failed to write commit object" in output:
            reason = "commit signing failed. Unlock your signing agent and run save again."
        else:
            reason = "commit failed: git or a git hook rejected it. Fix what it reports and run save again."
        raise SaveError(f"{reason}\n{output}") from error


def default_branch(top: Path) -> str | None:
    """The remote's default branch as a remote ref ("origin/main"), or None."""
    ref = git(top, ["symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD"], allow_fail=True)
    if ref:
        return ref
    for name in ("origin/main", "origin/master"):
        if git(top, ["rev-parse", "-q", "--verify", f"refs/remotes/{name}"], allow_fail=True):
            return name
    return None


def merge_ref(top: Path, data_root: Path, ref: str, renumber: str) -> list[str]:
    """Merges ref into the current branch. Conflicts limited to the generated
    index take either side (the caller rebuilds the index); any other conflict
    aborts the merge and raises MergeConflict. Then fixes job IDs used on both
    sides: renumber="ours" gives the current branch's jobs a new ID, "theirs"
    the jobs that came with ref. Returns notes for the user."""
    if git(top, ["merge-base", "--is-ancestor", ref, "HEAD"], allow_fail=True) is not None:
        return []
    before = git(top, ["rev-parse", "HEAD"])
    message = f"Merge {ref} into {current_branch(top)}"
    try:
        git(top, ["merge", "-q", "--no-edit", "-m", message, ref])
    except GitError as error:
        conflicts = conflicted_files(top)
        generated = generated_paths(os.path.relpath(data_root, top))
        if not conflicts or any(f not in generated for f in conflicts):
            git(top, ["merge", "--abort"], allow_fail=True)
            raise MergeConflict(ref, [f for f in conflicts if f not in generated], error.output) from error
        git(top, ["checkout", "--ours", "--", *conflicts])
        git(top, ["add", "--", *conflicts])
        commit(top, message)
    return fix_duplicate_ids(top, data_root, ref if renumber == "ours" else before)


def save(message: str, push: bool = True) -> list[str]:
    data_root = resolve_data_root()
    top = repo_top(data_root)
    if not top:
        raise SaveError(f"{data_root} is not in a git repository; nothing to save to")
    if top.resolve() == PLUGIN_ROOT:
        raise SaveError("this is the career-intelligence plugin itself; keep real data in your own private workspace repository")
    data_rel = os.path.relpath(data_root, top)
    log = []

    build_index(data_root)
    git(top, ["add", "-A", "--", data_rel])
    if has_staged_changes(top):
        commit(top, message)
        log.append(f"committed: {message}")
    else:
        log.append("nothing new to commit")

    branch = current_branch(top)
    tracked = bool(upstream_ref(top))
    if not push or not has_remote(top) or (not tracked and branch in (None, "HEAD")):
        log.append("no upstream branch; commit kept locally")
        return log

    unmerged = None
    for attempt in range(1, 4):
        git(top, ["fetch", "--quiet"])
        notes = []
        if tracked:
            rebase(top, data_rel)
            notes = fix_duplicate_ids(top, data_root)
        base = default_branch(top)
        if base and base != f"origin/{branch}":
            try:
                notes += merge_ref(top, data_root, base, renumber="ours")
                unmerged = None
            except MergeConflict as conflict:
                unmerged = conflict
        build_index(data_root)
        git(top, ["add", "-A", "--", data_rel])
        if has_staged_changes(top):
            subject = "Renumber jobs whose ID was taken by another session" if notes else "Rebuild index after sync"
            commit(top, subject)
        log.extend(notes)
        pushed = git(top, ["push", "--quiet"] if tracked else ["push", "--quiet", "-u", "origin", "HEAD"], allow_fail=True)
        if pushed is not None:
            log.append(f"pushed to {upstream_ref(top)}")
            if unmerged:
                log.append(
                    f"warning: {unmerged}. Your work is saved on {branch} but cannot reach "
                    f"{unmerged.ref.split('/', 1)[-1]} by itself: merge those files by hand (or ask the agent), then save again"
                )
            return log
        log.append(f"push rejected (attempt {attempt}), retrying")
    raise SaveError("push failed three times; run `git status` and `git push` to see why")


if __name__ == "__main__":
    text = " ".join(sys.argv[1:]).strip()
    if not text:
        print('Usage: career save "<what changed>"', file=sys.stderr)
        sys.exit(1)
    try:
        for line in save(text):
            print(line)
    except (RuntimeError, ValueError) as error:
        print(f"save: {error}", file=sys.stderr)
        sys.exit(1)
