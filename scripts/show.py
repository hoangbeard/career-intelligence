#!/usr/bin/env python3
"""Show one job in the terminal, laid out like its page in `career ui`.

  career show <job> [jd|analysis|notes|cv|interview-prep|offer|study-plan|data] [--plain]

<job> is a job ID (JOB-2026-001, 2026-001, or 1 for this year's latest) or
its folder. Without a section it shows the header (status, scores, next step,
links) and the job README (the Decision Card).
"""

from __future__ import annotations

import sys

from lib.paths import resolve_data_root
from lib.snapshot import LABELS, find_job, job_files, snapshot
from lib.tui import Style, markdown, rule, width

SECTIONS = {
    "jd": "jd.md",
    "analysis": "analysis.md",
    "notes": "notes.md",
    "interview-prep": "interview-prep.md",
    "offer": "offer.md",
    "study-plan": "study-plan.md",
}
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
        f"  {'Overall Match':<21}{st.bar(job.get('match_score'))}  {st.muted(job.get('match_band') or '')}",
        f"  {'Career Acceleration':<21}{st.bar(job.get('career_score'))}  {st.muted(job.get('career_band') or '')}",
    ]
    if job.get("role_mix"):
        lines.append(f"  {'Role mix':<21}{job['role_mix']}")
    if job.get("blocker"):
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


def main(argv: list[str]) -> int:
    plain = "--plain" in argv
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    st = Style(False if plain else None)
    data_root = resolve_data_root()
    data = snapshot(data_root)
    job = find_job(data_root, args[0], data["jobs"])
    if not job:
        print(f"show: no job {args[0]!r}. Try an ID such as {data['jobs'][-1]['id'] if data['jobs'] else 'JOB-2026-001'}.", file=sys.stderr)
        return 1
    files = job_files(data_root, job)
    section = args[1] if len(args) > 1 else None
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
    elif section in SECTIONS:
        text = files["texts"].get(SECTIONS[section])
        if not text:
            print(f"show: {job['id']} has no {SECTIONS[section]}", file=sys.stderr)
            return 1
        out += [""] + markdown(st, text)
    else:
        print(f"show: unknown section {section!r}. Use one of: {', '.join([*SECTIONS, 'cv', 'data'])}", file=sys.stderr)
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
