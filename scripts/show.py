#!/usr/bin/env python3
"""Show one job in the terminal, laid out like its page in `career ui`.

  career show <job> [jd|analysis|cv|study|interview|offer|messages|notes|data] [--plain | --markdown | --color]

<job> is a job ID (JOB-2026-001, 2026-001, or 1 for this year's latest) or
its folder. Without a section it shows the header (lifecycle, status, scores, next
step, links) and the job README (the Decision Card). The sections are the
tabs of the job page in `career ui`.

--markdown prints the same view as Markdown, for a chat reply (an agent shows
it as is). --plain drops colour; --color keeps it when the output is not a
terminal (for example `! career show 1` inside Claude Code).
"""

from __future__ import annotations

import re
import sys

from lib import jd as jdparts
from lib.paths import resolve_data_root
from lib.snapshot import EMOJI, LABELS, OPEN_LABELS, find_job, job_files, snapshot
from lib.status import lifecycle_text
from lib.tui import Style, markdown, md_bar, md_cell, rule, width

SECTIONS = {
    "jd": "jd.md",
    "analysis": "analysis.md",
    "study": "study-guide.md",
    "interview": "interview.md",
    "offer": "offer.md",
    "notes": "notes.md",
}
ALIASES = {"interview-prep": "interview", "study-plan": "study", "study-guide": "study"}  # older names
COLORS = {name: color for name, color, _ in LABELS}


def header(st: Style, job: dict, files: dict) -> list[str]:
    color = COLORS.get(job["label"], "unknown")
    title = f"{st.gold(job['id'])}  {st.c(job.get('role') or '?', bold=True)}"
    where = " · ".join(str(x) for x in (job.get("company"), job.get("location"), job.get("work_mode")) if x and x != "unknown")
    rec = job.get("recommendation") or ""
    rec_color = "rejected" if rec in ("Skip", "Low Priority") else "gold"
    lines = [
        rule(st),
        title,
        st.muted(where),
        "",
        f"{st.label(job['label'], color)}   {st.c(rec, rec_color, bold=True) if rec else ''}   {st.muted(job['path'])}",
        "",
        "  " + flow_line(st, job, files),
        "",
        f"  {'Overall Match':<21}{st.bar(job.get('match_score'))}  {st.muted(job.get('match_band') or '')}",
        f"  {'Career Acceleration':<21}{st.bar(job.get('career_score'))}  {st.muted(job.get('career_band') or '')}",
    ]
    if job.get("role_mix"):
        lines.append(f"  {'Role mix':<21}{job['role_mix']}")
    if job["label"] not in OPEN_LABELS:
        pass  # a closed job has no next step to show
    elif job.get("blocker"):
        lines += ["", f"  {st.c('▲ Clear this first:', 'warn', bold=True)} {job['blocker']}"]
    elif job.get("next_step"):
        lines += ["", f"  {st.gold('→ Next:')} {job['next_step']}"]
    links = []
    if job.get("apply_url"):
        links.append(("Apply", job["apply_url"]))
    if str(job.get("source") or "").startswith("http"):
        links.append(("Posting", job["source"]))
    pdfs = [p for p in files["cv"] if p.endswith(".pdf")]
    if pdfs:
        links.append(("CV", pdfs[-1] if not job.get("cv_pdf") else f"{job['path']}/{job['cv_pdf']}"))
    if links:
        lines.append("")
        lines += [f"  {st.muted(name.ljust(8))}{target}" for name, target in links]
    have = [key for key, name in SECTIONS.items() if name in files["texts"]]
    if files["cv"]:
        have.append("cv")
    lines += ["", st.muted(f"  More: career show {job['id']} <{'|'.join(have + ['data'])}>"), rule(st)]
    return lines


def flow_line(st: Style, job: dict, files: dict) -> str:
    """The lifecycle in colour: done gold, the current stage in its status colour, the rest grey."""
    def mark(text: str, state: str, key: str) -> str:
        if state == "done":
            return st.c(text, "gold", bold=False)
        if state in ("current", "end"):
            return st.c(text, key, bold=True)
        return st.c(text, "dim" if state == "off" else "muted")

    return lifecycle_text(job, set(job.get("docs") or []), mark).replace(" → ", st.muted(" → "))


def links_of(job: dict, files: dict) -> list[tuple[str, str]]:
    links = []
    if job.get("apply_url"):
        links.append(("Apply", job["apply_url"]))
    if str(job.get("source") or "").startswith("http"):
        links.append(("Posting", job["source"]))
    cv_pdf = (files.get("data") or {}).get("cv_pdf")
    if cv_pdf:
        links.append(("CV", f"{job['path']}/{cv_pdf}"))
    return links


def message_title(m: dict) -> str:
    when = " ".join(x for x in (m["date"], m["time"]) if x) or "No date"
    who = m["from"]
    if m["to"] and m["direction"] in ("sent", "draft"):
        who = f"{who} → {m['to']}".strip()
    return " · ".join(x for x in (when, m["direction"], who, m["channel"]) if x)


