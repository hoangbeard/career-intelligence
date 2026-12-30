#!/usr/bin/env python3
"""Give every job file the same layout.

  career format            show which files would change (dry run)
  career format --write    apply
  career format --check    exit 1 when a file needs it

It changes layout only: the title and Job ID line, section headings and their
order, list bullets. No sentence is removed or reworded; a file whose words
would be lost is left alone and reported.

  jd.md         with a jd:original block: only "Job at a glance" is tidied; the
                original posting (from its heading to the end of the file) is
                never touched. Older files, without the block:
                About the company · The role · Responsibilities · Requirements ·
                Nice to have · Benefits and pay · Process · Capture notes
  analysis.md   Requirement Match Matrix · Soft skills · CV positioning · Pay ·
                Career · Risks · Other evidence · Sources and assumptions
  notes.md      Private notes · Agent brief
  interview.md  Process (with Past rounds) · What you told them ·
                1. Common questions · 2. Role questions ·
                3. Questions to ask them · Other notes
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

from lib import jd as jdparts
from lib.jobs import load_jobs
from lib.paths import resolve_data_root

BULLET = re.compile(r"^(\s*)[•·●▪◦‣]\s*")
LIST_ITEM = re.compile(r"^\s*([-*+]|\d+[.)])\s+")
HEADING = re.compile(r"^(#{2,6})\s+(.*?)\s*#*\s*$")
NUMBER = re.compile(r"^\d+[a-z]?[.)]?\s+(?=\S)")

JD_SECTIONS = ["About the company", "The role", "Responsibilities", "Requirements", "Nice to have", "Benefits and pay", "Process", "Capture notes"]
# First match wins.
JD_RULES = [
    ("Capture notes", r"role mix|who would succeed|ai sẽ|chân dung|liên quan|dedup|another copy|\bsource\b|source notes?|^nguồn|trích xuất|không có|thiếu|suy luận|raw text|nội dung gốc|biến thể|tín hiệu|vị trí đi kèm|^links|contact"),
    ("Nice to have", r"nice.to.have|preferred|bonus|ưu tiên|lợi thế|sets you apart"),
    ("Process", r"interview|process$|how to apply|to apply|quy trình|background check"),
    ("Benefits and pay", r"benefit|compensation|\bpay\b|lương|phúc lợi|đãi ngộ|why you|why join|what.s on offer|^offer$"),
    ("Requirements", r"requirement|qualification|must|skills|experience|competenc|what you need|what we need|what we.*looking|what you.*bring|who are we looking|who you are|yêu cầu|^required|certifications|education|abilities|capabilit|bắt buộc|trình độ|^kiến thức|kỹ năng|kinh nghiệm|tố chất"),
    ("Responsibilities", r"responsibilit|what you.*do|what will you do|duties|accountabilit|day.to.day|key activities|trách nhiệm|công việc chính|việc sẽ làm|^phạm vi"),
    ("About the company", r"^about(?! (the )?(role|job|position|engagement))|^company|mô tả khách|công ty|what .* does$"),
    ("The role", r"\brole\b|position|^job\b|about the (job|engagement)|opportunity|overview|mục đích|tóm tắt|vị trí|purpose|summary|^description|^mô tả|location|work mode"),
]
# Headings that only repeat the section name: dropped, the section name replaces them.
JD_GENERIC = {
    "about the company", "about company", "about us", "company", "the role", "about the role", "role", "position",
    "the position", "responsibilities", "key responsibilities", "job responsibilities", "what you will do",
    "what you'll do", "what you’ll do", "what will you do", "requirements", "job requirements", "nice to have",
    "nice-to-have", "benefits", "benefits and pay", "process", "interview process", "capture notes",
}
# A line on its own that names a section, in postings pasted without headings.
JD_PLAIN = JD_GENERIC | {
    "job purpose", "job description", "job summary", "role summary", "about the job", "what we need from you",
    "why you'll love working here", "why you’ll love working here", "what are we looking for", "what you need",
    "what we're looking for", "what we’re looking for", "qualifications", "preferred qualifications",
    "required qualifications", "yêu cầu", "trách nhiệm", "quyền lợi", "mô tả công việc", "who are we looking for", "what we are looking for", "general qualifications",
}

ANALYSIS_SECTIONS = ["Requirement Match Matrix", "Soft skills", "CV positioning", "Pay", "Career", "Risks", "Other evidence", "Sources and assumptions"]
ANALYSIS_RULES = [
    ("Sources and assumptions", r"sources|nguồn|dữ kiện"),
    ("Requirement Match Matrix", r"requirement match|technical requirements|gap analysis|bắt buộc|nice.to.have|mandatory|^job fit"),
    ("Soft skills", r"soft skills"),
    ("CV positioning", r"cv positioning|^cv từ|đề xuất cv"),
    ("Career", r"career|skill capital|resume value|exit opportunit|opportunity cost"),
    ("Pay", r"compensation|^pay\b|negotiation|^lương"),
    ("Risks", r"risk|trade-off|concerns"),
]
ANALYSIS_CONTAINERS = {"evidence", "decision card"}

INTERVIEW_SECTIONS = ["Process", "What you told them", "1. Common questions", "2. Role questions", "3. Questions to ask them", "Other notes"]
INTERVIEW_RULES = [
    ("3. Questions to ask them", r"questions to ask|câu hỏi.*(hỏi lại|hỏi lại|hỏi nhà tuyển|mình hỏi|hỏi \w)|hỏi lại"),
    ("Process", r"^process|quy trình|vòng hiện tại"),
    ("1. Common questions", r"common questions|phổ biến|behaviou?ral|câu hỏi hr|hiring manager thường"),
    ("2. Role questions", r"role questions|kiến thức chuyên môn|câu kỹ thuật|chuyên môn cốt lõi|study notes"),
]


def classify(title: str, rules: list[tuple[str, str]]) -> str | None:
    plain = NUMBER.sub("", title.replace("*", "")).strip().lower()
    for name, pattern in rules:
        if re.search(pattern, plain):
            return name
    return None


def tidy(lines: list[str]) -> list[str]:
    """Real list bullets, no blank lines between list items, one blank line elsewhere."""
    out: list[str] = []
    fenced = False
    for line in lines:
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        if not fenced:
            line = BULLET.sub(r"\1- ", line.rstrip())
        if not fenced and not line and out and not out[-1]:
            continue
        if not fenced and LIST_ITEM.match(line) and len(out) > 1 and not out[-1] and LIST_ITEM.match(out[-2]):
            out.pop()
        if not fenced and HEADING.match(line) and out and out[-1]:
            out.append("")
        out.append(line)
    while out and (not out[0] or out[0] == "---"):
        out.pop(0)
    while out and (not out[-1] or out[-1] == "---"):
        out.pop()
    return out


def split_head(text: str) -> tuple[list[str], list[str]]:
    """Front part (title and Job ID line) and the rest."""
    lines = text.replace("\r\n", "\n").split("\n")
    rest = [l for l in lines if not l.startswith("> **Job ID:**")]
    while rest and not rest[0].strip():
        rest.pop(0)
    title = []
    if rest and rest[0].startswith("# "):
        title = [rest.pop(0)]
    return title, rest


def blocks(lines: list[str], level: int = 2) -> tuple[list[str], list[tuple[str, list[str]]]]:
    """Text before the first heading of `level`, then (heading, body) pairs."""
    intro: list[str] = []
    out: list[tuple[str, list[str]]] = []
    fenced = False
    for line in lines:
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        m = None if fenced else HEADING.match(line)
        if m and len(m.group(1)) == level:
            out.append((m.group(2), []))
        elif out:
            out[-1][1].append(line)
        else:
            intro.append(line)
    return intro, out


def demote(lines: list[str]) -> list[str]:
    return [("#" + l) if HEADING.match(l) and not l.startswith("######") else l for l in lines]


def assemble(title: str, job_id: str, name: str, intro: list[str], sections: list[tuple[str, list[str]]]) -> str:
    out = [title, "", f"> **Job ID:** {job_id} · **Job Name:** `{name}`", ""]
    body = tidy(intro)
    if body:
        out += body + [""]
    for heading, lines in sections:
        lines = tidy(lines)
        if lines:
            out += [f"## {heading}", ""] + lines + [""]
    return "\n".join(out).rstrip() + "\n"


def collect(order: list[str], parts: dict[str, list[str]]) -> list[tuple[str, list[str]]]:
    return [(name, parts[name]) for name in order if name in parts]


def add(parts: dict, bucket: str, heading: str | None, body: list[str]) -> None:
    target = parts.setdefault(bucket, [])
    if target:
        target.append("")
    if heading:
        target += [f"### {heading}", ""]
    target += tidy(body)


def subheadings(lines: list[str]) -> list[str]:
    """A short line without punctuation that introduces a list is a heading."""
    out: list[str] = []
    for i, line in enumerate(lines):
        following = next((l for l in lines[i + 1 :] if l.strip()), "")
        before = next((l.strip() for l in reversed(out) if l.strip()), "")
        if (
            2 < len(line.strip()) <= 70
            and not line[:1].isspace()
            and not line.startswith(("#", ">", "|", "-", "*", "+", "```"))
            and not LIST_ITEM.match(line)
            and not BULLET.match(line)
            and not line.rstrip().endswith((".", ",", ";", "?", "!"))
            and (LIST_ITEM.match(following) or BULLET.match(following))
            and (not before or LIST_ITEM.match(before) or BULLET.match(before) or before.endswith((".", ":")) or before.startswith("#"))
        ):
            out.append(f"### {line.strip().rstrip(':').strip()}")
        else:
            out.append(line)
    return out


def format_jd(lines: list[str]) -> tuple[list[str], list[tuple[str, list[str]]], list[str]]:
    marked = []
    for line in lines:
        bare = line.strip().strip("*").rstrip(":").strip()
        if not HEADING.match(line) and not LIST_ITEM.match(line) and bare.lower() in JD_PLAIN:
            marked.append(f"## {bare}")
        else:
            marked.append(line)
    marked = subheadings(marked)
    # Sections may be written as ## or, when the file only has ###, as ###.
    level = 2 if any(re.match(r"^## ", l) for l in marked) else 3
    intro, found = blocks(marked, level)
    parts: dict[str, list[str]] = {}
    dropped: list[str] = []
    current = None
    for title, body in found:
        if title in JD_SECTIONS:  # already in the standard layout
            current = title
            add(parts, title, None, body)
            dropped.append(title)
            continue
        bucket = classify(title, JD_RULES)
        if bucket is None:
            bucket = current or "The role"
            add(parts, bucket, title, demote(body))
        else:
            current = bucket
            plain = NUMBER.sub("", title).strip().rstrip(":").lower()
            keep = None if plain in JD_GENERIC or plain == bucket.lower() else title
            if keep is None:
                dropped.append(title)
            add(parts, bucket, keep, demote(body) if keep else body)
    return intro, collect(JD_SECTIONS, parts), dropped


def format_analysis(lines: list[str]) -> tuple[list[str], list[tuple[str, list[str]]], list[str]]:
    intro, found = blocks(lines)
    flat: list[tuple[str, list[str]]] = []
    dropped: list[str] = []
    for title, body in found:
        if title.strip().lower() in ANALYSIS_CONTAINERS:
            before, inner = blocks(body, 3)
            if title.strip().lower() == "evidence":
                dropped.append(title)
                title = "Notes"
            if tidy(before):
                flat.append((title, before))
            elif title != "Notes":
                dropped.append(title)
            flat += [(t, [re.sub(r"^#(###)", r"\1", l) for l in b]) for t, b in inner]
        else:
            flat.append((title, body))
    parts: dict[str, list[str]] = {}
    for title, body in flat:
        name = NUMBER.sub("", title).strip()
        if name in ANALYSIS_SECTIONS:
            add(parts, name, None, body)
            dropped.append(title)
            continue
        bucket = classify(title, ANALYSIS_RULES) or "Other evidence"
        add(parts, bucket, name, demote(body))
    return intro, collect(ANALYSIS_SECTIONS, parts), dropped


def format_notes(lines: list[str]) -> tuple[list[str], list[tuple[str, list[str]]], list[str]]:
    intro, found = blocks(lines)
    parts: dict[str, list[str]] = {}
    dropped: list[str] = []
    if tidy(intro):
        add(parts, "Private notes", None, intro)
    for title, body in found:
        name = title.strip()
        if name in ("Private notes", "Agent brief"):
            add(parts, name, None, body)
            dropped.append(title)
        else:
            add(parts, "Private notes", name, demote(body))
    return [], collect(["Private notes", "Agent brief"], parts), dropped


def format_interview(lines: list[str]) -> tuple[list[str], list[tuple[str, list[str]]], list[str]]:
    intro, found = blocks(lines)
    parts: dict[str, list[str]] = {}
    dropped: list[str] = []
    for title, body in found:
        name = title.strip()
        if name in INTERVIEW_SECTIONS:
            add(parts, name, None, body)
            dropped.append(title)
            continue
        bucket = classify(title, INTERVIEW_RULES) or "Other notes"
        add(parts, bucket, NUMBER.sub("", name), demote(body))
    return intro, collect(INTERVIEW_SECTIONS, parts), dropped


FORMATS = {
    "jd.md": (format_jd, lambda job: f"# {job.get('role')} · {job.get('company')}"),
    "analysis.md": (format_analysis, lambda job: f"# Analysis: {job.get('company')} / {job.get('role')}"),
    "notes.md": (format_notes, lambda job: "# Notes"),
    "interview.md": (format_interview, lambda job: f"# Interview: {job.get('company')} / {job.get('role')}"),
}


def words(text: str) -> Counter:
    # Heading numbers ("3.", "3b.") are layout, not content.
    text = re.sub(r"^(#{1,6}\s+)\d+[a-z]?[.)]?\s+", r"\1", text, flags=re.M)
    return Counter(re.findall(r"\w+", text))


def format_marked_jd(text: str, job: dict) -> tuple[str, list[str]]:
    """A jd.md with a jd:original block: tidy the part above it, keep the rest byte for byte."""
    parts = jdparts.parse(text)
    above = [l for l in parts["above"].split("\n") if not l.startswith(("# ", "> **Job ID:**"))]
    body = tidy(above)
    if not any(l.strip().lower() == f"## {jdparts.GLANCE_HEADING}".lower() for l in body):
        body = [f"## {jdparts.GLANCE_HEADING}", ""] + body
    job_name = job["_path"].removeprefix("jobs/")
    head = [f"# {job.get('role')} · {job.get('company')}", "", f"> **Job ID:** {job['id']} · **Job Name:** `{job_name}`", ""]
    result = "\n".join(head + body).rstrip("\n") + "\n\n" + parts["tail"]
    allowed = words("\n".join(l for l in text.split("\n") if l.startswith(("# ", "> **Job ID:**"))))
    return result, sorted(words(text) - words(result) - allowed)


def format_text(name: str, text: str, job: dict) -> tuple[str, list[str]]:
    """The formatted file, and the words that would be lost (empty when safe)."""
    if name == "jd.md" and jdparts.parse(text)["kind"] == "marked":
        return format_marked_jd(text, job)
    formatter, title = FORMATS[name]
    old_title, rest = split_head(text)
    intro, sections, dropped = formatter(rest)
    job_name = job["_path"].removeprefix("jobs/")
    result = assemble(title(job), job["id"], job_name, intro, sections)
    allowed = words("\n".join(old_title + [f"## {d}" for d in dropped] + [l for l in text.split("\n") if l.startswith("> **Job ID:**")]))
    lost = words(text) - words(result) - allowed
    return result, sorted(lost)


def run(data_root: Path, write: bool) -> tuple[list[str], list[str]]:
    """(changed files, files left alone because words would be lost)."""
    changed: list[str] = []
    unsafe: list[str] = []
    for job in load_jobs(data_root):
        for name in FORMATS:
            path = data_root / job["_path"] / name
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            rel = f"{job['_path']}/{name}"
            if name == "jd.md" and jdparts.has_marker(text) and jdparts.parse(text)["kind"] != "marked":
                # A lone marker: the posting cannot be told from the rest, so leave the file as it is.
                unsafe.append(f"{rel}: jd:original markers do not pair up; fix them by hand, then format")
                continue
            result, lost = format_text(name, text, job)
            if result == text:
                continue
            if lost:
                unsafe.append(f"{rel}: would lose {', '.join(lost[:8])}")
                continue
            changed.append(rel)
            if write:
                path.write_text(result, encoding="utf-8", newline="")
    return changed, unsafe


def main(argv: list[str]) -> int:
    write = "--write" in argv
    changed, unsafe = run(resolve_data_root(), write)
    if changed:
        print(f"{'Formatted' if write else 'Would format'} ({len(changed)}):\n  " + "\n  ".join(changed))
    else:
        print("Every job file already has the standard layout.")
    if unsafe:
        print(f"\nLeft alone, fix by hand ({len(unsafe)}):\n  " + "\n  ".join(unsafe))
    if "--check" in argv:
        return 1 if changed or unsafe else 0
    if changed and not write:
        print("\nRun again with --write to apply.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (RuntimeError, ValueError, OSError) as error:
        print(f"format: {error}", file=sys.stderr)
        sys.exit(1)
