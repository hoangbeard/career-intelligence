#!/usr/bin/env python3
"""Brings an older data root up to the current format. Dry run by default.

  career migrate                 show what would change
  career migrate --write         apply the changes
  options for a profile without front matter:
    --name "<Full Name>" --language vi --timezone +07:00 --currency VND --location "<City, Country>"

Changes (each one is skipped when already done, so running twice is safe):
  - jobs/*/*/metadata.yml: add `schema: 5`; rename `eng_grc_ratio` to `role_mix`.
    Other keys and every value are kept as they are.
  - profile/career-profile.md: add the front matter block if it has none.
  - profile/work-history/README.md: rename to _index.md (files starting with
    "_" are not employer files).
  - companies/<slug>/profile.md: move to jobs/<slug>/company.md and update
    mentions of the old path in job files, reports/ and memory.md. Never touches
    source.*, jd.md or artifacts/ (kept as received or as sent). A company with a
    file at both places is reported as a conflict and left alone.
  - data schema 6 (the job folder layout): metadata.yml -> job.yml (paths
    relative to the job folder; next_step and blocker from CONTEXT.md),
    report.md -> analysis.md, offer-review.md -> offer.md, CONTEXT.md joins
    notes.md as "Agent brief", artifacts/ splits into cv/ (cv.md and CV PDFs),
    messages/ (Markdown and text) and files/ (anything else); page previews
    and the JD as received (source.*) are deleted when jd.md exists, and extra
    copies of the posting are appended to jd.md. jobs/<company>/company.md ->
    README.md. INDEX.md and index.json move to jobs/ (rebuilt by career index).
    Links inside the job's Markdown follow the moves.
  - .github/workflows/career-sync.yml (merges cloud agent branches into the
    default branch): added when missing, replaced by the current version when
    it came from an earlier one and was not edited.
  - an old private instance (a full copy of the skeleton with
    .career-intelligence-instance and data/): remove the skeleton copy, move
    data/ to the top of the repository and add the workspace files, so the
    repository holds data only and the plugin brings the tools.
Also reports relative Markdown links that point to missing files. Apart from
the old company path, report and note text is never rewritten.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote

import subprocess

from init import init as init_workspace, workspace_files
from lib.paths import LEGACY_INSTANCE_MARKER, WORKSPACE_MARKER, find_workspace, resolve_data_root

# A path from the data root, not part of a URL such as itviec.com/companies/x/profile.md.
OLD_COMPANY_PATH = re.compile(r"(?<![\w./:-])companies/([a-z0-9][a-z0-9-]*)/profile\.md")
JOB_FILES_WITH_PATHS = {"report.md", "notes.md", "CONTEXT.md", "interview-prep.md", "offer-review.md", "metadata.yml"}


def _option(argv: list[str], name: str, fallback: str) -> str:
    flag = f"--{name}"
    if flag in argv:
        i = argv.index(flag)
        if i + 1 < len(argv) and argv[i + 1]:
            return argv[i + 1]
    return fallback


def _walk(directory: Path) -> list[Path]:
    out: list[Path] = []
    for entry in sorted(directory.iterdir(), key=lambda p: p.name):
        if entry.name.startswith("."):
            continue
        if entry.is_dir():
            out.extend(_walk(entry))
        else:
            out.append(entry)
    return out


def migrate_metadata(text: str) -> tuple[str, list[str]]:
    updated = text
    notes = []
    if not re.search(r"^schema:", updated, flags=re.M):
        # After any leading comment lines, before the first key.
        lines = updated.split("\n")
        at = next((i for i, line in enumerate(lines) if re.match(r"[A-Za-z_]", line)), len(lines))
        lines.insert(at, "schema: 5")
        updated = "\n".join(lines)
        notes.append("add schema: 5")
    if re.search(r"^eng_grc_ratio:", updated, flags=re.M) and not re.search(r"^role_mix:", updated, flags=re.M):
        updated = re.sub(r"^eng_grc_ratio:", "role_mix:", updated, count=1, flags=re.M)
        notes.append("eng_grc_ratio -> role_mix")
    return updated, notes


def profile_front_matter(name: str, language: str, timezone: str, currency: str, location: str) -> str:
    def q(value: str) -> str:
        return json.dumps(value, ensure_ascii=False)

    pattern = re.sub(r"\s+", "", name) + "_<Company>_<Role>"
    return "\n".join(
        [
            "---",
            f"name: {q(name)}",
            f"language: {q(language)}",
            f"timezone: {q(timezone)}",
            f"currency: {q(currency)}",
            f"location: {q(location)}",
            f"cv_file_pattern: {q(pattern)}",
            "evidence_window_months: 60",
            "---",
            "",
        ]
    )


def _may_mention_company_path(rel_path: str) -> bool:
    parts = rel_path.split("/")
    if parts[0] == "jobs":
        return (len(parts) == 4 and parts[3] in JOB_FILES_WITH_PATHS) or (len(parts) == 3 and parts[2] == "company.md")
    if parts[0] == "reports":
        return rel_path.endswith(".md")
    return rel_path == "memory.md" or (parts[0] == "companies" and parts[-1] == "profile.md")


def _remove_empty_companies(old_root: Path) -> None:
    for directory in [*(p for p in old_root.iterdir() if p.is_dir()), old_root]:
        (directory / ".gitkeep").unlink(missing_ok=True)
        if not any(directory.iterdir()):
            directory.rmdir()


def migrate_companies(data_root: Path, write: bool) -> tuple[list[str], list[str]]:
    old_root = data_root / "companies"
    jobs_root = data_root / "jobs"
    if not old_root.is_dir():
        return [], []
    changes: list[str] = []
    conflicts: list[str] = []
    moved: set[str] = set()
    for source in sorted(old_root.glob("*/profile.md")):
        slug = source.parent.name
        target = jobs_root / slug / "company.md"
        if target.exists():
            conflicts.append(f"companies/{slug}/profile.md and jobs/{slug}/company.md both exist; merge them by hand")
            continue
        moved.add(slug)
        changes.append(f"companies/{slug}/profile.md -> jobs/{slug}/company.md")
        if write:
            target.parent.mkdir(parents=True, exist_ok=True)
            source.rename(target)

    def new_path(match: re.Match) -> str:
        return f"jobs/{match.group(1)}/company.md" if match.group(1) in moved else match.group(0)

    for path in _walk(data_root):
        rel = path.relative_to(data_root).as_posix()
        if not _may_mention_company_path(rel):
            continue
        text = path.read_text(encoding="utf-8")
        updated = OLD_COMPANY_PATH.sub(new_path, text)
        if updated != text:
            changes.append(f"{rel}: update company profile path")
            if write:
                path.write_text(updated, encoding="utf-8", newline="")
    if write:
        _remove_empty_companies(old_root)
    return changes, conflicts


# Top-level entries an old instance copied from the skeleton. Anything else at
# the top is the user's and is left alone.
SKELETON_ENTRIES = [
    ".agents", ".claude", ".omp", ".cursor", ".github", ".venv", ".pre-commit-config.yaml",
    ".editorconfig", ".gitattributes", ".gitignore", "AGENTS.md", "CLAUDE.md", "LICENSE", "README.md",
    "SECURITY.md", "examples", "kilo.jsonc", "requirements-pdf.in", "requirements-pdf.txt", "scripts",
    "skills", "templates", "tests", LEGACY_INSTANCE_MARKER,
]


def _git(top: Path, *args: str) -> bool:
    return subprocess.run(["git", *args], cwd=top, capture_output=True, text=True).returncode == 0


def migrate_instance(top: Path, write: bool) -> tuple[list[str], list[str]]:
    """Old private instance -> workspace. Returns (changes, left alone)."""
    data = top / "data"
    if not (top / LEGACY_INSTANCE_MARKER).is_file() or not data.is_dir() or (top / WORKSPACE_MARKER).exists():
        return [], []
    in_git = (top / ".git").exists()
    changes = [f"remove skeleton copy: {name}" for name in SKELETON_ENTRIES if (top / name).exists()]
    kept = sorted(
        p.name for p in top.iterdir() if p.name not in {".git", "data", *SKELETON_ENTRIES}
    )
    clashes = [p.name for p in data.iterdir() if p.name not in SKELETON_ENTRIES and (top / p.name).exists() and p.name != ".gitkeep"]
    if clashes:
        return [], [f"cannot move data/ to the top: {', '.join(clashes)} already exist there"]
    changes += [f"data/{p.name} -> {p.name}" for p in sorted(data.iterdir()) if p.name != ".gitkeep"]
    added = [WORKSPACE_MARKER, "AGENTS.md", "CLAUDE.md", ".gitignore", ".gitattributes"]
    added += [name for name in workspace_files() if name.startswith(".claude/")]
    changes.append(f"add {', '.join(added)}")
    if write:
        import shutil

        for name in SKELETON_ENTRIES:
            path = top / name
            if not path.exists() and not path.is_symlink():
                continue
            if in_git:
                _git(top, "rm", "-r", "-q", "--cached", "--ignore-unmatch", "--", name)
            shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()
        for entry in sorted(data.iterdir()):
            if entry.name == ".gitkeep":
                entry.unlink()
                continue
            if not (in_git and _git(top, "mv", "-k", f"data/{entry.name}", entry.name)) or entry.exists():
                if entry.exists():
                    entry.rename(top / entry.name)
        if data.exists() and not any(data.iterdir()):
            data.rmdir()
        init_workspace(top)
    return changes, [f"left alone (not from the skeleton): {name}" for name in kept]


# --- data schema 6: the job folder layout ------------------------------------------

# Keys schema 6 no longer keeps: the paths they held are fixed now.
DROPPED_KEYS = ("report", "cv_markdown", "interview_prep", "offer_review")
RENAMED_FILES = {
    "metadata.yml": "job.yml",
    "report.md": "analysis.md",
    "offer-review.md": "offer.md",
}
# A JD file kept as received, such as source.pdf or source.md. Other names that
# start with "source" (source-2026-08-12-variant.md) are extra copies.
SOURCE_FILE = re.compile(r"^source\.[A-Za-z0-9]+$")
MESSAGE_NAME = re.compile(
    r"linkedin|e-?mail|zalo|whatsapp|telegram|message|reply|recruiter|thread|follow-?up|decline|apply|application|thank|answer|chat",
    re.I,
)
OLD_TEMPLATE_README = "# My career workspace\n"
GITIGNORE_PREVIEW = "cv/preview/"


# "Nothing" in the brief, in the languages seen so far; anything else is kept.
EMPTY_VALUE = r"(none|nothing|no|n/a|na|-|—|–|không|không có|chưa có|keine|aucun|ninguno|なし|无|없음)"


def _brief_fields(text: str) -> dict:
    """Next / Blocker from a CONTEXT.md, unless empty or a placeholder."""
    found = {}
    for key, field in (("Next", "next_step"), ("Blocker", "blocker")):
        m = re.search(rf"^- {key}:\s*([^\r\n]*)$", text, flags=re.M)
        value = m.group(1).strip() if m else ""
        if value and not re.fullmatch(EMPTY_VALUE, value.rstrip(".").strip(), flags=re.I) and not value.startswith("("):
            found[field] = value
    return found


def _set_key(text: str, key: str, value) -> str:
    line = f"{key}: {json.dumps(value, ensure_ascii=False)}"
    if re.search(rf"^{key}:", text, flags=re.M):
        return re.sub(rf"^{key}:[^\r\n]*$", lambda _m: line, text, count=1, flags=re.M)
    return text.rstrip("\n") + "\n" + line + "\n"


def job_yml(text: str, job_path: str, brief: dict) -> str:
    """metadata.yml (schema 5) -> job.yml (schema 6)."""
    lines = [l for l in text.split("\n") if not re.match(rf"^({'|'.join(DROPPED_KEYS)}):", l)]
    out = "\n".join(lines)
    out = re.sub(r"^# Job metadata, schema v\d+\.", "# Job data, schema 6.", out, count=1, flags=re.M)
    out = re.sub(r"^(# )Paths are relative to the data root\.", r"\1Paths are relative to the job folder.", out, count=1, flags=re.M)
    out = re.sub(r"^schema:[^\r\n]*$", "schema: 6", out, count=1, flags=re.M)
    prefix = f"{job_path}/"
    for key in ("cv_pdf", "cv_used"):
        m = re.search(rf'^{key}:\s*"([^"]+)"', out, flags=re.M)
        if m:
            value = m.group(1)
            value = value[len(prefix):] if value.startswith(prefix) else value
            value = re.sub(r"^artifacts/", "cv/", value)
            out = _set_key(out, key, value)
    for key in ("next_step", "blocker"):
        out = _set_key(out, key, brief.get(key))
    return out


def _link_map(job_dir: Path, moves: dict[str, str]) -> list[tuple[re.Pattern, str]]:
    """Old relative names -> new ones, for links inside the job's Markdown."""
    pairs = sorted(moves.items(), key=lambda kv: -len(kv[0]))
    return [(re.compile(r"(?<![\w/.-])" + re.escape(old) + r"(?![\w-])"), new) for old, new in pairs]


