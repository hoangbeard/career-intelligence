"""The messages of a job (`messages/*.md`) as one timeline, newest first.

A message file may start with a small front matter that describes it:

    ---
    date: 2026-12-01
    time: "17:25"
    direction: received      # sent | received | draft | note
    channel: email
    from: Jane Recruiter
    subject: Interview invitation
    ---

A conversation kept in one file has one heading per message:

    ## 2026-09-11 14:49 · sent · Jane Candidate

Files without either (older ones) are read from their name and header lines."""

from __future__ import annotations

import re
from pathlib import Path

from .flat_yaml import parse_front_matter

DIRECTIONS = ("sent", "received", "draft", "note")
CHANNELS = ("linkedin", "email", "zalo", "phone", "sms")
TURN = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2}|\?)(?:\s+~?(\d{1,2}:\d{2}))?\s+·\s+(sent|received|draft|note)\s+·\s+(.+?)\s*$")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
FRONT = re.compile(r"\A---\n[\s\S]*?\n---\n?")


def _front(text: str, name: str) -> tuple[dict, str]:
    m = FRONT.match(text)
    if not m:
        return {}, text
    try:
        meta = parse_front_matter(text) or {}
    except ValueError:
        return {}, text
    return {k: str(v) for k, v in meta.items() if v not in (None, "")}, text[m.end():]


def _preview(body: str) -> str:
    """The first words that say something: not a greeting, heading or mail header."""
    lines = []
    for line in body.split("\n"):
        line = re.sub(r"^[#>*\-\s]+", "", line).replace("**", "").strip()
        if not line or re.match(r"^(From|To|Date|Subject|Attachment)\s*:", line):
            continue
        if not lines and len(line) < 40 and re.match(r"^(hi|hello|dear|chào|xin chào)\b", line, flags=re.I):
            continue
        lines.append(line)
        if sum(map(len, lines)) > 120:
            break
    text = " ".join(lines)
    return text if len(text) <= 120 else text[:119].rstrip() + "…"


def _guess(name: str, body: str) -> dict:
    stem = name.rsplit(".", 1)[0].lower()
    words = set(stem.split("-"))
    out: dict = {}
    found = DATE.search(stem)
    header = re.search(r"^Date:\s*(.*)$", body, flags=re.M)
    if header and DATE.search(header.group(1)):
        found = DATE.search(header.group(1))
        clock = re.search(r"\b(\d{1,2}:\d{2})\b", header.group(1))
        if clock:
            out["time"] = clock.group(1)
    if found:
        out["date"] = found.group(0)
    for channel in CHANNELS:
        if channel in words:
            out["channel"] = channel
            break
    for key, label in (("from", "From"), ("subject", "Subject")):
        m = re.search(rf"^{label}:\s*(.+)$", body, flags=re.M)
        if m:
            out[key] = re.sub(r"\s*<[^>]*>", "", m.group(1)).strip()
    if words & {"reject", "rejection", "received", "invite"}:
        out["direction"] = "received"
    elif words & {"reply", "decline", "followup", "apply", "application", "answer", "questions", "thank", "confirm"}:
        out["direction"] = "sent"
    else:
        out["direction"] = "note"
    return out


def parse(text: str, name: str) -> list[dict]:
    """The messages of one file, in file order."""
    text = text.replace("\r\n", "\n")
    meta, body = _front(text, name)
    base = {**_guess(name, body), **meta}
    lines = body.split("\n")
    starts = [i for i, line in enumerate(lines) if TURN.match(line)]
    if not starts:
        body = re.sub(r"\A\s*# .*\n", "", body).strip()
        return [_message(base, body)]
    intro = re.sub(r"\A\s*# .*\n?", "", "\n".join(lines[: starts[0]])).strip().strip("-").strip()
    out = []
    for n, start in enumerate(starts):
        date, time, direction, sender = TURN.match(lines[start]).groups()
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        turn = {
            **{k: v for k, v in base.items() if k in ("channel", "subject")},
            "date": "" if date == "?" else date,
            "time": time or "",
            "direction": direction,
            "from": sender,
        }
        out.append(_message(turn, "\n".join(lines[start + 1 : end]).strip()))
    out[0]["note"] = intro
    return out


def _message(meta: dict, body: str) -> dict:
    direction = meta.get("direction", "note")
    time = str(meta.get("time", ""))
    return {
        "date": str(meta.get("date", ""))[:10],
        "time": time.zfill(5) if time else "",
        "direction": direction if direction in DIRECTIONS else "note",
        "channel": meta.get("channel", ""),
        "from": meta.get("from", ""),
        "to": meta.get("to", ""),
        "subject": meta.get("subject", ""),
        "note": meta.get("note", ""),
        "body": body,
        "preview": _preview(body),
    }


def timeline(data_root: Path, paths: list[str]) -> list[dict]:
    """Every message of the given files, newest first; undated ones last."""
    out = []
    for rel in paths:
        if not rel.lower().endswith((".md", ".txt")):
            continue
        text = (data_root / rel).read_text(encoding="utf-8", errors="replace")
        clock = ("", "")
        for index, message in enumerate(parse(text, rel.rsplit("/", 1)[-1])):
            # A turn without a time sorts after the one before it in the same file.
            clock = (message["date"], message["time"] or (clock[1] if clock[0] == message["date"] else ""))
            out.append({**message, "path": rel, "index": index, "_at": clock})
    # A message copied into a thread and kept on its own is shown once, from the thread.
    out.sort(key=lambda m: ("thread" not in m["path"], m["path"], m["index"]))
    seen: set = set()
    unique = []
    for m in out:
        key = (m["date"], m["direction"], " ".join(m["body"].split()))
        if key not in seen or not m["body"]:
            seen.add(key)
            unique.append(m)
    unique.sort(key=lambda m: (*m["_at"], m["path"], m["index"]), reverse=True)
    return [{k: v for k, v in m.items() if k != "_at"} for m in unique]
