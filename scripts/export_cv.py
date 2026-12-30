#!/usr/bin/env python3
"""Exports a CV written in Markdown to PDF with the CV template, plus one PNG
preview per page.

  career export-cv <job folder | cv.md> [--template classic|photo]
                   [--role ROLE | --name FILE_NAME] [--force]
                   [--no-preview] [--no-verify]

For a job folder (or its cv/cv.md) the PDF goes to cv/<cv_file_pattern>.pdf,
page previews to cv/preview/ (not committed), and `cv_pdf` in job.yml points
to the PDF.

Templates: `classic` (no photo) is the default; `cv_template: photo` in the
profile changes it. The photo template puts profile/photo.jpg (or `photo:` in
the profile) beside the name. A template other than the default writes an
extra file with a suffix (`..._Photo.pdf`) and leaves `cv_pdf` alone. The default name leaves out text in
parentheses and anything after " - " in the company and role. A later export
keeps the name in `cv_pdf`. The file in `cv_used` (the CV already sent) is not
overwritten without --force.

--role shortens only the <Role> part: the name is built again from
cv_file_pattern with the company from job.yml and this value, and wins over the
name in `cv_pdf`. --name replaces the whole file name. Use one or the other.

A job CV is checked first with `career verify-cv`; errors (a claim the work
history does not support) stop the export. --no-verify skips the check, only
after the user has confirmed the claim.

For any other Markdown file the PDF is written next to it.

Needs the optional PDF tools: run `career setup-pdf` once per machine.

CV format: optional front matter with `name` and a `header` list of items
(`text`, optional `link`, optional `newLine: true`); `## ` starts a section;
a line with only `\\newpage` forces a page break. See templates/cv.md.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from lib.paths import tools_home  # noqa: E402


def venv_dirs() -> list[Path]:
    """The PDF environment from `career setup-pdf`, then a development .venv."""
    return [tools_home() / "pdf-venv", REPO_ROOT / ".venv"]

try:
    import yaml
    from markdown_it import MarkdownIt
    from mdit_py_plugins.deflist import deflist_plugin
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright
except ImportError:
    if __name__ != "__main__":
        raise
    # Use the virtual environment from `career setup-pdf` when it exists.
    for venv in venv_dirs():
        python = venv / "bin" / "python"
        if python.exists() and Path(sys.prefix).resolve() != venv.resolve():
            os.execv(str(python), [str(python), *sys.argv])
    print("export_cv: the PDF tools are not installed. Run once: career setup-pdf", file=sys.stderr)
    sys.exit(1)

import base64  # noqa: E402
import re  # noqa: E402
import unicodedata  # noqa: E402

from lib.flat_yaml import parse_flat_yaml, parse_front_matter  # noqa: E402
from lib.layout import JOB_FILE, job_file  # noqa: E402
from lib.paths import resolve_data_root  # noqa: E402

TEMPLATE_DIR = REPO_ROOT / "scripts" / "cv"

# The template's fixed settings (the "classic" style of the earlier CV builder).
STYLE = {
    "paper_width_mm": 210,  # A4
    "paper_height_mm": 297,
    "margin_top": 46,
    "margin_right": 44,
    "margin_bottom": 46,
    "margin_left": 44,
    "font_family": "Inter, Arial, sans-serif",
    "font_size": 12,
    "line_height": 1.45,
    "paragraph_spacing": 7,
    "theme_color": "#b7791f",
    "text_align": "justify",
}

ICONS = {
    "award": '<path d="m15.477 12.89 1.515 8.526a.5.5 0 0 1-.81.47l-3.58-2.687a1 1 0 0 0-1.197 0l-3.586 2.686a.5.5 0 0 1-.81-.47l1.514-8.526"/><circle cx="12" cy="8" r="6"/>',
    "briefcase": '<path d="M16 20V4a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/><rect width="20" height="14" x="2" y="6" rx="2"/>',
    "graduation": '<path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/>',
    "github": '<path d="M15 22v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 19 4.77 5.07 5.07 0 0 0 18.91 1S17.73.65 15 2.48a13.38 13.38 0 0 0-7 0C5.27.65 4.09 1 4.09 1A5.07 5.07 0 0 0 4 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 8 18.13V22"/><path d="M9 18c-4.51 2-5-2-7-2"/>',
    "languages": '<path d="m5 8 6 6"/><path d="m4 14 6-6 2-3"/><path d="M2 5h12"/><path d="M7 2h1"/><path d="m22 22-5-10-5 10"/><path d="M14 18h6"/>',
    "link": '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
    "linkedin": '<path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-4 0v7h-4v-7a6 6 0 0 1 6-6z"/><rect width="4" height="12" x="2" y="9"/><circle cx="4" cy="4" r="2"/>',
    "map-pin": '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"/><circle cx="12" cy="10" r="3"/>',
    "mail": '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
    "phone": '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6A19.79 19.79 0 0 1 2.12 4.18 2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.12.9.33 1.77.63 2.61a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.47-1.2a2 2 0 0 1 2.11-.45c.84.3 1.71.51 2.61.63A2 2 0 0 1 22 16.92z"/>',
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.68 0C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>',
    "sparkles": '<path d="M9.94 14.5 8.5 22l-1.44-7.5L0 13l7.06-1.5L8.5 4l1.44 7.5L17 13z"/><path d="M19 3v4"/><path d="M21 5h-4"/><path d="M18 17v2"/><path d="M19 18h-2"/>',
    "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
}


def svg_icon(name: str, class_name: str) -> str:
    return (
        f'<svg class="{class_name}" data-icon-name="{name}" width="1em" height="1em" '
        'xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f"{ICONS[name]}</svg>"
    )


def section_icon(title: str) -> str:
    t = title.lower()
    if "experience" in t:
        return "briefcase"
    if "education" in t:
        return "graduation"
    if "cert" in t:
        return "award"
    if "skill" in t or "competenc" in t:
        return "sparkles"
    if "summary" in t or "profile" in t:
        return "user"
    if "language" in t:
        return "languages"
    return "shield"


def contact_icon(item: dict) -> str:
    if item.get("icon") in ICONS:
        return item["icon"]
    text = item["text"].lower()
    link = (item.get("link") or "").lower()
    if link.startswith("mailto:") or "@" in text:
        return "mail"
    if link.startswith("tel:") or re.search(r"\+?\(?\d[\d\s().-]{6,}", item["text"]):
        return "phone"
    if "github.com" in link or "github" in text:
        return "github"
    if "linkedin.com" in link or "linkedin" in text:
        return "linkedin"
    if "language" in text:
        return "languages"
    # Text with no link that is not a phone or an address: the location line.
    return "link" if link else "map-pin"


def split_front_matter(markdown: str) -> tuple[dict, str]:
    m = re.match(r"^---[ \t]*\r?\n([\s\S]*?)\r?\n---[ \t]*(?:\r?\n|$)", markdown)
    if not m:
        return {}, markdown
    data = yaml.safe_load(m.group(1)) or {}
    return (data if isinstance(data, dict) else {}), markdown[m.end() :]


def header_items(data: dict) -> list[dict]:
    items = []
    for raw in data.get("header") or []:
        if isinstance(raw, dict) and isinstance(raw.get("text"), str):
            items.append(
                {
                    "text": raw["text"],
                    "link": raw["link"] if isinstance(raw.get("link"), str) else None,
                    "new_line": raw.get("newLine") is True,
                    "icon": raw.get("icon") if isinstance(raw.get("icon"), str) else None,
                }
            )
    return items


def render_header(data: dict, photo: str | None = None) -> str:
    name = f"<h1>{data['name']}</h1>" if isinstance(data.get("name"), str) else ""
    parts = []
    for index, item in enumerate(header_items(data)):
        text = re.sub(r"""<span\s+class=["']iconify["'][^>]*></span>\s*""", "", item["text"], flags=re.I)
        content = f'<a href="{item["link"]}" target="_blank" rel="noopener noreferrer">{text}</a>' if item["link"] else text
        line_break = '<span class="resume-header-break" aria-hidden="true"></span>' if item["new_line"] else ""
        kind = "resume-header-title" if index == 0 else "resume-header-contact"
        icon = "" if index == 0 else svg_icon(contact_icon(item), "resume-inline-icon")
        parts.append(f'{line_break}<span class="resume-header-item {kind}">{icon}{content}</span>')
    if not name and not parts:
        return ""
    main = f'<div class="resume-header-main">{name}<div class="resume-header-items">{"".join(parts)}</div></div>'
    if photo:
        return f'<header class="resume-header resume-header--photo"><img class="resume-photo" src="{photo}" alt="" />{main}</header>'
    return f'<header class="resume-header">{main}</header>'


def markdown_renderer() -> MarkdownIt:
    md = MarkdownIt("js-default", {"html": True, "linkify": True, "typographer": False}).use(deflist_plugin)

    def heading_open(self, tokens, idx, options, env):
        html = self.renderToken(tokens, idx, options, env)
        nxt = tokens[idx + 1] if idx + 1 < len(tokens) else None
        if tokens[idx].tag == "h2" and nxt is not None and nxt.type == "inline":
            html += svg_icon(section_icon(nxt.content), "resume-section-icon")
        return html

    md.add_render_rule("heading_open", heading_open)
    return md


def wrap_sections(html: str) -> str:
    out = []
    for part in re.split(r"(?=<h2\b)", html, flags=re.I):
        out.append(f'<section class="resume-section">{part}</section>' if re.match(r"<h2\b", part, flags=re.I) else part)
    return "".join(out)


def render_cv_html(markdown: str, photo: str | None = None) -> str:
    data, body = split_front_matter(markdown)
    body = re.sub(
        r"^[ \t]*\\newpage[ \t]*$",
        '<div class="resume-manual-page-break" data-page-break="true"></div>',
        body.lstrip(),
        flags=re.M,
    )
    return render_header(data, photo) + wrap_sections(markdown_renderer().render(body))


def template_css() -> str:
    css = (TEMPLATE_DIR / "resume.css").read_text(encoding="utf-8")

    def inline_font(m: re.Match) -> str:
        data = base64.b64encode((TEMPLATE_DIR / m.group(1)).read_bytes()).decode("ascii")
        return f'url("data:font/woff2;base64,{data}")'

    css = re.sub(r'url\("(fonts/[^"]+\.woff2)"\)', inline_font, css)
    return css.replace("var(--paper-width)", f"{STYLE['paper_width_mm']}mm").replace(
        "var(--paper-height)", f"{STYLE['paper_height_mm']}mm"
    )


def document_html(cv_html: str) -> str:
    s = STYLE
    page_style = (
        f"--resume-font-family: {s['font_family']}; --resume-font-size: {s['font_size']}px; "
        f"--resume-line-height: {s['line_height']}; --resume-paragraph-spacing: {s['paragraph_spacing']}px; "
        f"--resume-theme-color: {s['theme_color']}; --resume-text-align: {s['text_align']}; "
        f"width: {s['paper_width_mm']}mm; min-height: {s['paper_height_mm']}mm; "
        f"padding: {s['margin_top']}px {s['margin_right']}px {s['margin_bottom']}px {s['margin_left']}px;"
    )
    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8" />\n'
        f"<style>\n{template_css()}\n</style>\n</head>\n<body>\n"
        f'<div class="resume-measure-root resume-page" style="{page_style}">{cv_html}</div>\n'
        '<div class="resume-print-root"></div>\n</body>\n</html>\n'
    )