def migrate_status(data_root: Path, write: bool) -> list[str]:
    """Old status names in job.yml (new, watching, interviewing) -> the current
    ones (analyzed, following, interview). The decision lines and indexes
    follow on the next `career index`."""
    from lib.status import LEGACY_STATUS

    changes = []
    for path in sorted((data_root / "jobs").glob("*/*/job.yml")) + sorted((data_root / "jobs").glob("*/*/metadata.yml")):
        text = path.read_text(encoding="utf-8")
        m = re.search(r'^status:\s*"?([a-z]+)"?\s*(#.*)?$', text, flags=re.M)
        if not m or m.group(1) not in LEGACY_STATUS:
            continue
        new = LEGACY_STATUS[m.group(1)]
        changes.append(f"{path.relative_to(data_root).as_posix()}: status {m.group(1)} -> {new}")
        if write:
            path.write_text(text[: m.start()] + f'status: "{new}"' + text[m.end():], encoding="utf-8", newline="")
    return changes


def migrate_job_files(data_root: Path, write: bool) -> tuple[list[str], list[str]]:
    """Older file names in job folders (study-plan.md, interview-prep.md) ->
    study-guide.md and interview.md, with the links in the job's Markdown
    files. A folder that already has the new name is left for a person."""
    from lib.layout import OLD_JOB_FILES

    changes, notes = [], []
    for job_dir in sorted(p for p in (data_root / "jobs").glob("*/*") if p.is_dir()):
        moves = {}
        for old, new in OLD_JOB_FILES.items():
            if not (job_dir / old).is_file():
                continue
            rel = (job_dir / old).relative_to(data_root).as_posix()
            if (job_dir / new).exists():
                notes.append(f"{rel}: {new} exists too; merge them by hand")
                continue
            moves[old] = new
            changes.append(f"{rel} -> {new}")
        if not moves or not write:
            continue
        for old, new in moves.items():
            (job_dir / old).rename(job_dir / new)
        for md in job_dir.glob("*.md"):
            text = md.read_text(encoding="utf-8")
            updated = text
            for old, new in moves.items():
                updated = re.sub(rf"\]\(({re.escape(old)})(#[^)]*)?\)", lambda m, new=new: f"]({new}{m.group(2) or ''})", updated)
                updated = updated.replace(f"`{old}`", f"`{new}`")
            if updated != text:
                md.write_text(updated, encoding="utf-8", newline="")
    return changes, notes


