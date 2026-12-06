"""Terminal output that matches the web dashboard: the same labels, colours,
score bands and DarkGold accent. Colour is used only on a terminal and never
when NO_COLOR is set or --plain is passed, so agents and pipes get plain text."""

from __future__ import annotations

import os
import re
import shutil
import sys
import unicodedata

# Same hues as scripts/ui/app.css (dark theme).
RGB = {
    "gold": (212, 167, 44),
    "darkgold": (184, 134, 11),
    "offer": (212, 167, 44),
    "interview": (167, 139, 250),
    "applied": (96, 165, 250),
    "following": (45, 212, 191),
    "analyzed": (156, 163, 175),
    "accepted": (74, 222, 128),
    "declined": (245, 158, 11),
    "rejected": (248, 113, 113),
    "skipped": (107, 114, 128),
    "unknown": (107, 114, 128),
    "warn": (248, 113, 113),
    "good": (74, 222, 128),
    "muted": (138, 143, 152),
    "dim": (75, 80, 88),
}


def score_color(value) -> str:
    """Same rule as the web bars: 80+ bright gold, 60-79 dark gold, below 60 grey."""
    return "gold" if value >= 80 else "darkgold" if value >= 60 else "analyzed"


class Style:
    def __init__(self, enabled: bool | None = None):
        if enabled is None:
            forced = os.environ.get("FORCE_COLOR", "") not in ("", "0") or os.environ.get("CLICOLOR_FORCE", "") not in ("", "0")
            enabled = forced or (sys.stdout.isatty() and not os.environ.get("NO_COLOR") and os.environ.get("TERM") != "dumb")
        self.on = enabled

    def c(self, text: str, color: str | None = None, bold: bool = False, dim: bool = False) -> str:
        if not self.on or not text:
            return text
        codes = []
        if bold:
            codes.append("1")
        if dim:
            codes.append("2")
        if color:
            r, g, b = RGB.get(color, RGB["muted"])
            codes.append(f"38;2;{r};{g};{b}")
        return f"\033[{';'.join(codes)}m{text}\033[0m" if codes else text

    def gold(self, text: str, bold: bool = True) -> str:
        return self.c(text, "gold", bold=bold)

    def muted(self, text: str) -> str:
        return self.c(text, "muted")

    def dot(self, color: str) -> str:
        return self.c("●", color)

    def label(self, name: str, color: str) -> str:
        return f"{self.dot(color)} {self.c(name, color, bold=True)}"

    def bar(self, value, width: int = 20) -> str:
        if not isinstance(value, (int, float)):
            return self.muted("  —" + " " + "╌" * width)
        filled = round(max(0, min(100, value)) / 100 * width)
        color = score_color(value)
        return f"{self.c(str(round(value)).rjust(3), bold=True)} {self.c('━' * filled, color)}{self.c(('━' if self.on else '╌') * (width - filled), 'dim')}"


def width() -> int:
    return max(60, min(120, shutil.get_terminal_size((100, 24)).columns))


ANSI = re.compile(r"\033\[[0-9;]*m")


def visible_len(text: str) -> int:
    plain = ANSI.sub("", text)
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 0 if unicodedata.combining(ch) else 1 for ch in plain)


def pad(text: str, size: int) -> str:
    return text + " " * max(0, size - visible_len(text))


def clip(text: str, size: int) -> str:
    text = str(text or "")
    if visible_len(text) <= size:
        return text
    out = ""
    for ch in text:
        if visible_len(out + ch) > size - 1:
            break
        out += ch
    return out + "…"


def rule(st: Style, title: str = "") -> str:
    w = width()
    if not title:
        return st.c("─" * w, "dim")
    return f"{st.gold(title)} {st.c('─' * max(2, w - visible_len(title) - 1), 'dim')}"


def inline(st: Style, text: str) -> str:
    """Markdown inline marks to terminal styles; links keep their label."""
    text = re.sub(r"<!--.*?-->", "", text)
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", lambda m: f"{st.c(m.group(1), 'applied')} {st.muted('(' + m.group(2) + ')')}", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: st.c(m.group(1), "applied"), text)
    text = re.sub(r"\*\*([^*]+)\*\*", lambda m: st.c(m.group(1), bold=True), text)
    text = re.sub(r"`([^`]+)`", lambda m: st.gold(m.group(1), bold=False), text)
    return text


def table(st: Style, rows: list[list[str]], max_width: int | None = None) -> list[str]:
    """Aligned columns; the widest column shrinks to fit the terminal."""
    if not rows:
        return []
    max_width = max_width or width()
    cells = [[inline(st, c) for c in r] for r in rows]
    cols = max(len(r) for r in cells)
    cells = [r + [""] * (cols - len(r)) for r in cells]
    widths = [max(visible_len(r[i]) for r in cells) for i in range(cols)]
    while sum(widths) + 2 * (cols - 1) > max_width and max(widths) > 12:
        widest = widths.index(max(widths))
        widths[widest] -= 1
    out = []
    for n, r in enumerate(cells):
        line = "  ".join(pad(clip(ANSI.sub("", c), widths[i]) if visible_len(c) > widths[i] else c, widths[i]) for i, c in enumerate(r))
        out.append(st.c(ANSI.sub("", line), "muted", bold=True) if n == 0 else line.rstrip())
        if n == 0:
            out.append(st.c("  ".join("─" * w for w in widths), "dim"))
    return out


def markdown(st: Style, text: str) -> list[str]:
    """Enough Markdown for the plugin's own files: headings, tables, lists,
    quotes and paragraphs."""
    text = re.sub(r"\A---\n.*?\n---\n?", "", text, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                out.append("    " + st.muted(lines[i]))
                i += 1
            i += 1
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)$", line)
        if heading:
            level, title = len(heading.group(1)), heading.group(2).strip()
            if out and out[-1] != "":
                out.append("")
            out.append(rule(st, title) if level <= 2 else st.c(title, bold=True))
            i += 1
            continue
        if "|" in line and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            rows = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                if not re.match(r"^\s*\|?\s*:?-{2,}", lines[i]):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            out.extend(table(st, rows))
            continue
        if line.startswith(">"):
            out.append(st.c("│ ", "gold", bold=False) + st.muted(ANSI.sub("", inline(st, line.lstrip("> ")))))
            i += 1
            continue
        item = re.match(r"^(\s*)([-*+]|\d+[.)])\s+(\[[ xX]\]\s+)?(.*)$", line)
        if item:
            indent = "  " * (len(item.group(1)) // 2)
            box = item.group(3)
            mark = st.gold("✓", bold=False) if box and box.strip()[1] in "xX" else st.muted("○") if box else st.muted("•")
            out.append(f"{indent}  {mark} {inline(st, item.group(4))}")
            i += 1
            continue
        if not line.strip():
            if out and out[-1] != "":
                out.append("")
            i += 1
            continue
        out.append(inline(st, line.strip()))
        i += 1
    while out and out[-1] == "":
        out.pop()
    return out


def md_bar(value, width: int = 10) -> str:
    """A score as text that reads well in any Markdown view: 82 ▰▰▰▰▰▰▰▰▱▱."""
    if not isinstance(value, (int, float)):
        return "—"
    filled = round(max(0, min(100, value)) / 100 * width)
    return f"**{round(value)}** {'▰' * filled}{'▱' * (width - filled)}"


def md_cell(value) -> str:
    return str(value if value not in (None, "") else "—").replace("|", "\\|").replace("\n", " ")
