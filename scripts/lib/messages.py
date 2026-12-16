"""The messages of a job (`messages/*.md`) as one timeline, newest first.

A message file may start with a small front matter that describes it:

    ---
    date: 2026-12-01
    time: "17:25"
    direction: received      # sent | received | draft | note
    channel: email
    from: Jane Recruiter
    to: Jane Candidate
    contact: Jane Recruiter  # optional: whose conversation this is
    subject: Interview invitation
    ---

A conversation kept in one file has one heading per message:

    ## 2026-09-11 14:49 · sent · Jane Candidate → Jane Recruiter

"Sender → addressee" names both; the addressee may be left out.

Files without either (older ones) are read from their name and header lines.

Each message also gets the `contact` it was exchanged with, so a job several
people wrote about reads as one conversation per person."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from .flat_yaml import parse_front_matter

DIRECTIONS = ("sent", "received", "draft", "note")
CHANNELS = ("linkedin", "email", "zalo", "phone", "sms")
TURN = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2}|\?)(?:\s+~?(\d{1,2}:\d{2}))?\s+·\s+(sent|received|draft|note)\s+·\s+(.+?)\s*$")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
FRONT = re.compile(r"\A---\n[\s\S]*?\n---\n?")
ARROW = re.compile(r"\s*(?:→|->)\s*")
# Where a person's name ends and their title, employer or profile link begins.
NAME_END = re.compile(r"[(,;|]|\s[—–-]\s|https?://")
# Lower case only: "Anh" with a capital is a given name.
HONORIFIC = re.compile(r"^(?:anh|chị|chú|cô)\s+")
# "Jane (Jay) Doe": a nickname in the middle of a name.
MIDDLE_NICKNAME = re.compile(r"\s*\((\w+)\)(?=\s+[^\W\d_])")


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
            **{k: v for k, v in base.items() if k in ("channel", "subject", "to", "contact")},
            "date": "" if date == "?" else date,
            "time": time or "",
            "direction": direction,
            "from": sender,
        }
        out.append(_message(turn, "\n".join(lines[start + 1 : end]).strip()))
    out[0]["note"] = intro
    # A turn that names nobody belongs to the one person who wrote in this file.
    senders = {t["from"] for t in out if t["direction"] == "received"}
    writer = meta.get("from", "") if meta.get("direction") == "received" else ""
    if writer:
        out[0]["_writer"] = writer
        senders = senders or {writer}
    if len(senders) == 1:
        for turn in out:
            turn["_peer"] = next(iter(senders))
    return out


def _message(meta: dict, body: str) -> dict:
    direction = meta.get("direction", "note")
    time = str(meta.get("time", ""))
    sender, to = meta.get("from", ""), meta.get("to", "")
    arrow = ARROW.split(sender, maxsplit=1)
    if len(arrow) == 2:
        sender, to = arrow  # what this message says beats the file's front matter
    return {
        "date": str(meta.get("date", ""))[:10],
        "time": time.zfill(5) if time else "",
        "direction": direction if direction in DIRECTIONS else "note",
        "channel": meta.get("channel", ""),
        "from": sender,
        "to": to,
        "contact": meta.get("contact", ""),
        "subject": meta.get("subject", ""),
        "note": meta.get("note", ""),
        "body": body,
        "preview": _preview(body),
    }


def _words(text: str) -> frozenset[str]:
    """The words of a name in any script, without case. Accents on Latin letters
    are dropped, so "Đỗ" and "do" are one; marks in other scripts are part of
    the letter and stay."""
    out, latin = [], False
    for c in unicodedata.normalize("NFD", text.casefold().replace("đ", "d")):
        kind = unicodedata.category(c)[0]
        if kind == "M":
            if not latin:
                out.append(c)
            continue
        latin = c < "\u0250"  # where the Latin letters and their bases are
        out.append(c if kind in "LN" else " ")
    return frozenset("".join(out).split())


def _person(label: str) -> dict | None:
    """"Jane Doe (Jay), Talent Lead" as a name, the other names in
    brackets and the title. None when there is no name to read."""
    label = HONORIFIC.sub("", " ".join(str(label).split()))
    aliases = set()
    nickname = MIDDLE_NICKNAME.search(label)
    if nickname and not NAME_END.search(label[: nickname.start()]):
        aliases.add(_words(nickname.group(1)))
        label = label[: nickname.start()] + label[nickname.end() :]
    end = NAME_END.search(label)
    name = (label[: end.start()] if end else label).strip(" -—–·")
    if not _words(name):
        return None
    rest = MIDDLE_NICKNAME.sub("", label[len(name) :])
    inner = re.findall(r"\(([^()]*)\)", rest)
    outer = re.findall(r"\(([^()]*)\)", re.sub(r"\s*\([^()]*\)", "", rest))
    for group in inner + outer:
        first = re.split(r"[,;]", group)[0].strip()
        if first and len(first.split()) <= 5 and not re.search(r"[0-9@/]| - ", first):
            aliases.add(_words(first))
    # The title: what follows the name, without the name again, links, mail
    # addresses and phone numbers.
    parts = (x.strip(" -—–·") for x in re.split(r"[,;()]|\s[—–]\s", rest))
    role = ", ".join(x for x in parts if x and not re.search(r"https?:|@|\d{3}", x) and not _words(x) & _words(name))
    return {"name": name, "words": _words(name), "aliases": aliases, "role": role}


def _same(a: dict, b: dict) -> bool:
    """One name holds the other, or a nickname of one is in the other's name."""
    if a["words"] <= b["words"] or b["words"] <= a["words"]:
        return True
    return any(x <= b["words"] for x in a["aliases"]) or any(x <= a["words"] for x in b["aliases"])


