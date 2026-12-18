"""One read of a workspace, shared by the web UI (`career ui`) and the terminal
views (`career status`, `career show`), so both show the same numbers, labels
and order."""

from __future__ import annotations

import json
from pathlib import Path

from . import jd as jdparts
from .flat_yaml import parse_flat_yaml
from .knowledge import compose_interview, referenced
from .layout import JOB_README, job_file
from .messages import conversations

from .status import BANDS, EMOJI, LABELS, OPEN_LABELS, STAGES, STATUS_TO_LABEL, band, history_of, lifecycle  # noqa: F401 - shared names

# The tabs of a job, the same in the web UI, `career show` and the chat views:
# key (route and section name), label, file. Every job shows every tab except
# Offer, which appears once there is an offer; an empty tab says how to fill it.
JOB_TABS = [
    ("", "Overview", JOB_README),
    ("jd", "Job description", "jd.md"),
    ("analysis", "Analysis", "analysis.md"),
    ("cv", "CV", None),
    ("study", "Study guide", "study-guide.md"),
    ("interview", "Interview", "interview.md"),
    ("offer", "Offer", "offer.md"),
    ("messages", "Messages", None),
    ("notes", "Notes", "notes.md"),
    ("data", "Data", "job.yml"),
]
# Files written before 3.4, read in place of the new name until `career migrate`.
OLD_NAMES = {"study-guide.md": "study-plan.md", "interview.md": "interview-prep.md"}
TEXT_FILES = [name for _, _, name in JOB_TABS if name and name != "job.yml"]


def _has(folder: Path) -> set[str]:
    have = set()
    for name in ("interview.md", "offer.md", "study-guide.md"):
        if (folder / name).is_file() or (name in OLD_NAMES and (folder / OLD_NAMES[name]).is_file()):
            have.add(name)
    return have


def _profile_files(data_root: Path) -> list[dict]:
    """Folders and files the user keeps in profile/, besides the ones the views show on their own."""
    directory = data_root / "profile"
    if not directory.is_dir():
        return []
    skip = {"README.md", "career-profile.md", "work-history"}
    groups: dict[str, list[str]] = {}
    for path in sorted(directory.rglob("*")):
        rel = path.relative_to(directory)
        if not path.is_file() or rel.parts[0] in skip or any(part.startswith(".") for part in rel.parts):
            continue
        folder = rel.parts[0] if len(rel.parts) > 1 else ""
        groups.setdefault(folder, []).append(path.relative_to(data_root).as_posix())
    return [{"folder": folder, "files": files} for folder, files in sorted(groups.items(), key=lambda kv: (kv[0] == "", kv[0]))]


def _role_mix(data_root: Path) -> list[dict]:
    """The target role mix from the career profile's table: dimension and share."""
    import re

    path = data_root / "profile" / "career-profile.md"
    if not path.is_file():
        return []
    m = re.search(r"^##\s+Role mix\s*$([\s\S]*?)(?=^##\s|\Z)", path.read_text(encoding="utf-8"), flags=re.M)
    out = []
    for line in (m.group(1).split("\n") if m else []):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and re.fullmatch(r"\d{1,3}", cells[1]):
            out.append({"dimension": cells[0], "target": int(cells[1])})
    return out


def _applied_on(job: dict) -> str | None:
    for date, status in history_of(job):
        if status == "applied":
            return date
    if job.get("status") == "applied" and job.get("status_changed_at"):
        return str(job["status_changed_at"])[:10]
    if job.get("flow", {}).get("reached", 0) >= 1 and job.get("contacted_at"):
        return str(job["contacted_at"])[:10]  # older jobs: first contact, close to the application
    return None


