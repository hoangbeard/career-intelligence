"""Knowledge shared by every job, written once and referenced by the jobs.

- `<data>/knowledge/<id>.md`: one topic (SAST, incident response, ...). A job's
  study guide or interview file refers to it with a Markdown link.
- `<data>/profile/interview/common-answers.md`: the user's answer outlines to
  the common questions. A job's interview.md writes only the outlines that are
  specific to that job and links this file for the rest."""

from __future__ import annotations

import re
from pathlib import Path

from .flat_yaml import parse_front_matter
from .paths import PLUGIN_ROOT

KNOWLEDGE_DIR = "knowledge"
COMMON_ANSWERS = "profile/interview/common-answers.md"
USER_QUESTIONS = "profile/interview/common-questions.md"
DEFAULT_QUESTIONS = PLUGIN_ROOT / "references" / "interview-questions.md"

TOPIC_LINK = re.compile(r"\]\((?:\.\./)*knowledge/([a-z0-9][a-z0-9-]*)\.md(?:#[^)]*)?\)")
ANSWERS_LINK = re.compile(r"\]\((?:\.\./)*profile/interview/common-answers\.md\)")
BLOCK = re.compile(r"^###\s+([a-z0-9-]+)\s+·\s+(.*?)\s*$")
COMMON_HEADING = re.compile(r"^##\s+(?:\d+\.\s*)?Common questions\s*$", flags=re.I)


def topics(data_root: Path) -> dict[str, dict]:
    """Every topic of the library, by id (the file name)."""
    directory = data_root / KNOWLEDGE_DIR
    out: dict[str, dict] = {}
    if not directory.is_dir():
        return out
    for path in sorted(directory.glob("*.md")):
        if path.name == "README.md":
            continue
        text = path.read_text(encoding="utf-8")
        try:
            meta = parse_front_matter(text) or {}
        except ValueError:
            meta = {}
        h1 = re.search(r"^# (.+)$", text, flags=re.M)
        out[path.stem] = {
            "id": path.stem,
            "title": str(meta.get("title") or (h1.group(1) if h1 else path.stem)),
            "path": f"{KNOWLEDGE_DIR}/{path.name}",
            "text": text,
        }
    return out


def referenced_ids(*texts: str) -> list[str]:
    """Topic ids linked from the texts, in order of first mention."""
    seen: list[str] = []
    for text in texts:
        for topic_id in TOPIC_LINK.findall(text or ""):
            if topic_id not in seen and topic_id != "README":
                seen.append(topic_id)
    return seen


def referenced(data_root: Path, *texts: str) -> list[dict]:
    library = topics(data_root)
    return [library[i] for i in referenced_ids(*texts) if i in library]


def blocks(lines: list[str]) -> tuple[list[str], dict[str, tuple[str, str]]]:
    """Split a section into its intro lines and `### <id> · <Question>` blocks."""
    intro: list[str] = []
    out: dict[str, list] = {}
    current = None
    for line in lines:
        m = BLOCK.match(line)
        if m:
            current = m.group(1)
            out[current] = [m.group(2), []]
        elif current is None:
            intro.append(line)
        else:
            out[current][1].append(line)
    return intro, {k: (title, "\n".join(body).strip()) for k, (title, body) in out.items()}


def question_order(data_root: Path) -> list[str]:
    """Common question ids in order: the plugin's list with the user's changes."""
    order: dict[str, int] = {}
    for path in (DEFAULT_QUESTIONS, data_root / USER_QUESTIONS):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        removed = re.search(r"^remove:\s*\[(.*?)\]", text, flags=re.M)
        for name in (removed.group(1).split(",") if removed else []):
            order.pop(name.strip().strip("\"'"), None)
        current = None
        for line in text.split("\n"):
            m = BLOCK.match(line)
            if m:
                current = m.group(1)
                order.setdefault(current, 1000)
            number = re.match(r"^- order:\s*(\d+)", line)
            if number and current:
                order[current] = int(number.group(1))
    return sorted(order, key=order.get)


def compose_interview(data_root: Path, text: str) -> str:
    """The interview file as the views show it: where its common-questions
    section links the shared answers, those answers are filled in, and the
    job's own block replaces the shared one with the same id."""
    shared_file = data_root / COMMON_ANSWERS
    if not text or not shared_file.is_file():
        return text
    lines = text.split("\n")
    start = next((i for i, line in enumerate(lines) if COMMON_HEADING.match(line)), None)
    if start is None:
        return text
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    if not ANSWERS_LINK.search("\n".join(lines[start + 1 : end])):
        return text
    intro, own = blocks(lines[start + 1 : end])
    _, shared = blocks(shared_file.read_text(encoding="utf-8").split("\n"))
    order = question_order(data_root)
    order += [i for i in [*own, *shared] if i not in order]
    out = [lines[start], "", "\n".join(intro).strip(), ""]
    for question_id in order:
        if question_id in own:
            title, body = own[question_id]
            out += [f"### {title} · `{question_id}`", "", body, ""]
        elif question_id in shared:
            title, body = shared[question_id]
            out += [f"### {title} · `{question_id}`", "", "_Shared answer_", "", body, ""]
    return "\n".join([*lines[:start], *out, *lines[end:]])