def markdown_view(job: dict, files: dict, section: str | None, data_root) -> str:
    """The job as Markdown: header table, next step, links, then the README or a section."""
    label = job["label"]
    where = " · ".join(str(x) for x in (job.get("company"), job.get("location"), job.get("work_mode")) if x and x != "unknown")
    out = [
        f"### {job['id']} · {job.get('role') or '?'}",
        f"**{where}**" if where else "",
        "",
        "| Status | Recommendation | Overall Match | Career Acceleration | Role mix |",
        "|---|---|---|---|---|",
        f"| {EMOJI.get(label, '')} {label} | **{md_cell(job.get('recommendation'))}** "
        f"| {md_bar(job.get('match_score'))} {job.get('match_band') or ''} "
        f"| {md_bar(job.get('career_score'))} {job.get('career_band') or ''} | {md_cell(job.get('role_mix'))} |",
        "",
        f"**Stage:** {lifecycle_text(job, set(job.get('docs') or []))}",
        "",
    ]
    if job["label"] not in OPEN_LABELS:
        pass  # a closed job has no next step to show
    elif job.get("blocker"):
        out += [f"> 🔺 **Clear this first:** {job['blocker']}", ""]
    elif job.get("next_step"):
        out += [f"> ➡️ **Next:** {job['next_step']}", ""]
    links = links_of(job, files)
    if links:
        out += [" · ".join(f"[{name}]({target})" if target.startswith("http") else f"{name}: `{target}`" for name, target in links), ""]
    if section is None:
        text = files["texts"].get("README.md", "")
        body = [l for l in text.split("\n") if not l.startswith("# ") and not l.startswith("> **Job ID:**")]
        body_text = "\n".join(body).strip()
        # Headings one level down so the card title stays on top.
        body_text = "\n".join(("#" + l) if l.startswith("## ") else l for l in body_text.split("\n"))
        out += ["---", "", body_text]
    elif section == "data":
        out += ["| Field | Value |", "|---|---|"]
        for key, value in (files.get("data") or {}).items():
            shown = ", ".join(map(str, value)) if isinstance(value, list) else value
            out.append(f"| `{key}` | {md_cell(shown)} |")
    elif section == "cv":
        out += [f"- `{p}`" for p in files["cv"]]
    elif section == "messages":
        for m in files["thread"]:
            out += ["---", "", f"**{message_title(m)}**", "", m["body"], ""]
        out += [f"- `{p}`" for p in files["files"]]
    else:
        text = files["texts"].get(SECTIONS[section], "").strip()
        out += ["---", "", jdparts.display(text).strip() if section == "jd" else text]
        shared = files["topics"].get(section) or []
        if shared:
            out += ["", "## Shared topics", ""] + [f"- {t['title']}: `{t['path']}`" for t in shared]
    have = [key for key, name in SECTIONS.items() if name in files["texts"]] + (["cv"] if files["cv"] else []) + ["data"]
    out += ["", f"<sub>More: `career show {job['id']} <{'|'.join(have)}>` · dashboard: `career ui`</sub>"]
    text = "\n".join(out)
    text = re.sub(r"<!--.*?-->\n?", "", text, flags=re.S)
    # Links to files only work on GitHub or in the dashboard: keep their text.
    text = re.sub(r"\[([^\]]+)\]\((?!https?:|mailto:)[^)\s]+\)", r"\1", text)
    return re.sub(r"\n{3,}", "\n\n", text)


def main(argv: list[str]) -> int:
    plain = "--plain" in argv
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    st = Style(False if plain else True if "--color" in argv else None)
    data_root = resolve_data_root()
    data = snapshot(data_root)
    job = find_job(data_root, args[0], data["jobs"])
    if not job:
        print(f"show: no job {args[0]!r}. Try an ID such as {data['jobs'][-1]['id'] if data['jobs'] else 'JOB-2026-001'}.", file=sys.stderr)
        return 1
    files = job_files(data_root, job)
    section = args[1] if len(args) > 1 else None
    section = ALIASES.get(section, section)
    if section is not None and section not in SECTIONS and section not in ("cv", "messages", "data"):
        print(f"show: unknown section {section!r}. Use one of: {', '.join([*SECTIONS, 'cv', 'messages', 'data'])}", file=sys.stderr)
        return 2
    if "--markdown" in argv:
        if section in SECTIONS and SECTIONS[section] not in files["texts"]:
            print(f"show: {job['id']} has no {SECTIONS[section]}", file=sys.stderr)
            return 1
        print(markdown_view(job, files, section, data_root))
        return 0
    out = header(st, job, files)
    if section is None:
        text = files["texts"].get("README.md")
        if text:
            # The header already shows the title and the Job ID line.
            body = [l for l in text.split("\n") if not l.startswith("# ") and not l.startswith("> **Job ID:**")]
            out += [""] + markdown(st, "\n".join(body))
    elif section == "data":
        for key, value in (files.get("data") or {}).items():
            shown = ", ".join(map(str, value)) if isinstance(value, list) else value
            out.append(f"  {st.muted(key.ljust(22))}{shown if shown not in (None, '') else st.muted('null')}")
    elif section == "cv":
        cv_md = next((p for p in files["cv"] if p.endswith("/cv.md")), None)
        out += [f"  {p}" for p in files["cv"]]
        if cv_md:
            out += [""] + markdown(st, (data_root / cv_md).read_text(encoding="utf-8"))
    elif section == "messages":
        for m in files["thread"]:
            out += ["", "  " + st.gold(message_title(m))] + markdown(st, m["body"])
        out += [f"  {p}" for p in files["files"]]
        if not files["thread"] and not files["files"]:
            out += ["", st.muted("  No messages yet.")]
    elif section in SECTIONS:
        text = files["texts"].get(SECTIONS[section])
        if not text:
            print(f"show: {job['id']} has no {SECTIONS[section]}", file=sys.stderr)
            return 1
        out += [""] + markdown(st, jdparts.display(text) if section == "jd" else text)
        shared = files["topics"].get(section) or []
        if shared:
            out += ["", "  " + st.gold("Shared topics")] + [f"  {t['title']}  {st.muted(t['path'])}" for t in shared]
    else:
        print(f"show: unknown section {section!r}. Use one of: {', '.join([*SECTIONS, 'cv', 'messages', 'data'])}", file=sys.stderr)
        return 2
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (RuntimeError, ValueError) as error:
        print(f"show: {error}", file=sys.stderr)
        sys.exit(1)
    except BrokenPipeError:
        sys.exit(0)
