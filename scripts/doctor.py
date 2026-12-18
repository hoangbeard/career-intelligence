#!/usr/bin/env python3
"""Checks the setup and prints a short status so a new session (local or
cloud) can carry on where the last one stopped.

  career status                  check and print status
  career status --session-start  also fast-forward from origin first; never
                                 fails, and prints nothing outside a workspace
                                 unless the folder is empty (plugin session hook)
  ... --hook-json                print Claude Code hook JSON: the status goes to
                                 the agent, a one-line summary to the user
"""

from __future__ import annotations

import os
import re
import sys
from datetime import datetime
from pathlib import Path

from lib import jd as jdparts
from lib.flat_yaml import parse_front_matter
from lib.git import current_branch, git, has_remote, is_clean, repo_top, upstream_ref
from lib.jobs import duplicate_groups, load_jobs, next_job_id
from lib.paths import PLUGIN_ROOT, WORKSPACE_MARKER, resolve_data_root, start_dir
from lib.status import LEGACY_STATUS, STATUSES, normalize

MIN_PYTHON = (3, 10)
ACTIVE = ["offer", "interview", "applied", "following", "analyzed"]
OPEN = ["offer", "interview", "applied", "following"]


def next_step(data_root: Path, job: dict) -> str | None:
    """The blocker or next step from job.yml (CONTEXT.md before schema 6)."""
    for key, field in (("Blocker", "blocker"), ("Next", "next_step")):
        if job.get(field):
            return f"{key.lower()}: {job[field]}"
    path = data_root / job["_path"] / "CONTEXT.md"
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    for key in ("Next", "Blocker"):
        m = re.search(rf"^- {key}:\s*([^\r\n]+)$", text, flags=re.M)
        if not m:
            continue
        value = m.group(1)
        if not re.fullmatch(r"(none|-|n/a)?", value.strip(), flags=re.I) and not value.startswith("("):
            return f"{key.lower()}: {value.strip()}"
    return None


def profile_status(data_root: Path) -> list[str]:
    lines = []
    profile = data_root / "profile" / "career-profile.md"
    if not profile.exists():
        lines.append("career profile: missing (run the onboarding skill)")
    else:
        fm = parse_front_matter(profile.read_text(encoding="utf-8"), "profile/career-profile.md")
        if not fm.get("language"):
            lines.append("career profile: no front matter (language, timezone, currency); run the onboarding skill")
        elif not fm.get("name") or "<" in str(fm["name"]):
            lines.append("career profile: not filled in yet (template placeholders); run the onboarding skill")
        else:
            lines.append(
                f"career profile: language {fm['language']}, timezone {fm.get('timezone') or '?'}, "
                f"currency {fm.get('currency') or '?'}"
            )
    directory = data_root / "profile" / "work-history"
    files = (
        [f for f in directory.iterdir() if f.name.endswith(".md") and not f.name.startswith("_")]
        if directory.exists()
        else []
    )
    verified = sum(1 for f in files if parse_front_matter(f.read_text(encoding="utf-8"), f"profile/work-history/{f.name}").get("verified") == "true")
    lines.append(
        f"work history: {len(files)} employer file(s), {verified} verified"
        if files
        else "work history: empty (run the onboarding or work-history skill)"
    )
    return lines


def git_status(top: Path | None, data_root: Path, pull: bool) -> list[str]:
    if not top:
        return ["git: data root is not in a git repository; work is not saved anywhere"]
    lines = []
    if pull and has_remote(top) and upstream_ref(top):
        if is_clean(top):
            ok = git(top, ["pull", "--ff-only", "--quiet"], allow_fail=True)
            lines.append("git: could not fast-forward from origin (check `git status`)" if ok is None else "git: up to date with origin")
        else:
            lines.append("git: local changes present, did not pull")
    data_rel = os.path.relpath(data_root, top)
    dirty = [l for l in (git(top, ["status", "--porcelain", "--", data_rel], allow_fail=True) or "").split("\n") if l]
    if dirty:
        lines.append(f'git: {len(dirty)} unsaved change(s) in {data_rel}/ (run: career save "<message>")')
    if upstream_ref(top):
        ahead = int(git(top, ["rev-list", "--count", "@{u}..HEAD"], allow_fail=True) or 0)
        if ahead:
            lines.append(f'git: {ahead} commit(s) not pushed (run: career save "<message>")')
    branch = current_branch(top)
    if branch and branch not in ("main", "HEAD"):
        lines.append(f"git: on branch {branch}; saves go to this branch")
    return lines


