"""Job status: the one list of status values and how each one shows.

`status` in job.yml is one of STATUSES. Each value has one label (the same
word, capitalised), one mark and one colour, used by every view: the generated
READMEs, `jobs/index.json`, the web dashboard, the terminal, chat replies and
the decision line of each job README. Older values (new, watching,
interviewing) are read as their new name and rewritten by `career migrate`."""

from __future__ import annotations

import re

# Label, colour name (web and terminal), meaning, in display order.
LABELS = [
    ("Offer", "offer", "Offer received"),
    ("Interview", "interview", "In the interview process"),
    ("Applied", "applied", "Application sent, waiting for a reply"),
    ("Following", "following", "Not applied yet, keeping an eye on it"),
    ("Analyzed", "analyzed", "Analyzed only, not applied yet"),
    ("Accepted", "accepted", "Offer accepted"),
    ("Declined", "declined", "You were invited and sent a refusal"),
    ("Rejected", "rejected", "The employer said no"),
    ("Skipped", "skipped", "You dropped it without refusing anyone, or the posting closed"),
]
# The status values, in the order of the flow (open first).
STATUSES = ["analyzed", "following", "applied", "interview", "offer", "accepted", "declined", "rejected", "skipped"]
OPEN_STATUSES = ["analyzed", "following", "applied", "interview", "offer"]
# Values used before 3.4; `career migrate --write` rewrites them.
LEGACY_STATUS = {"new": "analyzed", "watching": "following", "interviewing": "interview"}
STATUS_TO_LABEL = {status: status.capitalize() for status in STATUSES}
STATUS_TO_LABEL.update({old: STATUS_TO_LABEL[new] for old, new in LEGACY_STATUS.items()})
# One coloured mark per label, for Markdown (GitHub, chat replies).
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


# --- the lifecycle of a job ---------------------------------------------------------
#
#   Analyzed ─ Applied ─ Interview ─ Offer ─ Accepted
#   (Following)  │          │          │
#       ╰─ Declined · Rejected · Skipped (branch off the furthest stage reached)
#
# The main path has five stages; only `accepted` walks all of them. A job
# that ends any other way (`declined`: the user was invited and has sent a
# refusal, `rejected`: the employer said no, `skipped`: the user dropped it
# without refusing anyone, or the posting closed) branches off at the furthest
# stage it really reached, which can be the first one: a job declined after
# the analysis never shows Applied. Only the user's action sets these, never a
# score or a recommendation. Full definition: references/conventions.md. `status_history` in
# job.yml says how far it got; older jobs without it are inferred from the
# files they reached (interview.md, offer.md, a CV sent).

STAGES = [("analyzed", "Analyzed"), ("applied", "Applied"), ("interview", "Interview"), ("offer", "Offer"), ("accepted", "Accepted")]
STAGE_OF = {"analyzed": 0, "following": 0, "applied": 1, "interview": 2, "offer": 3, "accepted": 4}
CLOSED = ("declined", "rejected", "skipped")


def history_of(job: dict) -> list[tuple[str, str]]:
    """`status_history` as (date, status) pairs, oldest first."""
    out = []
    for item in job.get("status_history") or []:
        date, _, status = str(item).partition("|")
        status = normalize(status.strip().split()[0].lower()) if status.strip() else ""
        if status in STAGE_OF or status in CLOSED:
            out.append((date.strip()[:10], status))
    return sorted(out)


def reached_stage(job: dict, has: set[str] | frozenset = frozenset()) -> int:
    """The furthest stage (index in STAGES) a job really got to. `has` names
    the job files that exist (interview.md, offer.md), for jobs without a
    history. A closed job never counts Accepted."""
    status = normalize(job.get("status"))
    if status in STAGE_OF:
        return STAGE_OF[status]
    stages = [STAGE_OF[s] for _, s in history_of(job) if s in STAGE_OF]
    if stages:
        return min(max(stages), 3)
    # No history (older jobs): only firm evidence. An offer file means an
    # offer; a CV sent or a rejection means an application. interview.md is
    # not evidence (the JD pipeline writes it for every job as preparation),
    # and notes are not read: they mention rounds the user never reached.
    if "offer.md" in has:
        return 3
    if status == "rejected" or job.get("cv_used"):
        return 1
    return 0