def dedupe_links(text: str, target: str = "jd.md") -> str:
    """After the source files fold into jd.md, a line can link it twice
    ("[jd.md](jd.md) · [original](jd.md)"): keep the first link only."""
    link = r"\[[^\]]*\]\(" + re.escape(target) + r"\)"

    def fix(m: re.Match) -> str:
        line = m.group(0)
        first = re.search(link, line)
        if not first:
            return line
        head, tail = line[: first.end()], line[first.end():]
        return head + re.sub(r"\s*·\s*" + link, "", tail)

    text = re.sub(r"^.*$", fix, text, flags=re.M)
    code = "`" + re.escape(target) + "`"
    return re.sub(rf"{code}(?:\s*(?:/|,|·|\+|and|và)\s*{code})+", f"`{target}`", text)


def _looks_like_cv(name: str, owner: str) -> bool:
    """A CV kept under another name: "...-CV.md", "cv-v2.pdf", or a file named
    after the user like the CV file pattern ("MaiNguyen_Acme_Lead.pdf")."""
    stem = Path(name).stem
    return bool(re.search(r"(^|[^a-z])cv([^a-z]|$)", stem, flags=re.I)) or bool(owner and stem.startswith(owner))


def _job_moves(job_dir: Path, cv_names: set[str], owner: str = "") -> tuple[dict[str, str], list[str], list[str]]:
    """(old -> new relative path, files to delete, notes) for one job folder."""
    moves: dict[str, str] = {}
    delete: list[str] = []
    notes: list[str] = []
    for old, new in RENAMED_FILES.items():
        if (job_dir / old).exists() and not (job_dir / new).exists():
            moves[old] = new
    artifacts = job_dir / "artifacts"
    if artifacts.is_dir():
        for path in sorted(artifacts.rglob("*")):
            if path.is_dir():
                continue
            rel = path.relative_to(job_dir).as_posix()
            name = path.relative_to(artifacts).as_posix()
            if name.startswith("cv-preview/") or name.endswith("/.gitkeep") or name == ".gitkeep":
                delete.append(rel)
            elif name == "cv.md" or name in cv_names or (
                path.suffix.lower() in (".pdf", ".md") and _looks_like_cv(name, owner)
            ):
                moves[rel] = f"cv/{name}"
            elif path.suffix.lower() == ".md" and path.read_text(encoding="utf-8", errors="replace").startswith("---") and re.search(
                r"^header:", path.read_text(encoding="utf-8", errors="replace")[:2000], flags=re.M
            ):
                moves[rel] = f"cv/{name}"  # an older CV in the CV template format
            elif path.suffix.lower() in (".md", ".txt", ".eml") and MESSAGE_NAME.search(name):
                moves[rel] = f"messages/{name}"
            else:
                moves[rel] = f"files/{name}"
    has_jd = (job_dir / "jd.md").exists()
    for path in sorted(job_dir.iterdir()):
        if not path.is_file() or not path.name.startswith("source"):
            continue
        if SOURCE_FILE.match(path.name):
            if has_jd:
                delete.append(path.name)
            elif path.suffix.lower() in (".md", ".txt"):
                moves[path.name] = "jd.md"
                has_jd = True
            else:
                notes.append(f"{path.name}: no jd.md yet; extract the JD into jd.md, then delete it")
        elif path.suffix.lower() in (".md", ".txt"):
            delete.append(path.name)  # appended to jd.md first, see migrate_layout
        else:
            notes.append(f"{path.name}: extra copy of the posting; keep what matters in jd.md, then delete it")
    return moves, delete, notes