def report(pull: bool = False) -> list[str]:
    out = []
    if sys.version_info < MIN_PYTHON:
        out.append(f"python: {sys.version.split()[0]} is too old; need {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer")

    try:
        data_root = resolve_data_root()
    except RuntimeError as error:
        if os.environ.get("CAREER_INTELLIGENCE_DATA", "").strip():
            out.append(f"problem: {error}")
            return out
        out.append('workspace: none here. Ask the agent to "set me up" to make this repository your career workspace.')
        return out

    top = repo_top(data_root)
    out.extend(git_status(top, data_root, pull))
    out.append(f"data root: {data_root}")
    if (data_root.parent / ".career-intelligence-instance").exists() and not (data_root.parent / WORKSPACE_MARKER).exists():
        out.append("problem: this is an old private instance; run `career migrate` to turn it into a workspace")
    out.extend(profile_status(data_root))
    if any((data_root / "jobs").glob("*/*/metadata.yml")) or (data_root / "INDEX.md").exists():
        out.append("problem: data uses the old layout (metadata.yml, INDEX.md); run `career migrate`, then `career migrate --write`")
    if any((data_root / "companies").glob("*/profile.md")):
        out.append("problem: company profiles are still in companies/ (run: career migrate --write)")

    jobs = load_jobs(data_root, allow_duplicates=True)
    for group in duplicate_groups(jobs):
        paths = " and ".join(j["_path"] for j in group)
        out.append(f"problem: duplicate {group[0]['id']} in {paths} (run: career renumber <newer job dir>)")
    legacy = [j for j in jobs if j.get("status") in LEGACY_STATUS]
    if legacy:
        out.append(
            f"problem: {len(legacy)} job(s) use old status names ({', '.join(sorted({j['status'] for j in legacy}))}); "
            "run `career migrate`, then `career migrate --write`"
        )
    unknown = [j for j in jobs if normalize(j.get("status")) not in STATUSES]
    for job in unknown:
        out.append(f"problem: {job['id']} has status {job.get('status')!r}; use one of: {', '.join(STATUSES)}")
    counts = [(s, sum(1 for j in jobs if normalize(j.get("status")) == s)) for s in ACTIVE]
    counts = [(s, n) for s, n in counts if n]
    open_text = f"; open: {', '.join(f'{n} {s}' for s, n in counts)}" if counts else ""
    out.append(f"jobs: {len(jobs)} total{open_text}; next ID {next_job_id(jobs, datetime.now().year)}")

    for line in jdparts.summarize(jdparts.scan(data_root, jobs)):
        out.append(f"warning: {line} (see \"The JD\" in the conventions; nothing to fix for older files unless you need the original)")

    open_jobs = sorted(
        (j for j in jobs if normalize(j.get("status")) in OPEN), key=lambda j: (ACTIVE.index(normalize(j["status"])), j["id"])
    )
    for job in open_jobs[:12]:
        step = next_step(data_root, job)
        line = f"  {job['id']} {normalize(job['status']):<12} {job.get('role') or '?'} @ {job.get('company') or '?'}"
        out.append(f"{line} | {step}" if step else line)
    if len(open_jobs) > 12:
        out.append(f"  … {len(open_jobs) - 12} more in jobs/README.md")
    return out


def looks_empty(directory: Path) -> bool:
    """A new repository: nothing but git files and maybe a README or licence."""
    ignore = {".git", ".gitignore", ".gitattributes", "README.md", "LICENSE", ".claude", ".cursor", ".codex"}
    try:
        return not [p for p in directory.iterdir() if p.name not in ignore]
    except OSError:
        return False


def header() -> list[str]:
    return [
        "career-intelligence status",
        f"- run `career <command>` as: python3 {PLUGIN_ROOT / 'scripts' / 'career.py'} <command>",
        f"- conventions: {PLUGIN_ROOT / 'references' / 'conventions.md'} (read before any task)",
    ]