SCREEN_CSS = """
html, body { background: #e5e7eb; }
body { display: flow-root; }
.resume-print-root { display: flex; flex-direction: column; align-items: center; gap: 18px; padding: 18px 0;
  transform-origin: top center; }
.resume-print-root .resume-page { box-shadow: 0 1px 3px rgba(0,0,0,.15), 0 8px 24px rgba(0,0,0,.12); }
"""

# Shrinks the pages to a narrow frame. A transform leaves the layout alone, so
# line and page breaks stay as in the PDF; the negative margin removes the
# scroll space the unscaled pages would still take.
SCREEN_JS = """
function fitPages() {
  const root = document.querySelector(".resume-print-root");
  const page = root.querySelector(".resume-page");
  if (!page) return;
  const scale = Math.min(1, document.documentElement.clientWidth / (page.offsetWidth + 36));
  root.style.transform = `scale(${scale})`;
  root.style.marginBottom = `${root.offsetHeight * (scale - 1)}px`;
}
window.addEventListener("resize", fitPages);
"""


def preview_html(markdown: str, photo: str | None = None) -> str:
    """The CV as it will print, paginated in the browser, for on-screen reading.
    Same template, fonts and page rules as the PDF."""
    s = STYLE
    max_content_height = mm_to_px(s["paper_height_mm"]) - s["margin_top"] - s["margin_bottom"]
    script = (TEMPLATE_DIR / "paginate.js").read_text(encoding="utf-8")
    run = (
        "document.fonts.ready.then(() => Promise.all(['400 12px Inter', '700 12px Inter', '800 12px Inter', "
        "'italic 400 12px Inter'].map((f) => document.fonts.load(f)))).then(() => "
        f"{{ window.CvPagination.render({{ maxContentHeight: {max_content_height} }}); fitPages(); }});"
    )
    html = document_html(render_cv_html(markdown, photo))
    return html.replace("</style>", SCREEN_CSS + "</style>", 1).replace(
        "</body>", f"<script>\n{script}\n{SCREEN_JS}\n{run}\n</script>\n</body>", 1
    )