def migrate_layout(data_root: Path, write: bool) -> tuple[list[str], list[str]]:
    """Schema 5 -> 6. Returns (changes, notes for the user)."""
    changes: list[str] = []
    notes: list[str] = []
    jobs_dir = data_root / "jobs"
    profile = data_root / "profile" / "career-profile.md"
    pattern = ""
    if profile.exists():
        m = re.search(r'^cv_file_pattern:\s*"([^"<]*)', profile.read_text(encoding="utf-8"), flags=re.M)
        pattern = m.group(1) if m else ""
    # The user's part of the CV file name pattern: "MaiNguyen" in "MaiNguyen_<Company>_<Role>".
    owner = re.split(r"[_<-]", pattern)[0] if pattern else ""

    for company in sorted(p for p in jobs_dir.iterdir() if p.is_dir()) if jobs_dir.is_dir() else []:
        old, new = company / "company.md", company / "README.md"
        if old.exists() and not new.exists():
            changes.append(f"jobs/{company.name}/company.md -> README.md")
            if write:
                old.rename(new)
        for job_dir in sorted(p for p in company.iterdir() if p.is_dir()):
            meta = job_dir / "metadata.yml"
            if not meta.exists() and not (job_dir / "job.yml").exists():
                continue
            if not meta.exists():
                meta = job_dir / "job.yml"
            job_path = f"jobs/{company.name}/{job_dir.name}"
            meta_text = meta.read_text(encoding="utf-8")
            cv_names = {Path(v).name for v in re.findall(r'^cv_(?:pdf|used):\s*"([^"]+)"', meta_text, flags=re.M)}
            moves, delete, job_notes = _job_moves(job_dir, cv_names, owner)
            context = job_dir / "CONTEXT.md"
            brief = _brief_fields(context.read_text(encoding="utf-8")) if context.exists() else {}
            extras = [n for n in delete if n.startswith("source") and not SOURCE_FILE.match(n)]
            summary = []
            if moves:
                summary.append(", ".join(f"{a} -> {b}" for a, b in moves.items()))
            if context.exists():
                summary.append("CONTEXT.md -> notes.md (Agent brief)")
            if delete:
                previews = [d for d in delete if "/cv-preview/" in d]
                named = [d for d in delete if d not in previews and not d.endswith(".gitkeep")]
                summary.append("delete " + ", ".join([*named, *([f"artifacts/cv-preview/ ({len(previews)} files)"] if previews else [])]))
            if summary:
                changes.append(f"{job_path}: " + "; ".join(summary))
            notes.extend(f"{job_path}/{n}" for n in job_notes)
            if not write:
                continue

            # Extra copies of the posting go to the end of jd.md.
            for name in extras:
                text = (job_dir / name).read_text(encoding="utf-8").strip()
                jd = job_dir / "jd.md"
                if text and jd.exists() and text not in jd.read_text(encoding="utf-8"):
                    with jd.open("a", encoding="utf-8") as handle:
                        handle.write(f"\n\n## Another copy of the posting ({name})\n\n{text}\n")
            # The agent brief joins the notes.
            if context.exists():
                body = context.read_text(encoding="utf-8")
                body = re.sub(r"\A#[^\n]*\n+(>[^\n]*\n+)?", "", body).strip()
                notes_path = job_dir / "notes.md"
                existing = notes_path.read_text(encoding="utf-8").rstrip() if notes_path.exists() else "# Notes"
                body = re.sub(r"^## ", "### ", body, flags=re.M)
                notes_path.write_text(f"{existing}\n\n## Agent brief\n\n{body}\n", encoding="utf-8", newline="")
                context.unlink()
            for rel in moves:
                target = job_dir / moves[rel]
                target.parent.mkdir(parents=True, exist_ok=True)
                (job_dir / rel).rename(target)
            for rel in delete:
                (job_dir / rel).unlink(missing_ok=True)
            artifacts = job_dir / "artifacts"
            if artifacts.is_dir():
                for directory in sorted((p for p in artifacts.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)):
                    if not any(directory.iterdir()):
                        directory.rmdir()
                if not any(artifacts.iterdir()):
                    artifacts.rmdir()
            data_file = job_dir / "job.yml"
            converted = job_yml(data_file.read_text(encoding="utf-8"), job_path, brief) if "metadata.yml" in moves or brief else None
            if converted is not None:
                data_file.write_text(converted, encoding="utf-8", newline="")
            # Links inside the job's own Markdown follow the moves.
            link_moves = {**moves, "CONTEXT.md": "notes.md", "../company.md": "../README.md"}
            link_moves.update({n: "jd.md" for n in delete if n.startswith("source")})
            patterns = _link_map(job_dir, link_moves)
            for path in job_dir.rglob("*.md"):
                if path.parts[len(job_dir.parts)] in ("cv", "messages", "files"):
                    continue
                text = path.read_text(encoding="utf-8")
                updated = text
                for regex, new in patterns:
                    updated = regex.sub(new, updated)
                updated = updated.replace(f"{job_path}/", "")
                updated = re.sub(r"\b(jobs/[a-z0-9][a-z0-9-]*)/company\.md\b", r"\1/README.md", updated)
                updated = dedupe_links(updated)
                if updated != text:
                    path.write_text(updated, encoding="utf-8", newline="")

    # Workspace files.
    for name in ("INDEX.md", "index.json"):
        if (data_root / name).exists():
            changes.append(f"delete {name} (now jobs/README.md and jobs/index.json, rebuilt by career index)")
            if write:
                (data_root / name).unlink()
    readme = data_root / "README.md"
    if readme.exists() and readme.read_text(encoding="utf-8").startswith(OLD_TEMPLATE_README):
        changes.append("README.md: replace the old template with the generated overview")
        if write:
            readme.unlink()
    for path in (data_root / "jobs" / ".gitkeep", data_root / "reports" / ".gitkeep"):
        if path.exists():
            changes.append(f"delete {path.relative_to(data_root).as_posix()} (the folder gets a README)")
            if write:
                path.unlink()
    gitignore = data_root / ".gitignore"
    if gitignore.exists() and GITIGNORE_PREVIEW not in gitignore.read_text(encoding="utf-8"):
        changes.append(f".gitignore: ignore {GITIGNORE_PREVIEW} (CV page previews)")
        if write:
            with gitignore.open("a", encoding="utf-8") as handle:
                handle.write(f"\n# Page previews of exported CVs, rebuilt by `career export-cv`\n{GITIGNORE_PREVIEW}\n")
    # Mentions of moved files elsewhere in the data.
    renames = [
        (re.compile(r"(?<![\w/.-])INDEX\.md\b"), "jobs/README.md"),
        (re.compile(r"(?<![\w/.-])index\.json\b"), "jobs/index.json"),
        (re.compile(r"\b(jobs/[a-z0-9][a-z0-9-]*)/company\.md\b"), r"\1/README.md"),
        (re.compile(r"\b(jobs/[a-z0-9-]+/[0-9]{4}-[0-9]{2}-[a-z0-9-]+)/metadata\.yml\b"), r"\1/job.yml"),
        (re.compile(r"\b(jobs/[a-z0-9-]+/[0-9]{4}-[0-9]{2}-[a-z0-9-]+)/report\.md\b"), r"\1/analysis.md"),
        (re.compile(r"\b(jobs/[a-z0-9-]+/[0-9]{4}-[0-9]{2}-[a-z0-9-]+)/CONTEXT\.md\b"), r"\1/notes.md"),
        (re.compile(r"\b(jobs/[a-z0-9-]+/[0-9]{4}-[0-9]{2}-[a-z0-9-]+)/artifacts/cv\.md\b"), r"\1/cv/cv.md"),
    ]
    renames.append((re.compile(r"\b(jobs/[a-z0-9-]+/[0-9]{4}-[0-9]{2}-[a-z0-9-]+)/artifacts/(?!cv\.md)"), r"\1/cv/"))
    outside_jobs = [p for p in _walk(data_root) if p.suffix == ".md" and not p.relative_to(data_root).as_posix().startswith("jobs/")]
    for path in [*outside_jobs, *sorted(jobs_dir.glob("*/README.md"))]:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        updated = text
        for regex, new in renames:
            updated = regex.sub(new, updated)
        if updated != text:
            changes.append(f"{path.relative_to(data_root).as_posix()}: update paths to the new layout")
            if write:
                path.write_text(updated, encoding="utf-8", newline="")
    return changes, notes