def summary(lines: list[str]) -> str:
    """One line for the person, from the status lines."""
    problems = [l for l in lines if l.startswith("problem:")]
    jobs = next((l for l in lines if l.startswith("jobs:")), None)
    if jobs:
        rest = jobs[len("jobs: "):]
        n = rest.split(" ", 1)[0]
        rest = rest.replace(" total", " job" if n == "1" else " jobs", 1)
    text = "career-intelligence · " + (rest if jobs else "workspace ready")
    if any("career profile: missing" in l or "not filled in" in l or "work history: empty" in l for l in lines):
        text += ' · setup not finished: say "set me up"'
    if problems:
        text += f" · {len(problems)} problem(s): ask the agent"
    return text


def emit(lines: list[str], person: str | None, hook_json: bool) -> None:
    """Plain text for the agent, or Claude Code hook JSON: `additionalContext`
    goes to the agent and `systemMessage` is shown to the person."""
    if not hook_json:
        print("\n".join(lines))
        return
    import json

    out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "\n".join(lines)}}
    if person:
        out["systemMessage"] = person
    print(json.dumps(out, ensure_ascii=False))


def pretty(lines: list[str]) -> None:
    """`career status` on a terminal: the same labels, colours and order as
    the web dashboard. Agents and hooks get the plain lines instead."""
    from lib.snapshot import LABELS, OPEN_LABELS, snapshot
    from lib.tui import Style, clip, pad, rule, score_color, width

    st = Style(True if "--color" in sys.argv else None)
    data_root = resolve_data_root()
    data = snapshot(data_root)
    colors = {name: color for name, color, _ in LABELS}
    who = f"{data['name']} · " if data["name"] else ""
    print(f"{st.gold('◆ Career Intelligence')}  {st.muted(who + str(data_root))}")
    for line in lines:
        if line.startswith(("problem:", "warning:", "git:", "python:")) or "missing" in line or "not filled" in line or "empty" in line:
            color = "rejected" if line.startswith("problem:") else "warn"
            print(f"  {st.c('▲', color)} {line}")
    s = data["stats"]
    print()
    print(
        f"  {st.c(str(s['open']), 'gold', bold=True)} open  {st.muted('·')}  {s['total']} jobs  {st.muted('·')}  "
        f"{s['companies']} companies  {st.muted('·')}  avg match (open) {s['avg_match_open'] if s['avg_match_open'] is not None else '—'}"
    )
    w = width() - 4
    total = s["total"] or 1
    bar = "".join(st.c("█" * max(1, round(l["count"] / total * w)), l["color"]) for l in data["labels"] if l["count"])
    if s["total"]:
        print("  " + bar)
        print("  " + "   ".join(f"{st.dot(l['color'])} {l['name']} {st.c(str(l['count']), bold=True)}" for l in data["labels"] if l["count"]))
    open_jobs = [j for j in data["jobs"] if j["label"] in OPEN_LABELS]
    open_jobs.sort(key=lambda j: (OPEN_LABELS.index(j["label"]), not j.get("blocker"), j["id"]))
    role_w = max(20, min(44, w - 60))
    shown = 0
    for name in OPEN_LABELS:
        group = [j for j in open_jobs if j["label"] == name]
        if not group:
            continue
        print()
        print(rule(st, f"{name} {len(group)}") if not st.on else f"{st.label(name, colors[name])} {st.muted(str(len(group)))} {st.c('─' * max(2, width() - len(name) - 6 - len(str(len(group)))), 'dim')}")
        for j in group[: max(3, 15 - shown)]:
            shown += 1
            match = j.get("match_score")
            score = st.c(f"{match:>3}", score_color(match), bold=True) if isinstance(match, (int, float)) else st.muted("  —")
            role = pad(clip(f"{j.get('role') or '?'}", role_w), role_w)
            company = pad(clip(j.get("company") or "?", 24), 24)
            print(f"  {st.muted(j['id'])}  {score}  {role}  {st.muted(company)}")
            step = j.get("blocker") or j.get("next_step")
            if step:
                mark = st.c("▲", "warn") if j.get("blocker") else st.gold("→", bold=False)
                print(f"  {' ' * 17}{mark} {clip(step, width() - 22)}")
        if len(group) > max(3, 15 - shown + len(group)):
            print(st.muted(f"  … {len(group)} in total"))
    print()
    print(st.muted("  career show <ID> · career ui · details: jobs/README.md"))