def lifecycle(job: dict, has: set[str] | frozenset = frozenset()) -> dict:
    """The stepper of a job: five main stages, each `done`, `current`, `todo`
    or `off` (not reached because the job closed), and `end`, the closing
    status (`declined`, `rejected`, `skipped`) that branches off after the
    stage index `after`."""
    status = normalize(job.get("status"))
    reached = reached_stage(job, has)
    closed = status in CLOSED
    dates: dict[int, str] = {}
    end_date = None
    for date, s in history_of(job):
        if s in STAGE_OF:
            dates.setdefault(STAGE_OF[s], date)
        elif s == status:
            end_date = date
    # Older jobs: the analysis date, unless it was written after a later stage
    # (a job analysed again after applying would show dates out of order).
    parsed = str(job.get("parsed_at") or "")[:10]
    if 0 not in dates and parsed and all(parsed <= d for d in dates.values()):
        dates[0] = parsed
    steps = []
    for i, (key, name) in enumerate(STAGES):
        if i == 0 and status == "following":
            key, name = "following", "Following"
        if closed:
            state = "done" if i <= reached else "off"
        elif status == "accepted":
            state = "done"
        else:
            state = "done" if i < reached else "current" if i == reached else "todo"
        steps.append({"key": key, "label": name, "state": state, "date": dates.get(i) if state != "off" else None})
    end = None
    if closed:
        end_date = end_date or str(job.get("status_changed_at") or "")[:10] or None
        end = {"key": status, "label": STATUS_TO_LABEL[status], "after": reached, "date": end_date}
    return {"steps": steps, "end": end, "reached": reached}


def lifecycle_text(job: dict, has: set[str] | frozenset = frozenset(), mark=None) -> str:
    """One line for Markdown and plain text. An open or accepted job shows the
    main path (`✓ Analyzed → ✓ Applied → ● Interview → ○ Offer → ○ Accepted`);
    a closed one shows only the path it took (`✓ Analyzed → ✕ Declined`)."""
    flow = lifecycle(job, has)
    marks = {"done": "✓", "current": "●", "todo": "○", "end": "✕"}
    parts = []
    for step in flow["steps"]:
        if step["state"] == "off":
            continue
        text = f"{marks[step['state']]} {step['label']}"
        parts.append(mark(text, step["state"], step["key"]) if mark else text)
    end = flow["end"]
    if end:
        label = f"✕ {end['label']}"
        parts.append(mark(label, "end", end["key"]) if mark else label)
    return " → ".join(parts)


def normalize(status) -> str | None:
    """The current name of a status value (older names mapped)."""
    return LEGACY_STATUS.get(status, status)


def label_of(status) -> str | None:
    return STATUS_TO_LABEL.get(status)


def shown(status) -> str:
    """`🔵 Applied`: the label with its mark."""
    name = label_of(status) or "Unknown"
    return f"{EMOJI[name]} {name}"


def band(score) -> str | None:
    if not isinstance(score, (int, float)):
        return None
    return next(name for floor, name in BANDS if score >= floor)


# --- the decision line of a job README -------------------------------------------
#
#   **Apply** · Match **82**/100 (Strong) · Career **88**/100 (Strong) · Status **🔵 Applied** · <note>
#
# Numbers, recommendation and status come from job.yml; <note> is free text
# kept from the line (why it closed, when, what is pending).

DECISION_LINE = re.compile(r"^(\*\*[^*\n]+\*\*\s*·[^\n]*\bMatch\b[^\n]*|[^\n#>|]*\bStatus \*\*[^\n]*)$", re.M)
_KNOWN_PART = re.compile(
    r"^(\*\*[^*]+\*\*|Match\b.*|Career\b.*|Status\b.*|Trạng thái\b.*|Role mix\b.*)$", re.I
)


def decision_line(job: dict, note: str = "", recommendation: str | None = None) -> str:
    parts = []
    rec = job.get("recommendation") or recommendation
    if rec:
        parts.append(f"**{rec}**")
    for name, key in (("Match", "match_score"), ("Career", "career_score")):
        value = job.get(key)
        if isinstance(value, (int, float)):
            parts.append(f"{name} **{value:g}**/100 ({band(value)})")
    parts.append(f"Status **{shown(job.get('status'))}**")
    if note:
        parts.append(note)
    return " · ".join(parts)


def sync_decision_line(text: str, job: dict) -> str | None:
    """README text with its decision line rebuilt from job.yml, or None when
    there is no decision line or it is already current."""
    m = DECISION_LINE.search(text)
    if not m:
        return None
    old = m.group(0).strip()
    pieces = [p.strip() for p in old.split(" · ") if p.strip()]
    # Older jobs may have the recommendation only in the README: keep it.
    first = re.fullmatch(r"\*\*([^*]+)\*\*", pieces[0]) if pieces else None
    note = " · ".join(p for p in pieces if not _KNOWN_PART.match(p))
    new = decision_line(job, note, first.group(1) if first else None)
    if new == old:
        return None
    return text[: m.start()] + new + text[m.end():]