def _people(labels: list[str]) -> list[dict]:
    """One entry per person, however their name was written."""
    found = [p for p in map(_person, labels) if p]
    people: list[dict] = []
    # Full names first, so a short one joins the person it can only mean.
    for person in sorted(found, key=lambda p: (-len(p["words"]), p["name"])):
        matches = [known for known in people if _same(known, person)]
        if len(matches) == 1:
            matches[0]["aliases"] |= person["aliases"]
            if len(person["role"]) > len(matches[0]["role"]):
                matches[0]["role"] = person["role"]
        else:
            people.append({**person, "aliases": set(person["aliases"])})
    return people


def _find(people: list[dict], label: str) -> dict | None:
    person = _person(label)
    if not person:
        return None
    exact = [p for p in people if p["words"] == person["words"]]
    matches = exact or [p for p in people if _same(p, person)]
    return matches[0] if len(matches) == 1 else None


def _named(message: dict) -> str:
    """Who a message says it was exchanged with, or ""."""
    if message["contact"]:
        return message["contact"]
    if message["direction"] == "received":
        return message["from"]
    return message["to"] or message.get("_peer", "")


def _from_file_name(people: list[dict], path: str) -> dict | None:
    """"linkedin-decline-sam-2026-01-07.md" is the conversation with Sam."""
    words = _words(path.rsplit("/", 1)[-1].rsplit(".", 1)[0])
    for matches in (
        [p for p in people if any(form <= words for form in (p["words"], *p["aliases"]))],
        [p for p in people if p["words"] & words],
    ):
        if len(matches) == 1:
            return matches[0]
    return None


def _assign(messages: list[dict], contact_person: str) -> list[dict]:
    """Sets each message's `contact` and returns the people of the job, the
    main contact (`contact_person` in job.yml) first, then by first message."""
    # contact_person may name more than one: "Sam; Jane Doe (...)".
    segments = [x for x in re.split(r";(?![^()]*\))", contact_person) if _person(x)]
    # The first is a person even before a message of theirs is saved.
    people = _people([_named(m) for m in messages] + [m.pop("_writer", "") for m in messages] + segments[:1])
    main = [p for p in (_find(people, x) for x in segments) if p]
    # contact_person is how you record them: its name and title win.
    for written in filter(None, map(_person, segments)):
        for person in main:
            if _same(written, person):
                person["aliases"] |= written["aliases"] | {person["words"]}
                person.update(name=written["name"], words=written["words"], role=written["role"] or person["role"])
                break
    for m in messages:
        person = _find(people, _named(m)) or _from_file_name(people, m["path"])
        if not person and len(people) == 1 and not _named(m):
            person = people[0]
        m["contact"] = person["name"] if person else ""
        m.pop("_peer", None)
    out = []
    for person in people:
        own = [m for m in messages if m["contact"] == person["name"]]
        # On one day, a message with a time says more about "first" than one without.
        dates = sorted(((m["date"], m["time"]) for m in own if m["date"]), key=lambda d: (d[0], d[1] or "99"))
        out.append({
            "name": person["name"],
            "role": person["role"],
            "main": any(person is p for p in main),
            "first": " ".join(dates[0]).strip() if dates else "",
            "last": " ".join(max(dates)).strip() if dates else "",
            "channels": sorted({m["channel"] for m in own if m["channel"]}),
        })
    return sorted(out, key=lambda c: (not c["main"], not c["first"], c["first"], c["name"]))


def conversations(data_root: Path, paths: list[str], contact_person: str = "") -> tuple[list[dict], list[dict]]:
    """Every message of the given files, newest first (undated ones last), and
    the people they were exchanged with."""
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
    people = _assign(out, contact_person)
    # A message copied into a thread and kept on its own is shown once, from the
    # thread. The same words sent to two people are two messages.
    out.sort(key=lambda m: ("thread" not in m["path"], m["path"], m["index"]))
    seen: dict = {}
    unique = []
    for m in out:
        key = (m["date"], m["direction"], " ".join(m["body"].split()))
        others = seen.setdefault(key, set())
        if not m["body"] or not others or (m["contact"] and "" not in others and m["contact"] not in others):
            others.add(m["contact"])
            unique.append(m)
    unique.sort(key=lambda m: (*m["_at"], m["path"], m["index"]), reverse=True)
    for person in people:
        person["count"] = sum(m["contact"] == person["name"] for m in unique)
    return [{k: v for k, v in m.items() if k != "_at"} for m in unique], people


def timeline(data_root: Path, paths: list[str]) -> list[dict]:
    """Every message of the given files, newest first."""
    return conversations(data_root, paths)[0]