def markdown_status(lines: list[str]) -> None:
    """`career status --markdown`: the same view as Markdown, for a chat reply."""
    from lib.snapshot import EMOJI, OPEN_LABELS, snapshot
    from lib.tui import md_bar, md_cell

    data_root = resolve_data_root()
    data = snapshot(data_root)
    s = data["stats"]
    who = f" · {data['name']}" if data["name"] else ""
    out = [f"### Career Intelligence{who}", ""]
    problems = [l for l in lines if l.startswith(("problem:", "warning:")) or "missing" in l or "not filled" in l or "work history: empty" in l]
    unsaved = [l for l in lines if "unsaved" in l or "not pushed" in l]
    for line in problems:
        out.append(f"> 🔺 {line.removeprefix('problem: ')}")
    for line in unsaved:
        out.append(f"> 💾 {line.removeprefix('git: ')}")
    if problems or unsaved:
        out.append("")
    avg = s["avg_match_open"] if s["avg_match_open"] is not None else "—"
    out += [
        f"**{s['open']} open** · {s['total']} jobs · {s['companies']} companies · avg match (open) **{avg}** · {s['employers']} employers in the work history",
        "",
        "| " + " | ".join(f"{EMOJI[l['name']]} {l['name']}" for l in data["labels"] if l["count"]) + " |",
        "|" + "---:|" * sum(1 for l in data["labels"] if l["count"]),
        "| " + " | ".join(f"**{l['count']}**" for l in data["labels"] if l["count"]) + " |",
        "",
    ] if s["total"] else [f"**No jobs yet.** Share a JD to start.", ""]
    open_jobs = [j for j in data["jobs"] if j["label"] in OPEN_LABELS]
    open_jobs.sort(key=lambda j: (OPEN_LABELS.index(j["label"]), not j.get("blocker"), j["id"]))
    if open_jobs:
        out += ["| | ID | Role · company | Match | Next step |", "|---|---|---|---|---|"]
        for j in open_jobs[:20]:
            step = f"🔺 {j['blocker']}" if j.get("blocker") else j.get("next_step")
            out.append(
                f"| {EMOJI.get(j['label'], '')} | `{j['id']}` | **{md_cell(j.get('role'))}** · {md_cell(j.get('company'))} "
                f"| {md_bar(j.get('match_score'), 5)} | {md_cell(step)} |"
            )
        if len(open_jobs) > 20:
            out.append(f"\n… {len(open_jobs) - 20} more in `jobs/README.md`")
        out.append("")
    out.append("<sub>`career show <ID>` for one job · `career ui` for the dashboard</sub>")
    print("\n".join(out))


if __name__ == "__main__":
    session_start = "--session-start" in sys.argv
    hook_json = "--hook-json" in sys.argv
    try:
        if session_start and not os.environ.get("CAREER_INTELLIGENCE_DATA", "").strip():
            try:
                resolve_data_root()
            except RuntimeError:
                # Installed for every project: stay quiet outside career work.
                if looks_empty(start_dir()):
                    hint = 'This repository is empty: say "set me up" to make it your career workspace.'
                    emit(
                        [*header(), f"- workspace: none yet. {hint} Offer this to the user in your first reply."],
                        f"career-intelligence · {hint}",
                        hook_json,
                    )
                sys.exit(0)
        lines = report(pull=session_start)
        if "--markdown" in sys.argv:
            markdown_status(lines)
            sys.exit(0)
        if "--color" in sys.argv and not session_start:
            pretty(lines)
            sys.exit(0)
        if not session_start and not hook_json and "--plain" not in sys.argv and sys.stdout.isatty() and not os.environ.get("NO_COLOR"):
            pretty(lines)
            sys.exit(0)
        emit([*header(), *(l if l.startswith("  ") else f"- {l}" for l in lines)], summary(lines), hook_json)
    except Exception as error:  # noqa: BLE001 - a session hook must never fail
        emit([f"career-intelligence status\n- problem: {error}"], f"career-intelligence · problem: {error}", hook_json)
        if not session_start:
            sys.exit(1)