def mm_to_px(mm: float) -> float:
    return mm / 25.4 * 96


def export_pdf(markdown: str, pdf_path: Path, preview_dir: Path | None, photo: str | None = None) -> dict:
    s = STYLE
    max_content_height = mm_to_px(s["paper_height_mm"]) - s["margin_top"] - s["margin_bottom"]
    html = document_html(render_cv_html(markdown, photo))
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        try:
            # On Linux, font hinting rounds glyph positions, and PDF text then reads as
            # split words ("Securit y") in CV parsers. Turn it off everywhere.
            browser = p.chromium.launch(args=["--font-render-hinting=none"])
        except PlaywrightError as error:
            raise RuntimeError(f"cannot start Chromium ({error}). Run once: career setup-pdf") from error
        try:
            page = browser.new_page(
                viewport={
                    "width": int(mm_to_px(s["paper_width_mm"])) + 48,
                    "height": int(mm_to_px(s["paper_height_mm"])) + 48,
                }
            )
            page.set_content(html, wait_until="load")
            # Measure only after the embedded font is ready, or line breaks move.
            page.evaluate(
                "() => Promise.all(['400 12px Inter', '700 12px Inter', '800 12px Inter', 'italic 400 12px Inter']"
                ".map((f) => document.fonts.load(f))).then(() => document.fonts.ready)"
            )
            page.add_script_tag(path=str(TEMPLATE_DIR / "paginate.js"))
            result = page.evaluate("(o) => window.CvPagination.render(o)", {"maxContentHeight": max_content_height})
            page.pdf(path=str(pdf_path), print_background=True, prefer_css_page_size=True)
            previews = []
            if preview_dir is not None:
                preview_dir.mkdir(parents=True, exist_ok=True)
                for old in preview_dir.glob("page-*.png"):
                    old.unlink()
                pages = page.locator(".resume-print-root .resume-page")
                for i in range(result["pageCount"]):
                    target = preview_dir / f"page-{i + 1:02d}.png"
                    pages.nth(i).screenshot(path=str(target))
                    previews.append(target)
        finally:
            browser.close()
    return {"pages": result["pageCount"], "overflow": result["overflowPages"], "previews": previews}