def migrate_sync_workflow(data_root: Path, write: bool) -> tuple[list[str], list[str]]:
    """Adds or updates the career-sync workflow at the top of the workspace."""
    from init import SYNC_WORKFLOW, sync_workflow, sync_workflow_state

    found = find_workspace(data_root)
    if not found or not (found[0] / WORKSPACE_MARKER).is_file():
        return [], []
    path = found[0] / SYNC_WORKFLOW
    if path.exists():
        state = sync_workflow_state(path.read_text(encoding="utf-8"))
        if state == "current":
            return [], []
        if state == "edited":
            return [], [f"{SYNC_WORKFLOW}: you edited it, so it is kept; compare it with the plugin's templates/workspace/career-sync.yml"]
        change = f"{SYNC_WORKFLOW}: update to the current version"
    else:
        change = f"add {SYNC_WORKFLOW} (merges cloud agent branches into the default branch)"
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(sync_workflow(), encoding="utf-8", newline="")
    return [change], []


def migrate(data_root: Path, argv: list[str] | None = None) -> dict:
    argv = argv or []
    write = "--write" in argv
    changes: list[str] = []

    def rel(path: Path) -> str:
        return path.relative_to(data_root).as_posix()

    for path in _walk(data_root):
        if path.name != "metadata.yml" or not rel(path).startswith("jobs/"):
            continue
        text = path.read_text(encoding="utf-8")
        updated, notes = migrate_metadata(text)
        if notes:
            changes.append(f"{rel(path)}: {', '.join(notes)}")
            if write:
                path.write_text(updated, encoding="utf-8", newline="")

    profile = data_root / "profile" / "career-profile.md"
    if profile.exists():
        text = profile.read_text(encoding="utf-8")
        if not text.startswith("---"):
            fm = profile_front_matter(
                name=_option(argv, "name", "<Your Name>"),
                language=_option(argv, "language", "en"),
                timezone=_option(argv, "timezone", "+00:00"),
                currency=_option(argv, "currency", "USD"),
                location=_option(argv, "location", "<City, Country>"),
            )
            indented = re.sub(r"^", "    ", fm.rstrip(), flags=re.M)
            changes.append(f"profile/career-profile.md: add front matter\n{indented}")
            if write:
                profile.write_text(fm + text, encoding="utf-8", newline="")

    readme = data_root / "profile" / "work-history" / "README.md"
    if readme.exists():
        changes.append("profile/work-history/README.md -> profile/work-history/_index.md")
        if write:
            readme.rename(readme.with_name("_index.md"))

    company_changes, conflicts = migrate_companies(data_root, write)
    changes.extend(company_changes)
    layout_changes, layout_notes = migrate_layout(data_root, write)
    changes.extend(layout_changes)
    changes.extend(migrate_status(data_root, write))
    file_changes, file_notes = migrate_job_files(data_root, write)
    changes.extend(file_changes)
    layout_notes = layout_notes + file_notes
    workflow_changes, workflow_notes = migrate_sync_workflow(data_root, write)
    changes.extend(workflow_changes)
    layout_notes += workflow_notes

    # Walk again: --write may have renamed files. INDEX.md is generated, so its
    # links are fixed by build_index, not by hand.
    broken = []
    for path in _walk(data_root):
        if path.suffix != ".md" or rel(path) in ("INDEX.md", "jobs/README.md", "README.md"):
            continue
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r"\]\(([^)\s]+)\)", text):
            target = m.group(1).split("#")[0]
            if not target or re.match(r"[a-z]+:", target, flags=re.I):
                continue
            if not os.path.exists(os.path.join(path.parent, unquote(target))):
                broken.append(f"{rel(path)} -> {target}")
    # jd.md is never rewritten here: restoring the original posting is manual work.
    from lib import jd as jdparts
    from lib.jobs import load_jobs

    try:
        warnings = jdparts.summarize(jdparts.scan(data_root, load_jobs(data_root, allow_duplicates=True)))
    except (ValueError, OSError):
        warnings = []  # data the checks cannot read yet: the other steps report it
    return {"write": write, "changes": changes, "conflicts": conflicts, "broken": broken, "notes": layout_notes, "warnings": warnings}


