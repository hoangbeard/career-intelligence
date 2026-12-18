#!/usr/bin/env python3
"""Builds the generated files of a workspace from its data:

  README.md          what the repository holds, open jobs, how to use it
  jobs/README.md     every job grouped by status, and the companies
  jobs/index.json    the same data for scripts and the web UI
  profile/README.md  the career profile and work history at a glance
  reports/README.md  the cross-job reports

  career index            write the files
  career index --check    exit 1 if a file is stale; no writes
  career index --out DIR  write to DIR instead of the data root

A README.md without the generated mark on its first line belongs to the user
and is left alone (and reported).
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from lib.flat_yaml import parse_front_matter
from lib.jobs import load_jobs
from lib.knowledge import referenced_ids, topics
from lib.layout import (
    GENERATED_MARK,
    KNOWLEDGE_README,
    JOB_README,
    JOBS_INDEX_JSON,
    JOBS_INDEX_MD,
    PROFILE_README,
    REPORTS_README,
    ROOT_README,
    company_file,
)
from lib.paths import PLUGIN_ROOT, resolve_data_root
from lib.status import EMOJI, LABELS, OPEN_STATUSES, STATUS_TO_LABEL, normalize, shown, sync_decision_line
from lib.status import OPEN_LABELS as OPEN_NAMES

# Open statuses first, most advanced first; then the closed ones.
STATUS_ORDER = ["interview", "offer", "applied", "following", "analyzed", "accepted", "declined", "rejected", "skipped"]

# How each status shows: lib/status.py, shared with the dashboard and the terminal.
STATUS_LABELS = {status: shown(status) for status in STATUS_TO_LABEL}
LABEL_ORDER = [(f"{EMOJI[name]} {name}", meaning) for name, _color, meaning in LABELS]
OPEN_LABELS = {f"{EMOJI[name]} {name}" for name in OPEN_NAMES}

PLUGIN_URL = "https://github.com/hoangbeard/career-intelligence"


# --- reading -----------------------------------------------------------------


def load_companies(data_root: Path) -> list[dict]:
    directory = data_root / "jobs"
    if not directory.exists():
        return []
    rows = []
    for slug in sorted(p.name for p in directory.iterdir() if p.is_dir()):
        path = company_file(directory / slug)
        if not path.exists():
            continue
        rel = f"jobs/{slug}/{path.name}"
        meta = parse_front_matter(path.read_text(encoding="utf-8"), rel)
        name = meta.get("company")
        rows.append({"slug": slug, "name": slug if name is None else name, "path": rel})
    return rows


def read_profile(data_root: Path) -> dict:
    path = data_root / "profile" / "career-profile.md"
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    meta = parse_front_matter(text, "profile/career-profile.md")
    meta["_targets"] = section_bullets(text, "Target roles")
    return meta


def section_bullets(text: str, heading: str) -> list[str]:
    m = re.search(rf"^##\s+{re.escape(heading)}\s*$([\s\S]*?)(?=^##\s|\Z)", text, flags=re.M)
    if not m:
        return []
    items = [re.sub(r"^\s*[-*]\s+", "", line).strip() for line in m.group(1).split("\n") if re.match(r"^\s*[-*]\s+\S", line)]
    return [i for i in items if i and "<" not in i]


def read_work_history(data_root: Path) -> tuple[list[dict], list[str]]:
    directory = data_root / "profile" / "work-history"
    employers, notes = [], []
    if not directory.exists():
        return employers, notes
    for path in sorted(directory.glob("*.md")):
        if path.name.startswith("_"):
            notes.append(path.name)
            continue
        meta = parse_front_matter(path.read_text(encoding="utf-8"), f"profile/work-history/{path.name}")
        employers.append({**meta, "_file": path.name})
    employers.sort(key=lambda e: str(e.get("start") or ""), reverse=True)
    return employers, notes


# Kinds of report, by file name prefix: the reports README and the web UI group them.
REPORT_KINDS = [
    ("comparison", "Comparisons", "Several jobs side by side, ranked, with one recommendation (the `compare-jobs` skill)."),
    ("activity", "Activity reports", "What you did in a period: jobs found, applications sent, contacts, results."),
    ("other", "Other", "Other analyses across jobs."),
]


def report_kind(name: str) -> str:
    prefix = name.split("-", 1)[0]
    return prefix if prefix in ("comparison", "activity") else "other"


def read_reports(data_root: Path) -> list[dict]:
    directory = data_root / "reports"
    if not directory.exists():
        return []
    rows = []
    for path in sorted(directory.glob("*.md"), reverse=True):
        if path.name == "README.md":
            continue
        text = path.read_text(encoding="utf-8")
        title = next((line[2:].strip() for line in text.split("\n") if line.startswith("# ")), path.stem)
        date = re.search(r"(\d{4}-\d{2}(?:-\d{2})?)", path.name)
        rows.append({"file": path.name, "title": title, "date": date.group(1) if date else None, "kind": report_kind(path.name)})
    return rows


def plugin_version() -> str:
    try:
        return json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    except (OSError, ValueError, KeyError):
        return "?"


def plugin_skills() -> list[tuple[str, str]]:
    skills = []
    for path in sorted((PLUGIN_ROOT / "skills").glob("*/SKILL.md")):
        meta = parse_front_matter(path.read_text(encoding="utf-8"), str(path))
        description = str(meta.get("description") or "")
        first = re.split(r"(?<=\.)\s", description, maxsplit=1)[0]
        skills.append((str(meta.get("name") or path.parent.name), first))
    return skills


# --- formatting ----------------------------------------------------------------


def fmt(value) -> str:
    if value is None or value == "":
        return "—"
    if isinstance(value, list):
        return ", ".join(fmt_item(v) for v in value)
    return fmt_item(value)


def fmt_item(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return ",".join(fmt_item(v) for v in value)
    return str(value)


def cell(value) -> str:
    """Table cells must not break the Markdown table."""
    return fmt(value).replace("|", "\\|").replace("\n", " ")


def known(value):
    return None if value in ("unknown", "") else value


def label(job: dict) -> str | None:
    return STATUS_LABELS.get(job.get("status"))


def is_open(job: dict) -> bool:
    return normalize(job.get("status")) in OPEN_STATUSES


def job_target(job: dict, overviews: set[str]) -> str:
    """What the job ID opens, relative to the data root: the overview, else the data file."""
    if job["_path"] in overviews:
        return f"{job['_path']}/{JOB_README}"
    return f"{job['_path']}/{job.get('_file', 'job.yml')}"


def rel_to(target: str, folder: str) -> str:
    """A data-root path as a link from a file in `folder` ("" for the root)."""
    return target[len(folder) + 1 :] if folder and target.startswith(folder + "/") else target


def next_text(job: dict) -> str | None:
    if job.get("blocker"):
        return f"⚠️ {job['blocker']}"
    return job.get("next_step")


def plural(n: int, word: str, many: str | None = None, bold: bool = True) -> str:
    count = f"**{n}**" if bold else str(n)
    return f"{count} {word if n == 1 else many or word + 's'}"


def generated(md: str) -> str:
    return f"{GENERATED_MARK}\n\n{md.rstrip()}\n"


# --- jobs/README.md and jobs/index.json -----------------------------------------


def jobs_table(rows: list[dict], overviews: set[str], folder: str, with_next: bool) -> str:
    md = "| ID | Role | Company | Match | Career | Role mix | Mode | Recommendation |" + (" Next |" if with_next else "") + "\n"
    md += "|---|---|---|---:|---:|---|---|---|" + ("---|" if with_next else "") + "\n"
    for j in rows:
        target = rel_to(job_target(j, overviews), folder)
        md += (
            f"| [{j['id']}]({target}) | {cell(j.get('role'))} | {cell(j.get('company'))} "
            f"| {cell(j.get('match_score'))} | {cell(j.get('career_score'))} "
            f"| {cell(known(j.get('role_mix')))} | {cell(known(j.get('work_mode')))} | {cell(j.get('recommendation'))} |"
        )
        md += f" {cell(next_text(j))} |\n" if with_next else "\n"
    return md


def render_jobs_index(jobs: list[dict], companies: list[dict], generated_on: str, overviews: set[str]) -> str:
    md = (
        "# Jobs\n\n"
        f"> Updated: {generated_on} · {plural(len(jobs), 'job', bold=False)} · {plural(len(companies), 'company', 'companies', bold=False)} · "
        "[web dashboard](../README.md#web-dashboard): `career ui`\n\n"
        "One folder per company (its `README.md` is the company profile) and one folder per job inside it. "
        "Open a job ID for its overview and Decision Card.\n\n"
        "## Summary\n\n| Status | Meaning | Jobs |\n|---|---|---:|\n"
    )
    for name, meaning in LABEL_ORDER:
        n = sum(1 for j in jobs if label(j) == name)
        md += f"| {name} | {meaning} | {n} |\n"
    md += "\n## Jobs by status (newest ID first)\n"
    newest_first = sorted((j for j in jobs if normalize(j.get("status")) in STATUS_ORDER), key=lambda j: j["id"], reverse=True)
    for name, _meaning in LABEL_ORDER:
        rows = [j for j in newest_first if label(j) == name]
        if rows:
            md += f"\n### {name} ({len(rows)})\n\n" + jobs_table(rows, overviews, "jobs", name in OPEN_LABELS)
    unknown = [j for j in jobs if normalize(j.get("status")) not in STATUS_ORDER]
    if unknown:
        md += f"\n### Unknown status ({len(unknown)}): fix job.yml\n\n"
        for j in unknown:
            md += f"- {rel_to(j['_path'], 'jobs')} (status: {fmt(j.get('status'))})\n"

    md += "\n## Companies\n\n| Company | Jobs | Open |\n|---|---:|---:|\n"
    for c in companies:
        mine = [j for j in jobs if j.get("company_slug") == c["slug"]]
        md += f"| [{cell(c['name'])}]({rel_to(c['path'], 'jobs')}) | {len(mine)} | {sum(1 for j in mine if is_open(j))} |\n"

    by_domain: dict[str, list[dict]] = {}
    for j in jobs:
        for d in j.get("domains") or []:
            by_domain.setdefault(d, []).append(j)
    if by_domain:
        md += "\n## Jobs by domain\n\n"
        for d in sorted(by_domain):
            items = sorted(by_domain[d], key=lambda j: j["id"], reverse=True)
            links = " · ".join(f"[`{j['id']}`]({rel_to(job_target(j, overviews), 'jobs')})" for j in items)
            md += f"- **{d}** ({len(items)}): {links}\n"
    return generated(md)


def render_jobs_json(jobs: list[dict], companies: list[dict], generated_on: str, overviews: set[str]) -> str:
    index_jobs = []
    for job in sorted(jobs, key=lambda j: j["id"]):
        meta = {k: v for k, v in job.items() if not k.startswith("_") and k != "eng_grc_ratio"}
        meta["role_mix"] = job.get("role_mix") if job.get("role_mix") is not None else job.get("eng_grc_ratio")
        for key in ("recommendation", "match_score", "career_score", "next_step", "blocker", "status_changed_at", "last_checked_at"):
            meta[key] = job.get(key)
        for key in ("source_urls", "domains"):
            meta[key] = [] if job.get(key) is None else job[key]
        meta["label"] = (label(job) or "unknown").split(" ", 1)[-1]
        meta["open"] = is_open(job)
        meta["id_year"] = int(job["id"][4:8])
        meta["path"] = job["_path"]
        meta["file"] = f"{job['_path']}/{job.get('_file', 'job.yml')}"
        meta["overview"] = f"{job['_path']}/{JOB_README}" if job["_path"] in overviews else None
        index_jobs.append(meta)
    data = {
        "schema_version": 3,
        "generated_on": generated_on,
        "job_count": len(index_jobs),
        "company_count": len(companies),
        "jobs": index_jobs,
        "companies": companies,
    }
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


# --- profile/README.md and reports/README.md ------------------------------------------


def profile_extras(data_root: Path) -> list[tuple[str, str]]:
    """Other files and folders the user keeps in profile/, with a count for folders."""
    directory = data_root / "profile"
    if not directory.is_dir():
        return []
    skip = {"README.md", "career-profile.md", "work-history"}
    out = []
    for path in sorted(directory.iterdir()):
        if path.name in skip or path.name.startswith((".", "photo.")):
            continue
        if path.is_dir():
            files = [p for p in path.rglob("*") if p.is_file() and not p.name.startswith(".")]
            out.append((path.name + "/", f"{len(files)} file{'' if len(files) == 1 else 's'}"))
        else:
            out.append((path.name, ""))
    return out


def render_profile_readme(
    profile: dict, employers: list[dict], notes: list[str], has_photo: bool, extras: list[tuple[str, str]] | None = None
) -> str:
    md = (
        "# Profile\n\n"
        "Who you are and what you want. Skills score every job against these files, and CVs may only claim "
        "what the work history says.\n\n"
        "| File | What it holds |\n|---|---|\n"
        "| [career-profile.md](career-profile.md) | Targets, role mix, preferences, language, pay, CV rules |\n"
        "| [work-history/](work-history/) | One file per employer: the only evidence source |\n"
    )
    if has_photo:
        md += "| `photo.jpg` | Photo for the photo CV template |\n"
    for name, info in extras or []:
        md += f"| [{cell(name)}]({quote(name)}) | {info or 'Your file'} |\n"
    if profile:
        md += "\n## Settings\n\n| | |\n|---|---|\n"
        for key, name in (
            ("name", "Name"),
            ("location", "Location"),
            ("language", "Language"),
            ("timezone", "Timezone"),
            ("currency", "Currency"),
            ("cv_template", "CV template"),
            ("evidence_window_months", "Evidence window (months)"),
        ):
            value = profile.get(key) if key != "cv_template" else profile.get(key) or "classic"
            if value not in (None, "") and "<" not in str(value):
                md += f"| {name} | {cell(value)} |\n"
        if profile.get("_targets"):
            md += "\n**Target roles:** " + " · ".join(profile["_targets"]) + "\n"
    md += "\n## Work history\n\n"
    if employers:
        md += "| Employer | From | To | Titles | Verified |\n|---|---|---|---|---|\n"
        for e in employers:
            verified = "✅" if str(e.get("verified")).lower() == "true" else "❌"
            md += (
                f"| [{cell(e.get('company') or e['_file'])}](work-history/{e['_file']}) | {cell(e.get('start'))} "
                f"| {cell(e.get('end'))} | {cell(e.get('titles'))} | {verified} |\n"
            )
    else:
        md += "Empty. Ask the agent to build it from your CV (the `onboarding` or `work-history` skill).\n"
    if notes:
        md += "\nNotes (not employers): " + " · ".join(f"[{n}](work-history/{n})" for n in notes) + "\n"
    return generated(md)


def render_reports_readme(reports: list[dict]) -> str:
    md = (
        "# Reports\n\nDocuments about several jobs at once. A document about one job stays in its folder; "
        "your own projects and files go in `profile/`.\n\n"
        "| File name | Kind |\n|---|---|\n"
        + "".join(f"| `{kind}-YYYY-MM-<topic>.md` | {name}: {text} |\n" for kind, name, text in REPORT_KINDS[:2])
    )
    if not reports:
        return generated(md + '\nNone yet. Ask the agent to "compare these jobs".\n')
    for kind, name, _ in REPORT_KINDS:
        rows = [r for r in reports if r.get("kind", "other") == kind]
        if rows:
            md += f"\n## {name}\n\n| Date | Report |\n|---|---|\n"
            md += "".join(f"| {cell(r['date'])} | [{cell(r['title'])}]({r['file']}) |\n" for r in rows)
    return generated(md)


# --- README.md ------------------------------------------------------------------


def render_root_readme(
    jobs: list[dict], companies: list[dict], profile: dict, reports: list[dict], employers: list[dict],
    generated_on: str, overviews: set[str], has_instructions: bool = True, has_memory: bool = True,
) -> str:
    name = profile.get("name") if profile.get("name") and "<" not in str(profile.get("name")) else None
    open_jobs = sorted((j for j in jobs if is_open(j)), key=lambda j: (STATUS_ORDER.index(normalize(j["status"])), j["id"]))
    md = f"# Career workspace{f' · {name}' if name else ''}\n\n"
    md += (
        "The private record of a job search and career: every job considered, the analysis behind each "
        "decision, the CVs sent and what happened next. It is managed by the "
        f"[career-intelligence]({PLUGIN_URL}) plugin for Claude Code, Codex and Cursor. This repository holds "
        "only data; the workflows come from the plugin.\n\n"
        "> **Keep this repository private.** It holds CVs, pay figures and recruiter conversations.\n\n"
        f"{plural(len(jobs), 'job')} · **{len(open_jobs)}** open · "
        f"{plural(len(companies), 'company', 'companies')} · "
        f"{plural(len(employers), 'employer')} in the work history · updated {generated_on}\n\n"
    )
    md += "## Open jobs\n\n"
    if open_jobs:
        shown = open_jobs[:10]
        md += "| ID | Role | Company | Status | Match | Next |\n|---|---|---|---|---:|---|\n"
        for j in shown:
            md += (
                f"| [{j['id']}]({job_target(j, overviews)}) | {cell(j.get('role'))} | {cell(j.get('company'))} "
                f"| {label(j)} | {cell(j.get('match_score'))} | {cell(next_text(j))} |\n"
            )
        if len(open_jobs) > len(shown):
            md += f"\n… and {len(open_jobs) - len(shown)} more in [jobs/](jobs/README.md).\n"
    else:
        md += 'None. Paste a job link or description and ask the agent to "analyze this JD".\n'

    md += (
        "\n## What is here\n\n| Section | What it holds |\n|---|---|\n"
        f"| [jobs/](jobs/README.md) | Every job by status ({len(jobs)}), one folder per company and per job |\n"
        f"| [profile/](profile/README.md) | Career profile and work history: the only evidence source |\n"
        f"| [reports/](reports/README.md) | Comparisons across jobs ({len(reports)}) |\n"
    )
    if has_instructions:
        md += "| [instructions.md](instructions.md) | Lasting preferences for the agent |\n"
    if has_memory:
        md += "| [memory.md](memory.md) | Facts the agent keeps across sessions |\n"
    md += (
        "\nA job folder, `jobs/<company>/YYYY-MM-<role>/`:\n\n"
        "| File | What it holds |\n|---|---|\n"
        "| `README.md` | Overview and Decision Card: recommendation, scores, fit, risks, next step |\n"
        "| `jd.md` | The job in a glance, then the posting word for word |\n"
        "| `analysis.md` | The evidence: requirement match, scoring, assumptions |\n"
        "| `job.yml` | Tracking data: status, scores, links, contacts, history |\n"
        "| `notes.md` | Private notes and the agent brief |\n"
        "| `cv/` | The tailored CV (`cv.md`) and its PDF |\n"
        "| `messages/` | Messages drafted, sent or received |\n"
        "| `study-guide.md` | Terms and topics to review for this role |\n"
        "| `interview.md` | Common questions with answer outlines, then role questions |\n"
        "| `offer.md` | Added when an offer arrives |\n"
    )

    md += (
        "\n## Use it\n\n"
        f"1. Install the [career-intelligence]({PLUGIN_URL}#install) plugin in Claude Code, Codex or Cursor.\n"
        "2. Open this repository with the agent. The session starts with a short status: open jobs and next steps.\n"
        "3. Ask in plain words. Every change is committed and pushed with `career save`, so the laptop, "
        "cloud agents and the phone see the same data.\n\n"
        "| Ask | Skill | What it does |\n|---|---|---|\n"
    )
    asks = {
        "onboarding": '"Set me up"',
        "jd-pipeline": '"Analyze this JD" + link, file or text',
        "company-analysis": '"Research this company"',
        "compensation-analysis": '"Is this salary fair?"',
        "compare-jobs": '"Compare these jobs"',
        "interview-prep": '"Prepare me for the interview"',
        "recruiter-reply": '"Reply to this recruiter"',
        "writing-style": '"Learn my writing style"',
        "offer-review": '"Review this offer"',
        "work-history": '"Add my last job to my history"',
        "export-cv": '"Export my CV to PDF"',
    }
    skills = dict(plugin_skills())
    for skill, ask in asks.items():
        if skill in skills:
            md += f"| {ask} | [`{skill}`]({PLUGIN_URL}/blob/main/skills/{skill}/SKILL.md) | {cell(skills[skill])} |\n"

    md += (
        "\n## Web dashboard\n\n"
        "```bash\ncareer ui\n```\n\n"
        "Opens a local dashboard at http://127.0.0.1:8765: pipeline by status, scores, next steps, every job with "
        "its Decision Card, CV preview and PDF, companies, the profile and the work history. It runs only on your "
        "machine; its one write is the Export PDF button. `career status` and `career show <JOB-ID>` give the same view in the terminal.\n\n"
        "Run these in your own terminal, inside this repository. If `career` is not found there, ask the agent once "
        "to run `career install-cli`. In a chat, say \"show status\" or \"show job 7\".\n"
    )
    md += (
        "\n## How it works\n\n"
        "- **Skills** (from the plugin) hold the workflows: how to analyse a JD, score fit, tailor a CV.\n"
        "- **Your data** (this repository) is plain Markdown and YAML, readable on GitHub and kept in git history.\n"
        "- **The `career` command** does the mechanical parts: job IDs, this index, checking a CV against the "
        "work history (`career verify-cv`), PDF export, saving and syncing.\n"
        "- Fit is scored only from `profile/work-history/`. Nothing is invented, and confidential employer "
        "details never go into a CV.\n"
        f"\n<sub>Generated by career-intelligence {plugin_version()}.</sub>\n"
    )
    return generated(md)


# --- main -----------------------------------------------------------------------------


def render_knowledge_readme(data_root: Path, jobs: list[dict], library: dict[str, dict]) -> str:
    used: dict[str, list[dict]] = {}
    for job in jobs:
        texts = [p.read_text(encoding="utf-8") for p in (data_root / job["_path"] / n for n in ("study-guide.md", "interview.md")) if p.is_file()]
        for topic_id in referenced_ids(*texts):
            used.setdefault(topic_id, []).append(job)
    md = (
        "# Knowledge\n\n"
        "Topics written once and shared by every job: study guides and interview files link here.\n\n"
        "| Topic | id | Jobs |\n|---|---|---|\n"
    )
    for topic_id, topic in sorted(library.items(), key=lambda kv: kv[1]["title"].lower()):
        links = " · ".join(f"[`{j['id']}`](../{j['_path']}/)" for j in used.get(topic_id, []))
        md += f"| [{cell(topic['title'])}]({topic_id}.md) | `{topic_id}` | {links} |\n"
    return generated(md)


def build(data_root: Path, generated_on: str) -> dict[str, str]:
    jobs = load_jobs(data_root)
    companies = load_companies(data_root)
    overviews = {j["_path"] for j in jobs if (data_root / j["_path"] / JOB_README).is_file()}
    profile = read_profile(data_root)
    employers, notes = read_work_history(data_root)
    reports = read_reports(data_root)
    has_photo = any((data_root / "profile").glob("photo.*"))
    library = topics(data_root)
    extra = {KNOWLEDGE_README: render_knowledge_readme(data_root, jobs, library)} if library else {}
    return {
        **extra,
        ROOT_README: render_root_readme(
            jobs, companies, profile, reports, employers, generated_on, overviews,
            (data_root / "instructions.md").exists(), (data_root / "memory.md").exists(),
        ),
        JOBS_INDEX_MD: render_jobs_index(jobs, companies, generated_on, overviews),
        JOBS_INDEX_JSON: render_jobs_json(jobs, companies, generated_on, overviews),
        PROFILE_README: render_profile_readme(profile, employers, notes, has_photo, profile_extras(data_root)),
        REPORTS_README: render_reports_readme(reports),
    }


def strip_date(text: str) -> str:
    """The date stamp changes daily; ignore it when checking for drift."""
    text = re.sub(r"(> Updated: )\d{4}-\d{2}-\d{2}", r"\1<date>", text)
    text = re.sub(r"(updated )\d{4}-\d{2}-\d{2}", r"\1<date>", text)
    return re.sub(r'^(\s*"generated_on":\s*)"\d{4}-\d{2}-\d{2}"', r'\1"<date>"', text, count=1, flags=re.M)


def owned_by_user(path: Path) -> bool:
    """A Markdown file someone wrote by hand: never overwrite it."""
    if path.suffix != ".md" or not path.exists():
        return False
    return not path.read_text(encoding="utf-8").startswith(GENERATED_MARK)


def today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def decision_lines(data_root: Path) -> dict[Path, str]:
    """Job READMEs whose decision line no longer matches job.yml (status,
    scores, recommendation), with the corrected text."""
    out = {}
    for job in load_jobs(data_root, allow_duplicates=True):
        readme = data_root / job["_path"] / JOB_README
        if readme.is_file():
            text = readme.read_text(encoding="utf-8")
            fixed = sync_decision_line(text, job)
            if fixed is not None:
                out[readme] = fixed
    return out


def main(argv: list[str]) -> int:
    data_root = resolve_data_root()
    out_dir = data_root
    if "--out" in argv:
        i = argv.index("--out")
        out_dir = Path(argv[i + 1] if i + 1 < len(argv) else "").resolve()
    outputs = build(data_root, today_utc())
    jobs = json.loads(outputs[JOBS_INDEX_JSON])
    counts = f"{plural(jobs['job_count'], 'job', bold=False)}, {plural(jobs['company_count'], 'company', 'companies', bold=False)}"
    skipped = [name for name in outputs if owned_by_user(out_dir / name)]
    for name in skipped:
        del outputs[name]

    lines = decision_lines(data_root) if out_dir == data_root else {}
    if "--check" in argv:
        stale = [f"{p.relative_to(data_root).as_posix()}: decision line differs from job.yml" for p in lines]
        for name, expected in outputs.items():
            path = out_dir / name
            if not path.exists():
                stale.append(f"{name}: missing")
            elif strip_date(path.read_text(encoding="utf-8")) != strip_date(expected):
                stale.append(f"{name}: out of date")
        if stale:
            print("Index is stale:\n  " + "\n  ".join(stale) + "\nRun: career index", file=sys.stderr)
            return 1
        print(f"Index is current: {counts}")
        from lib import jd as jdparts

        for line in jdparts.summarize(jdparts.scan(data_root, load_jobs(data_root, allow_duplicates=True))):
            print(f"warning: {line}")
        return 0

    # Leave files alone when only the date would change: fewer merge conflicts
    # between sessions that save on different days.
    written = []
    # The decision line of each job README mirrors job.yml; job.yml wins.
    for path, text in lines.items():
        path.write_text(text, encoding="utf-8", newline="")
    if lines:
        print(f"Updated the decision line of {len(lines)} job README(s) from job.yml")
    for name, text in outputs.items():
        path = out_dir / name
        if path.exists() and strip_date(path.read_text(encoding="utf-8")) == strip_date(text):
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="")
        written.append(name)
    summary = f"Wrote {', '.join(written)}" if written else "Index unchanged"
    print(f"{summary} in {out_dir}: {counts}")
    for name in skipped:
        print(f"note: {name} was written by hand, so it is not generated. Delete it to get the generated one.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (RuntimeError, ValueError, OSError) as error:
        print(error, file=sys.stderr)
        sys.exit(1)
