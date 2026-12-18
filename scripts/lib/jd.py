"""The two parts of `jd.md`, read by `career format`, the checks and the views.

  ## Job at a glance               written by the agent: facts from the JD and job.yml
  ## Original job description      the posting, word for word
  > **Source:** <url or file> · received as <type> on YYYY-MM-DD
  <!-- jd:original:start -->
  ...the employer's text...
  <!-- jd:original:end -->

Another copy of the same job (the careers page next to LinkedIn) is one more
`### <label>` heading, source line and marker pair after the first.

Files written before the markers existed (older workspaces) have no such
block: every function here reads them as they are and reports them as `legacy`,
which is a soft warning, never an error.
"""

from __future__ import annotations

import re

START = "<!-- jd:original:start -->"
END = "<!-- jd:original:end -->"
GLANCE_HEADING = "Job at a glance"
ORIGINAL_HEADING = "Original job description"
MIN_WORDS = 40  # a posting shorter than this is a stub: cut, or not the whole JD

_BLOCK = re.compile(re.escape(START) + r"(.*?)" + re.escape(END), re.S)
_ORIGINAL_H2 = re.compile(r"^##\s+" + re.escape(ORIGINAL_HEADING) + r"\s*$", re.M | re.I)
_GLANCE_H2 = re.compile(r"^##\s+" + re.escape(GLANCE_HEADING) + r"\s*$", re.M | re.I)
_SOURCE = re.compile(r"^>\s*\*\*Source:\*\*\s*(.*)$", re.M)
_JOB_ID_LINE = re.compile(r"^> \*\*Job ID:\*\*.*\n?", re.M)


def has_marker(text: str) -> bool:
    return START in text or END in text


def words(text: str) -> int:
    return len(re.findall(r"\w+", text))


def parse(text: str) -> dict:
    """The parts of a jd.md.

    head      title line and Job ID line (as written), "" when absent
    above     everything above the original block's heading, head included
    glance    the text of "Job at a glance", without its heading
    original  the first original block's text, "" when there is none
    blocks    every original block: {"label", "source", "text"}
    tail      everything from the "Original job description" heading on, as
              written; `career format` writes it back untouched
    kind      "marked" (has a jd:original block) or "legacy"
    """
    text = text.replace("\r\n", "\n")
    spans = list(_BLOCK.finditer(text))
    if not spans:
        return {"head": "", "above": "", "glance": "", "original": "", "blocks": [], "tail": "", "kind": "legacy", "body": text}
    heading = _ORIGINAL_H2.search(text)
    cut = heading.start() if heading and heading.start() < spans[0].start() else spans[0].start()
    before, tail = text[:cut], text[cut:]
    lines = before.split("\n")
    head: list[str] = []
    while lines and (not lines[0].strip() or lines[0].startswith("# ") or lines[0].startswith("> **Job ID:**")):
        head.append(lines.pop(0))
    glance = "\n".join(lines)
    m = _GLANCE_H2.search(glance)
    if m:
        glance = glance[m.end():]
    blocks = []
    previous = cut
    for span in spans:
        context = text[previous:span.start()]
        label = next((l.lstrip("# ").strip() for l in reversed(context.split("\n")) if l.startswith("###")), "")
        source = _SOURCE.search(context)
        blocks.append({"label": label, "source": source.group(1).strip() if source else "", "text": span.group(1).strip("\n")})
        previous = span.end()
    return {
        "head": "\n".join(head).strip("\n"),
        "above": before,
        "glance": glance.strip("\n"),
        "original": blocks[0]["text"],
        "blocks": blocks,
        "tail": tail.rstrip("\n") + "\n",
        "kind": "marked",
        "body": text,
    }


def original_text(text: str) -> str:
    """The posting word for word, or the whole file for a legacy jd.md."""
    parts = parse(text)
    return parts["original"] if parts["kind"] == "marked" else _JOB_ID_LINE.sub("", text)


