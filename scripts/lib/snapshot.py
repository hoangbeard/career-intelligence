"""One read of a workspace, shared by the web UI (`career ui`) and the terminal
views (`career status`, `career show`), so both show the same numbers, labels
and order."""

from __future__ import annotations

import json
from pathlib import Path

from .flat_yaml import parse_flat_yaml
from .layout import JOB_README, job_file

# Label, colour name and meaning, in display order. Status values map onto them.
LABELS = [
    ("Offer", "offer", "Offer received"),
    ("Interview", "interview", "In the interview process"),
    ("Applied", "applied", "Application sent, waiting for a reply"),
    ("Following", "following", "Not applied yet, keeping an eye on it"),
    ("Analyzed", "analyzed", "Analyzed only, not applied yet"),
    ("Accepted", "accepted", "Offer accepted"),
    ("Declined", "declined", "You turned it down"),
    ("Rejected", "rejected", "The employer said no"),
    ("Skipped", "skipped", "You passed, or the posting closed"),
]
STATUS_TO_LABEL = {
    "offer": "Offer",
    "interviewing": "Interview",
    "applied": "Applied",
    "watching": "Following",
    "analyzed": "Analyzed",
    "new": "Analyzed",
    "accepted": "Accepted",
    "declined": "Declined",
    "rejected": "Rejected",
    "skipped": "Skipped",
}
# One coloured mark per label, for Markdown views (chat replies, GitHub).
EMOJI = {
    "Offer": "🟡",
    "Interview": "🟣",
    "Applied": "🔵",
    "Following": "🟢",
    "Analyzed": "⚪",
    "Accepted": "✅",
    "Declined": "🟠",
    "Rejected": "🔴",
    "Skipped": "⚫",
    "Unknown": "◽",
}
OPEN_LABELS = ["Offer", "Interview", "Applied", "Following", "Analyzed"]
BANDS = [(90, "Excellent"), (80, "Strong"), (70, "Good"), (60, "Moderate"), (0, "Weak")]


def band(score) -> str | None:
    if not isinstance(score, (int, float)):
        return None
    return next(name for floor, name in BANDS if score >= floor)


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
    for name in (JOB_README, "jd.md", "analysis.md", "notes.md", "interview-prep.md", "offer.md", "study-plan.md"):
        path = folder / name
        if path.is_file():
            out["texts"][name] = path.read_text(encoding="utf-8")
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
    known = set(out["texts"]) | {"cv", "messages", "files"}
    out["other"] = sorted(
        p.relative_to(data_root).as_posix() for p in folder.iterdir() if p.name not in known and not p.name.startswith(".")
    )
    return out