def snapshot(data_root: Path) -> dict:
    """Everything the views need, from the same code that writes the index."""
    from build_index import build, read_profile, read_reports, read_work_history, today_utc  # scripts/ on sys.path

    built = build(data_root, today_utc())
    index = json.loads(built["jobs/index.json"])
    profile = read_profile(data_root)
    employers, notes = read_work_history(data_root)
    jobs = index["jobs"]
    counts = {name: 0 for name, _, _ in LABELS}
    for job in jobs:
        have = _has(data_root / job["path"])
        job["flow"] = lifecycle(job, have)
        job["docs"] = sorted(have)
        job["applied_on"] = _applied_on(job)
        if job["applied_on"] and not job["flow"]["steps"][1]["date"] and job["flow"]["reached"] >= 1:
            job["flow"]["steps"][1]["date"] = job["applied_on"]
        job["month"] = str(job.get("contact_month") or "")[:7] or job["path"].split("/")[-1][:7]
        label = STATUS_TO_LABEL.get(job.get("status"))
        job["label"] = label or "Unknown"
        job["match_band"] = band(job.get("match_score"))
        job["career_band"] = band(job.get("career_score"))
        if label:
            counts[label] += 1
    open_jobs = [j for j in jobs if j["label"] in OPEN_LABELS]
    scored = [j["match_score"] for j in open_jobs if isinstance(j.get("match_score"), (int, float))]
    return {
        "generated_on": index["generated_on"],
        "name": profile.get("name") if profile.get("name") and "<" not in str(profile.get("name")) else None,
        "profile": {k: v for k, v in profile.items() if not k.startswith("_")},
        "targets": profile.get("_targets", []),
        "role_mix": _role_mix(data_root),
        "profile_files": _profile_files(data_root),
        "stages": [name for _, name in STAGES],
        "job_tabs": [{"key": k, "label": l, "file": f} for k, l, f in JOB_TABS],
        "employers": [{k: v for k, v in e.items()} for e in employers],
        "history_notes": notes,
        "labels": [{"name": n, "color": c, "meaning": m, "count": counts[n]} for n, c, m in LABELS],
        "open_labels": OPEN_LABELS,
        "jobs": jobs,
        "companies": index["companies"],
        "reports": read_reports(data_root),
        "stats": {
            "total": len(jobs),
            "open": len(open_jobs),
            "companies": len(index["companies"]),
            "avg_match_open": round(sum(scored) / len(scored)) if scored else None,
            "employers": len(employers),
        },
    }


def find_job(data_root: Path, key: str, jobs: list[dict]) -> dict | None:
    """A job by ID (JOB-2026-001, 2026-001 or 1 for this year's) or by its folder."""
    key = key.strip()
    for job in jobs:
        if job["id"] == key or job["path"] == key or job["path"].endswith("/" + key.strip("/")):
            return job
    tail = key.upper().removeprefix("JOB-")
    if "-" in tail:  # 2026-001
        year, _, number = tail.partition("-")
        wanted = f"JOB-{year}-{number.zfill(3)}"
        return next((j for j in jobs if j["id"] == wanted), None)
    matches = [j for j in jobs if tail.isdigit() and j["id"].endswith("-" + tail.zfill(3))]
    return matches[-1] if matches else None  # the latest year


def job_files(data_root: Path, job: dict) -> dict:
    """The text files of a job and the lists of its CV, message and other files."""
    folder = data_root / job["path"]
    out: dict = {"texts": {}, "cv": [], "messages": [], "files": [], "other": []}
    for name in TEXT_FILES:
        path = folder / name
        if not path.is_file() and name in OLD_NAMES:
            path = folder / OLD_NAMES[name]
        if path.is_file():
            out["texts"][name] = path.read_text(encoding="utf-8")
    if "jd.md" in out["texts"]:
        out["jd"] = jdparts.view(out["texts"]["jd.md"])
    data = job_file(folder)
    if data.is_file():
        out["texts"][data.name] = data.read_text(encoding="utf-8")
        out["data"] = parse_flat_yaml(out["texts"][data.name], data.name)
    for sub in ("cv", "messages", "files"):
        directory = folder / sub
        if directory.is_dir():
            out[sub] = sorted(
                p.relative_to(data_root).as_posix()
                for p in directory.rglob("*")
                if p.is_file() and "preview" not in p.relative_to(directory).parts
            )
    person = (out.get("data") or {}).get("contact_person")
    out["thread"], out["contacts"] = conversations(data_root, out["messages"], str(person or ""))
    study, interview = out["texts"].get("study-guide.md", ""), out["texts"].get("interview.md", "")
    out["topics"] = {"study": referenced(data_root, study), "interview": referenced(data_root, interview)}
    if interview:
        out["texts"]["interview.md"] = compose_interview(data_root, interview)
    known = set(out["texts"]) | set(OLD_NAMES.values()) | {"cv", "messages", "files"}
    out["other"] = sorted(
        p.relative_to(data_root).as_posix() for p in folder.iterdir() if p.name not in known and not p.name.startswith(".")
    )
    return out