def _overview_words(glance: str) -> int:
    return words("\n".join(l for l in glance.split("\n") if not l.lstrip().startswith("|") and not l.lstrip().startswith("#")))


def problems(text: str) -> list[tuple[str, str]]:
    """(kind, message) for a jd.md; empty when it is in the new format and fine.

    legacy  no jd:original block: written before the markers existed
    broken  markers that do not pair up
    empty   a block holds no words
    short   a block has fewer than MIN_WORDS words, or the first has fewer than
            the overview above it
    """
    text = text.replace("\r\n", "\n")
    starts, ends = text.count(START), text.count(END)
    if not starts and not ends:
        return [("legacy", "no jd:original block (the original posting is not marked)")]
    spans = list(_BLOCK.finditer(text))
    if starts != ends or len(spans) != starts:
        return [("broken", f"jd:original markers do not pair up ({starts} start, {ends} end)")]
    parts = parse(text)
    found = []
    for i, block in enumerate(parts["blocks"]):
        name = "the original posting" if not i else f"the copy {block['label']!r}" if block["label"] else f"copy {i + 1}"
        count = words(block["text"])
        if not count:
            found.append(("empty", f"the jd:original block of {name} is empty"))
        elif count < MIN_WORDS:
            found.append(("short", f"{name} has only {count} words: say in Job at a glance that it was cut, or paste the whole JD"))
        elif not i and count < _overview_words(parts["glance"]):
            found.append(("short", "the original posting is shorter than the overview written above it"))
    return found


def summarize(found: dict[str, list[tuple[str, str]]], limit: int = 5) -> list[str]:
    """Status lines from {job id: problems}: one line per kind, with a few IDs."""
    names = {
        "legacy": "jd.md without a jd:original block (older format, still read)",
        "broken": "jd.md with jd:original markers that do not pair up",
        "empty": "jd.md with an empty jd:original block",
        "short": "jd.md whose original posting looks cut or too short",
    }
    lines = []
    for kind, label in names.items():
        ids = sorted(job for job, items in found.items() if any(k == kind for k, _ in items))
        if ids:
            more = f", +{len(ids) - limit} more" if len(ids) > limit else ""
            lines.append(f"{len(ids)} job(s) with {label}: {', '.join(ids[:limit])}{more}")
    return lines


def scan(data_root, jobs: list[dict]) -> dict[str, list[tuple[str, str]]]:
    """{job id: problems} for the jobs that have a jd.md with something to say."""
    found = {}
    for job in jobs:
        path = data_root / job["_path"] / "jd.md"
        if path.is_file():
            items = problems(path.read_text(encoding="utf-8"))
            if items:
                found[job["id"]] = items
    return found


def _plain_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->\n?", "", text, flags=re.S).strip("\n")


def view(text: str) -> dict:
    """What the web UI needs: the glance, every original block, the soft warnings.
    An older jd.md (kind "legacy") has neither part; the view shows its text as it is."""
    parts = parse(text)
    return {
        "kind": parts["kind"],
        "glance": _plain_comments(parts["glance"]) if parts["kind"] == "marked" else "",
        "blocks": parts["blocks"],
        "problems": [{"kind": k, "message": m} for k, m in problems(text)],
    }


def display(text: str) -> str:
    """The jd.md as one Markdown text with the two parts and their border clear
    (`career show <job> jd`). An older file is returned as it is."""
    shown = view(text)
    if shown["kind"] != "marked":
        return text
    out = [f"## {GLANCE_HEADING}", "", shown["glance"], "", "---", "", f"## {ORIGINAL_HEADING}", ""]
    for i, block in enumerate(shown["blocks"]):
        if i:
            out += ["", f"### Also on: {block['label']}" if block["label"] else "### Another copy", ""]
        if block["source"]:
            out += [f"> **Source:** {block['source']}", ""]
        out += [block["text"]]
    return "\n".join(out).strip("\n") + "\n"