def ascii_words(text: str) -> str:
    """'Senior DevSecOps Engineer' -> 'SeniorDevSecOpsEngineer'; drops accents."""
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return "".join(w[:1].upper() + w[1:] for w in re.split(r"[^A-Za-z0-9]+", text) if w)


def short_title(text: str) -> str:
    """'Acme (Acme Labs)' -> 'Acme'; 'Engineer - Remote' -> 'Engineer'."""
    short = re.sub(r"\([^()]*\)|\[[^\[\]]*\]", " ", text)
    short = re.split(r"\s[-–—|]\s", short.strip())[0].strip()
    return short if ascii_words(short) else text


def default_name(data_root: Path | None, meta: dict, role: str | None = None) -> str:
    """The profile's cv_file_pattern filled in; `role` (--role) replaces the
    role of the job and is cleaned but not shortened."""
    pattern = "CV_<Company>_<Role>"
    if data_root is not None:
        profile = data_root / "profile" / "career-profile.md"
        if profile.exists():
            found = parse_front_matter(profile.read_text(encoding="utf-8"), str(profile)).get("cv_file_pattern")
            if isinstance(found, str) and "<" not in found.split("_")[0]:
                pattern = found
    name = pattern.replace("<Company>", ascii_words(short_title(str(meta.get("company") or "Company"))))
    return name.replace("<Role>", ascii_words(role or short_title(str(meta.get("role") or "Role"))))


