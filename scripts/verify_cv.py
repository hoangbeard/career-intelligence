#!/usr/bin/env python3
"""Checks a CV against the work history before anyone sends it.

  career verify-cv <job folder | cv.md> [--strict]

The work history (`<data>/profile/work-history/*.md`) is the only evidence
about the user. A CV may reword it, never add to it. This check finds what can
be checked by machine:

  errors (exit 1)
  - an employer with no work-history file
  - a job title that is not in that file's `titles`
  - dates outside the employer's `start`..`end` (or "Present" for a past job)
  - a number (count, percentage, money, multiplier) that appears nowhere in
    the work history or the career profile ("do not claim" sections and
    confidential notes do not count as evidence). "N+ years" is fine when the work
    history spans at least N years.
  - five or more words copied from a `Confidential:` line

  warnings (exit 0, or 1 with --strict)
  - a named standard or version ("ISO 27001", "SOC 2", "Python 3") found in
    neither the evidence nor the JD
  - a year (in education, certifications, courses) not found in the evidence
  - a number found in the evidence but counting something else nearby
    ("60 people" when the evidence says "~60 users"); below 20 this is an
    error, because small numbers turn up everywhere
  - an employer file that is not verified yet

It cannot judge wording: a claim without a number ("led the team") still needs
a human read. Lines inside HTML comments and the front matter are skipped.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from lib.flat_yaml import parse_front_matter
from lib.paths import resolve_data_root

LEGAL_WORDS = {
    "pte", "ltd", "limited", "jsc", "co", "inc", "llc", "gmbh", "corp", "corporation",
    "company", "plc", "sa", "ag", "bv", "the", "group", "vietnam", "viet", "nam",
}
EXPERIENCE_HEADING = re.compile(r"experience|employment|work history|career history|kinh nghi", re.I)
PRESENT = re.compile(r"^(present|now|current|today|nay|hiện tại|hien tai)$", re.I)
DATE_TOKEN = re.compile(r"(?:(\d{1,2})[/.](\d{4}))|(?:(\d{4})-(\d{2}))|(\d{4})|([A-Za-zÀ-ỹ ]+)")
DATE_LINE = re.compile(r"^\s*[:~]\s+(.+)$")
NUMBER = re.compile(r"(?<![\w.,/-])(\d+(?:[.,]\d+)*)(\s?(?:%|\+|x\b|k\b|K\b|M\b|B\b))?")
NAMED = re.compile(r"([A-Za-z][A-Za-z.&/-]*)\s+$")
# Words that, right before a number, make it part of a name rather than a count:
# all capitals (ISO, SOC, PCI, NIST), inner capitals (OAuth, IPv), or these.
NAME_WORDS = {"top", "python", "java", "node", "windows", "level", "tier", "version", "web", "layer", "gen", "phase", "android", "ios", "net", "php", "es"}
YEARS_AFTER = re.compile(r"^\s?\+?\s*(years?|yrs?|năm)\b", re.I)
STRIP = [
    re.compile(r"https?://\S+|www\.\S+"),
    re.compile(r"\S+@\S+"),
    re.compile(r"\+?\(?\d[\d\s().-]{7,}\d"),  # phone numbers
    re.compile(r"<[^>]+>"),  # HTML tags
]


@dataclass
class Finding:
    level: str  # "error" | "warning"
    line: int
    message: str


@dataclass
class Employer:
    path: Path
    company: str
    slug: str
    start: tuple[int, int] | None
    end: tuple[int, int] | None  # None = present
    titles: list[str]
    aliases: list[str]
    verified: bool
    confidential: list[str] = field(default_factory=list)


@dataclass
class Report:
    findings: list[Finding]
    employers: int = 0
    numbers: int = 0

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.level == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.level == "warning"]


# --- helpers ---------------------------------------------------------------


def fold(text: str) -> str:
    """Lowercase without accents, for loose comparisons."""
    text = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def name_words(name: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", fold(name)) if w not in LEGAL_WORDS}


def title_key(title: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", fold(title)))


def plain(line: str) -> str:
    for pattern in STRIP:
        line = pattern.sub(" ", line)
    return line.replace("**", "").replace("__", "").replace("`", "")


def parse_month(value: str | None) -> tuple[int, int] | None | str:
    """(year, month), None for present, or "?" when unreadable."""
    if value is None:
        return "?"
    value = str(value).strip().strip('"')
    if PRESENT.match(value):
        return None
    m = re.fullmatch(r"(\d{4})-(\d{1,2})", value) or re.fullmatch(r"(\d{4})", value)
    if m:
        return int(m.group(1)), int(m.group(2)) if m.lastindex == 2 else 1
    m = re.fullmatch(r"(\d{1,2})[/.](\d{4})", value)
    if m:
        return int(m.group(2)), int(m.group(1))
    return "?"


def cv_range(text: str) -> tuple[object, object] | None:
    """Start and end of a date line such as "08/2025 - 08/2026" or "2020 – Present"."""
    parts = [p.strip() for p in re.split(r"\s+-\s+|\s*[–—→]\s*|\s+to\s+", text.strip()) if p.strip()]
    if len(parts) != 2:
        return None
    start, end = parse_month(parts[0]), parse_month(parts[1])
    if start == "?" or end == "?":
        return None
    return start, end


def is_name_word(word: str) -> bool:
    return (len(word) >= 2 and word.isupper()) or bool(re.search(r"[a-z][A-Z]", word)) or word.lower() in NAME_WORDS


def number_corpus(corpus: str) -> str:
    """The evidence without dates, so "12" is not found in "2026-12"."""
    corpus = re.sub(r"\d{4}-\d{1,2}(?:-\d{1,2})?", " ", corpus)
    return re.sub(r"\d{1,2}/\d{4}", " ", corpus)


def number_in(corpus: str, token: str, unit: str | None = None, window: int = 60) -> bool:
    """The number appears in the evidence; with a unit ("engineers", "%"), the
    unit must appear near it too, so "6 engineers" is not backed by "6 files"."""
    variants = {token, token.replace(",", ""), token.replace(".", ""), token.replace(",", ".")}
    for v in filter(None, variants):
        for m in re.finditer(rf"(?<![\d]){re.escape(v)}(?![\d])", corpus):
            if unit is None:
                return True
            line_start = corpus.rfind("\n", 0, m.start()) + 1
            line_end = corpus.find("\n", m.end())
            line_end = len(corpus) if line_end < 0 else line_end
            near = corpus[max(line_start, m.start() - window): min(line_end, m.end() + window)]
            if unit == "%":
                if re.match(r"\s?(%|percent|phần trăm)", corpus[m.end():]):
                    return True
            elif any(stem in near for stem in unit.split("|")):
                return True
    return False


UNIT = re.compile(r"^\s?(?:%|\+|x|k|m)?\s*(?:[a-z-]+\s+){0,2}?([a-z]{3,})", re.I)
FILLER = {"and", "the", "for", "per", "of", "in", "to", "with", "more", "than", "over", "across", "about", "around", "plus"}


def unit_of(after: str, suffix: str | None) -> str | None:
    """Short stems of the words a number counts, "|"-joined:
    "6 senior engineers" -> "sen|eng" (the noun may follow an adjective)."""
    if suffix and suffix.strip() == "%":
        return "%"
    words = [w for w in re.findall(r"[a-z]+", fold(after[:40])) if w not in FILLER and len(w) >= 3][:2]
    return "|".join(w[:3] for w in words) or None


# --- evidence --------------------------------------------------------------


def load_employers(data_root: Path) -> list[Employer]:
    employers = []
    for path in sorted((data_root / "profile" / "work-history").glob("*.md")):
        if path.name.startswith("_"):
            continue
        text = path.read_text(encoding="utf-8")
        meta = parse_front_matter(text, str(path))
        start, end = parse_month(meta.get("start")), parse_month(meta.get("end"))
        titles = meta.get("titles") or []
        aliases = meta.get("aliases") or []
        employers.append(
            Employer(
                path=path,
                company=str(meta.get("company") or path.stem),
                slug=str(meta.get("slug") or path.stem),
                start=None if start in (None, "?") else start,
                end=None if end == "?" else end,
                titles=[str(t) for t in (titles if isinstance(titles, list) else [titles])],
                aliases=[str(a) for a in (aliases if isinstance(aliases, list) else [aliases])],
                verified=str(meta.get("verified")).lower() == "true",
                confidential=[
                    m.group(1)
                    for m in re.finditer(r"Confidential:\s*(.+)", text)
                ],
            )
        )
    return employers


NEGATIVE_SECTION = re.compile(r"not done|do not claim|don't claim|never claim|không claim|khong claim", re.I)


def without_negative_sections(text: str) -> str:
    """Drops sections that list what the user did NOT do: they are not evidence."""
    out, skip, level = [], False, 0
    for line in text.split("\n"):
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            if skip and len(m.group(1)) <= level:
                skip = False
            if not skip and NEGATIVE_SECTION.search(m.group(2)):
                skip, level = True, len(m.group(1))
        if not skip:
            out.append(line)
    return "\n".join(out)


def evidence_corpus(data_root: Path) -> str:
    """Text the CV may draw facts from: the work history and the career profile,
    without "do not claim" sections and confidential notes."""
    parts = []
    for path in sorted((data_root / "profile" / "work-history").glob("*.md")):
        parts.append(without_negative_sections(path.read_text(encoding="utf-8")))
    profile = data_root / "profile" / "career-profile.md"
    if profile.exists():
        parts.append(without_negative_sections(profile.read_text(encoding="utf-8")))
    text = "\n".join(parts)
    text = re.sub(r"Confidential:[^\n]*", " ", text)
    return fold(text)


def career_years(employers: list[Employer], today: date | None = None) -> int:
    today = today or date.today()
    starts = [e.start for e in employers if e.start]
    if not starts:
        return 0
    first = min(starts)
    ends = [e.end or (today.year, today.month) for e in employers]
    last = max(ends) if ends else (today.year, today.month)
    return ((last[0] - first[0]) * 12 + (last[1] - first[1])) // 12


def match_employer(name: str, employers: list[Employer]) -> Employer | None:
    """Company, slug or alias first (equal or one contains the other); then a
    name in parentheses on either side, which must match exactly."""
    words = name_words(name)
    if not words:
        return None
    for employer in employers:
        for candidate in (employer.company, employer.slug.replace("-", " "), *employer.aliases):
            cand = name_words(candidate)
            if cand and (cand <= words or words <= cand):
                return employer
    inner = [name_words(i) for i in re.findall(r"\(([^)]+)\)", name)]
    for employer in employers:
        outer = [name_words(i) for i in re.findall(r"\(([^)]+)\)", employer.company)]
        names = [name_words(employer.company), *outer]
        if any(i and (i == n) for i in inner for n in names) or any(o and o == words for o in outer):
            return employer
    return None


# --- the CV ----------------------------------------------------------------


def cv_lines(text: str) -> list[tuple[int, str]]:
    """(line number, text) of the body: no front matter, no HTML comments."""
    lines = text.split("\n")
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                start = i + 1
                break
    body = "\n".join(lines[start:])
    # Blank out comments but keep line numbers.
    body = re.sub(r"<!--[\s\S]*?-->", lambda m: "\n" * m.group(0).count("\n"), body)
    return [(start + i + 1, line) for i, line in enumerate(body.split("\n"))]


def split_heading(heading: str, employers: list[Employer]) -> tuple[str, str | None]:
    """ "### Company" or "### Title — Company" (either order): (company, title)."""
    parts = [p.strip() for p in re.split(r"\s+[—–|@]\s+|\s+-\s+|\s+at\s+", heading) if p.strip()]
    if len(parts) > 1:
        for i, part in enumerate(parts):
            if match_employer(part, employers):
                return part, " / ".join(parts[:i] + parts[i + 1 :])
    return heading, None


def experience_entries(lines: list[tuple[int, str]], employers: list[Employer] | None = None) -> list[dict]:
    entries: list[dict] = []
    in_experience = False
    current: dict | None = None
    for number, line in lines:
        stripped = line.strip()
        if stripped.startswith("## "):
            in_experience = bool(EXPERIENCE_HEADING.search(stripped))
            current = None
            continue
        if not in_experience:
            continue
        if stripped.startswith("### "):
            company, title = split_heading(plain(stripped[4:]).strip(), employers or [])
            current = {"company": company, "line": number, "title": (number, title) if title else None, "dates": None}
            entries.append(current)
            continue
        if current is None or not stripped:
            continue
        date_line = DATE_LINE.match(line)
        candidate = date_line.group(1) if date_line else plain(stripped).strip()
        if current["dates"] is None and (date_line or cv_range(candidate)):
            current["dates"] = (number, candidate)
        elif current["title"] is None and (stripped.startswith("**") or not stripped.startswith(("-", "*", ">", "+"))):
            current["title"] = (number, plain(stripped).strip())
    return entries


def check(cv_text: str, data_root: Path, jd_text: str = "", today: date | None = None) -> Report:
    employers = load_employers(data_root)
    corpus = evidence_corpus(data_root)
    numbers = number_corpus(corpus)
    jd = fold(jd_text)
    lines = cv_lines(cv_text)
    report = Report(findings=[])
    add = report.findings.append

    # Employers, titles, dates.
    entries = experience_entries(lines, employers)
    report.employers = len(entries)
    for entry in entries:
        employer = match_employer(entry["company"], employers)
        if not employer:
            add(Finding("error", entry["line"], f'employer "{entry["company"]}" has no file in profile/work-history/'))
            continue
        if not employer.verified:
            add(Finding("warning", entry["line"], f"{employer.path.name} is not verified yet (verified: false)"))
        if entry["title"]:
            number, title = entry["title"]
            known = {title_key(t) for t in employer.titles}
            parts = [p for p in re.split(r"\s*(?:/|→|->|,|;|\|)\s*", title) if p.strip()]
            unknown = [p for p in parts if title_key(p) not in known]
            if known and unknown and title_key(title) not in known:
                add(Finding("error", number, f'title "{title}" is not in {employer.path.name} titles {employer.titles}'))
        if entry["dates"]:
            number, raw = entry["dates"]
            span = cv_range(raw)
            if span is None:
                add(Finding("warning", number, f'could not read the dates "{raw.strip()}"'))
            else:
                start, end = span
                if employer.start and start and start < employer.start:
                    add(Finding("error", number, f"starts {start[1]:02d}/{start[0]} but {employer.path.name} starts {employer.start[1]:02d}/{employer.start[0]}"))
                if end is None and employer.end is not None:
                    add(Finding("error", number, f'says "Present" but {employer.path.name} ends {employer.end[1]:02d}/{employer.end[0]}'))
                elif end and employer.end and end > employer.end:
                    add(Finding("error", number, f"ends {end[1]:02d}/{end[0]} but {employer.path.name} ends {employer.end[1]:02d}/{employer.end[0]}"))

    # Numbers.
    years = career_years(employers, today)
    date_lines = {e["dates"][0] for e in entries if e["dates"]}
    for number, line in lines:
        stripped = line.strip()
        if number in date_lines or stripped.startswith("#") or not stripped:
            continue
        text = plain(line)
        for m in NUMBER.finditer(text):
            token = m.group(1)
            report.numbers += 1
            before, after = text[: m.start()], text[m.end(1):]
            quote = text[max(0, m.start() - 20): m.end() + 12].strip()
            named = NAMED.search(before)
            if named and any(is_name_word(w) for w in named.group(1).split("/") if w):
                phrases = [fold(f"{w} {token}") for w in [named.group(1), *named.group(1).split("/")] if w]
                if not any(p in corpus or p in jd for p in phrases):
                    add(Finding("warning", number, f'"{named.group(1)} {token}" is in neither the work history nor the JD'))
                continue
            if re.fullmatch(r"(19[5-9]\d|20\d\d)", token) and not m.group(2):
                if not number_in(corpus, token):
                    add(Finding("warning", number, f"year {token} is not in the work history: …{quote}…"))
                continue
            if YEARS_AFTER.match(after):
                # Tenure: at most the years the work history spans.
                value = float(token.replace(",", "."))
                if value > years:
                    add(Finding("error", number, f"{token}+ years, but the work history spans {years} years"))
                continue
            unit = unit_of(after, m.group(2))
            if number_in(numbers, token, unit):
                continue
            # A large number found elsewhere is most likely the same fact in
            # other words ("60 people" / "~60 users"); a small one ("6") turns
            # up everywhere, so it must sit next to what it counts.
            if unit and number_in(numbers, token) and float(token.replace(",", "")) >= 20:
                add(Finding("warning", number, f"{token} is in the work history, but not next to the same words: …{quote}…"))
                continue
            add(Finding("error", number, f"{token} is not in the work history: …{quote}…"))

    # Confidential text.
    cv_words = re.findall(r"[a-z0-9]+", fold(" ".join(plain(l) for _, l in lines)))
    cv_grams = {" ".join(cv_words[i : i + 5]) for i in range(len(cv_words) - 4)}
    for employer in employers:
        for note in employer.confidential:
            words = re.findall(r"[a-z0-9]+", fold(note))
            for i in range(len(words) - 4):
                gram = " ".join(words[i : i + 5])
                if gram in cv_grams:
                    add(Finding("error", 0, f'copies confidential text from {employer.path.name}: "{gram}…"'))
                    break
    report.findings.sort(key=lambda f: (f.level != "error", f.line))
    return report


def locate(target: Path) -> tuple[Path, str]:
    """The cv.md to check and the JD text next to it (if any)."""
    if target.is_dir():
        cv_path = target / "cv" / "cv.md"
        if not cv_path.exists() and (target / "artifacts" / "cv.md").exists():
            cv_path = target / "artifacts" / "cv.md"  # before `career migrate`
    else:
        cv_path = target
    jd_text = ""
    job_dir = cv_path.parent.parent if cv_path.parent.name in ("cv", "artifacts") else None
    if job_dir and (job_dir / "jd.md").exists():
        jd_text = (job_dir / "jd.md").read_text(encoding="utf-8")
    return cv_path, jd_text


def run(target: Path, strict: bool = False) -> tuple[int, list[str]]:
    cv_path, jd_text = locate(target)
    if not cv_path.exists():
        return 1, [f"verify-cv: {cv_path} not found"]
    data_root = resolve_data_root(start=cv_path.parent)
    report = check(cv_path.read_text(encoding="utf-8"), data_root, jd_text)
    out = [f"verify-cv: {cv_path}"]
    for f in report.findings:
        where = f"line {f.line}" if f.line else "cv"
        out.append(f"  {f.level:<7} {where}: {f.message}")
    out.append(
        f"  checked {report.employers} employer(s), {report.numbers} number(s): "
        f"{len(report.errors)} error(s), {len(report.warnings)} warning(s)"
    )
    if report.errors:
        out.append("  Fix the CV from the work history (or update the work history with the user), then run again.")
    failed = bool(report.errors) or (strict and bool(report.warnings))
    return (1 if failed else 0), out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print("Usage: career verify-cv <job folder | cv.md> [--strict]", file=sys.stderr)
        sys.exit(1)
    try:
        code, lines = run(Path(args[0]).resolve(), strict="--strict" in sys.argv)
    except (RuntimeError, ValueError, OSError) as error:
        print(f"verify-cv: {error}", file=sys.stderr)
        sys.exit(1)
    print("\n".join(lines))
    sys.exit(code)