if __name__ == "__main__":
    argv = sys.argv[1:]
    write = "--write" in argv
    try:
        found = find_workspace()
        instance_changes, instance_notes = migrate_instance(found[0], write) if found else ([], [])
        if instance_changes:
            print(f"{'Changed' if write else 'Would change'} (old instance -> workspace, {len(instance_changes)}):\n  " + "\n  ".join(instance_changes))
            if instance_notes:
                print("  " + "\n  ".join(instance_notes))
            if not write:
                print("\nRun again with --write to apply. Data checks run after the move.")
                sys.exit(0)
            print()
        elif instance_notes:
            print("\n".join(instance_notes))
            sys.exit(1)
        result = migrate(resolve_data_root(), argv)
    except (RuntimeError, OSError) as error:
        print(error, file=sys.stderr)
        sys.exit(1)
    changes, broken = result["changes"], result["broken"]
    if changes:
        print(f"{'Changed' if result['write'] else 'Would change'} ({len(changes)}):\n  " + "\n  ".join(changes))
    else:
        print("Nothing to migrate in the data.")
    if result["conflicts"]:
        print(f"\nConflicts, not changed ({len(result['conflicts'])}):\n  " + "\n  ".join(result["conflicts"]))
    if result["notes"]:
        print(f"\nNeeds a person ({len(result['notes'])}):\n  " + "\n  ".join(result["notes"]))
    if result.get("warnings"):
        print("\nJob descriptions, left as they are (not an error):\n  " + "\n  ".join(result["warnings"]))
    if broken:
        print(f"\nBroken links, not changed ({len(broken)}):\n  " + "\n  ".join(broken))
    if (instance_changes and write) or (not result["write"] and changes):
        print("\nNext: career index, then career save \"Upgrade to the plugin workspace\"" if write else "\nRun again with --write to apply, then: career index")