def recorded_name(base: Path | None, meta: dict, cv_dir: Path) -> str | None:
    """The file name in `cv_pdf`, when it points into this job's CV folder."""
    value = meta.get("cv_pdf")
    if base is None or not isinstance(value, str) or not value:
        return None
    path = base / value
    return path.stem if path.parent.resolve() == cv_dir.resolve() else None


def is_sent_cv(base: Path | None, meta: dict, pdf_path: Path) -> bool:
    value = meta.get("cv_used")
    if base is None or not isinstance(value, str) or not value:
        return False
    return (base / value).resolve() == pdf_path.resolve() and pdf_path.exists()


def set_cv_pdf(meta_path: Path, value: str) -> None:
    text = meta_path.read_text(encoding="utf-8")
    line = f'cv_pdf: "{value}"'
    if re.search(r"^cv_pdf:", text, flags=re.M):
        text = re.sub(r"^cv_pdf:[^\r\n]*", line, text, count=1, flags=re.M)
    else:
        text = text + ("" if text.endswith("\n") else "\n") + line + "\n"
    meta_path.write_text(text, encoding="utf-8", newline="")


TEMPLATES = ("classic", "photo")
PHOTO_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def profile_settings(data_root: Path | None) -> dict:
    if data_root is None:
        return {}
    profile = data_root / "profile" / "career-profile.md"
    if not profile.exists():
        return {}
    return parse_front_matter(profile.read_text(encoding="utf-8"), str(profile))


def find_photo(data_root: Path | None, settings: dict) -> Path | None:
    """`photo` in the profile, else profile/photo.<ext>, else the first image in profile/photo/."""
    if data_root is None:
        return None
    named = settings.get("photo")
    if isinstance(named, str) and named and (data_root / named).is_file():
        return data_root / named
    folder = data_root / "profile"
    candidates = [folder / f"photo{ext}" for ext in PHOTO_TYPES]
    if (folder / "photo").is_dir():
        candidates += sorted(p for p in (folder / "photo").iterdir() if p.suffix.lower() in PHOTO_TYPES)
    return next((c for c in candidates if c.is_file()), None)


def photo_uri(path: Path) -> str:
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{PHOTO_TYPES[path.suffix.lower()]};base64,{data}"


def option(argv: list[str], flag: str) -> str | None:
    if flag in argv:
        i = argv.index(flag)
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            return argv[i + 1]
    return None


USAGE = (
    "Usage: career export-cv <job folder | cv.md> [--template classic|photo] "
    "[--role ROLE | --name FILE_NAME] [--force] [--no-preview] [--no-verify] [--html]"
)


