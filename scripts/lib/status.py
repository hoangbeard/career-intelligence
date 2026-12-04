"""Job status: the one place that says how each `status` value is shown.

`status` in job.yml keeps its values (new, analyzed, watching, applied,
interviewing, offer, accepted, declined, rejected, skipped). Every view (the
generated READMEs, `jobs/index.json`, the web dashboard, the terminal, chat
replies and the decision line of each job README) folds them into these
labels, with the same mark and colour everywhere."""

from __future__ import annotations

import re

# Label, colour name (web and terminal), meaning, in display order.
LABELS = [
    ("Offer", "offer", "Offer received"),
    ("Interview", "interview", "In the interview process"),
    ("Applied", "applied", "Application sent, waiting for a reply"),
    ("Following", "following", "Not applied yet, keeping an eye on it (status `watching`)"),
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