def main(argv: list[str]) -> int:
    name = option(argv, "--name")
    role = option(argv, "--role")
    template_arg = option(argv, "--template")
    args = [a for a in argv if not a.startswith("--") and a not in (name, role, template_arg)]
    if not args:
        print(USAGE, file=sys.stderr)
        return 1
    if "--role" in argv and "--name" in argv:
        print(
            "export_cv: use --role or --name, not both (--role changes only the role part, --name the whole file name)",
            file=sys.stderr,
        )
        return 1
    if "--role" in argv and not ascii_words(role or ""):
        print("export_cv: --role needs a value with letters or digits, for example --role CloudSecurity", file=sys.stderr)
        return 1
    if template_arg and template_arg not in TEMPLATES:
        print(f"export_cv: unknown template {template_arg!r}; use {' or '.join(TEMPLATES)}", file=sys.stderr)
        return 1
    target = Path(args[0]).resolve()
    if target.is_dir():
        cv_path = target / "cv" / "cv.md"
        if not cv_path.exists() and (target / "artifacts" / "cv.md").exists():
            cv_path = target / "artifacts" / "cv.md"  # before `career migrate`
    else:
        cv_path = target
    if not cv_path.exists():
        print(f"export_cv: {cv_path} not found", file=sys.stderr)
        return 1

    job_dir = cv_path.parent.parent if cv_path.parent.name in ("cv", "artifacts") else None
    meta_path = job_file(job_dir) if job_dir else None
    try:
        data_root = resolve_data_root(start=cv_path.parent)
    except RuntimeError:
        data_root = None
    settings = profile_settings(data_root)
    default_template = settings.get("cv_template") if settings.get("cv_template") in TEMPLATES else "classic"
    template = template_arg or default_template
    photo = None
    if template == "photo":
        found = find_photo(data_root, settings)
        if not found:
            print(
                "export_cv: the photo template needs a photo: add profile/photo.jpg (or set `photo:` in the profile)",
                file=sys.stderr,
            )
            return 1
        photo = photo_uri(found)

    if "--html" in argv:
        # On-screen preview for `career ui`: no checks, no files written.
        sys.stdout.write(preview_html(cv_path.read_text(encoding="utf-8"), photo))
        return 0

    if meta_path and meta_path.exists():
        meta = parse_flat_yaml(meta_path.read_text(encoding="utf-8"), str(meta_path))
        # Schema 6 (job.yml) keeps paths relative to the job folder; metadata.yml to the data root.
        base = job_dir if meta_path.name == JOB_FILE else data_root
        recorded = None if role else recorded_name(base, meta, cv_path.parent)
        file_name = name or recorded or default_name(data_root, meta, role)
        if template != default_template and not name:
            file_name = f"{file_name}_{template.capitalize()}"
        preview_dir = cv_path.parent / "preview" if cv_path.parent.name == "cv" else cv_path.parent / "cv-preview"
    elif role:
        print("export_cv: --role needs a job folder with a job.yml; use --name for any other file", file=sys.stderr)
        return 1
    else:
        meta, meta_path, base = {}, None, None
        file_name = name or cv_path.stem + (f"_{template.capitalize()}" if template != "classic" else "")
        preview_dir = cv_path.parent / f"{cv_path.stem}-preview"
    if "--no-preview" in argv:
        preview_dir = None
    pdf_path = cv_path.parent / f"{file_name.removesuffix('.pdf')}.pdf"
    if "--force" not in argv and is_sent_cv(base, meta, pdf_path):
        print(
            f"export_cv: {pdf_path.name} is the CV already sent (cv_used). "
            "Pass --role or --name for a new file, or --force to overwrite it.",
            file=sys.stderr,
        )
        return 1

    if job_dir and "--no-verify" not in argv:
        import verify_cv

        try:
            code, lines = verify_cv.run(cv_path)
        except RuntimeError as error:  # no work history to check against
            code, lines = 0, [f"verify-cv skipped: {error}"]
        print("\n".join(lines))
        if code:
            print("export_cv: not exported; fix the errors above (or pass --no-verify after the user confirms)", file=sys.stderr)
            return 1

    result = export_pdf(cv_path.read_text(encoding="utf-8"), pdf_path, preview_dir, photo)
    print(f"Wrote {pdf_path} ({result['pages']} page(s), template {template})")
    if result["previews"]:
        print(f"Previews: {result['previews'][0].parent}/page-NN.png")
    if result["overflow"]:
        pages = ", ".join(str(n) for n in result["overflow"])
        print(f"warning: content does not fit on page {pages}; shorten that part", file=sys.stderr)
    # The default template's PDF is the job's CV; another template's copy is extra.
    if meta_path and base and template == default_template:
        value = pdf_path.relative_to(base).as_posix()
        set_cv_pdf(meta_path, value)
        print(f"{meta_path.name}: cv_pdf = {value}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (RuntimeError, ValueError, OSError, yaml.YAMLError) as error:
        print(f"export_cv: {error}", file=sys.stderr)
        sys.exit(1)
