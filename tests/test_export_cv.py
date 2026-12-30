"""Tests for scripts/export_cv.py. They need the optional PDF tools
(scripts/setup-pdf.sh); without them they are skipped. CI runs them in the
`pdf` job."""

import os
import shutil
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest import mock

from helpers import REPO_ROOT, add_job, temp_dir
from lib.paths import DATA_ENV

try:
    import export_cv
except ImportError:
    export_cv = None

CV = """---
name: MAI NGUYEN
header:
  - text: Cloud Security Engineer
  - text: <span class="iconify" data-icon="tabler:mail"></span> mai@example.com
    link: mailto:mai@example.com
    newLine: true
  - text: GitHub
    link: https://github.com/example
---

## Summary

Cloud security engineer.

## Experience

### Initech (fictional)

Senior Engineer
: 2022 - now

- Built guardrails.

\\newpage

## Education

University (fictional)
"""


@unittest.skipIf(export_cv is None, "PDF tools not installed (scripts/setup-pdf.sh)")
class RenderTest(unittest.TestCase):
    def test_renders_header_sections_icons_and_page_breaks(self):
        html = export_cv.render_cv_html(CV)
        self.assertTrue(html.startswith('<header class="resume-header">'))
        self.assertIn("<h1>MAI NGUYEN</h1>", html)
        self.assertNotIn("iconify", html, "iconify placeholders are dropped")
        self.assertIn('data-icon-name="mail"', html)
        self.assertIn('data-icon-name="github"', html)
        self.assertIn('<span class="resume-header-break"', html)
        self.assertEqual(html.count('<section class="resume-section">'), 3)
        self.assertIn('data-icon-name="briefcase"', html)
        self.assertIn("<dt>Senior Engineer</dt>", html)
        self.assertIn('data-page-break="true"', html)

    def test_cv_without_front_matter_has_no_header(self):
        html = export_cv.render_cv_html("# Mai Nguyen\n\n## Skills\n\n- AWS\n")
        self.assertTrue(html.startswith("<h1>Mai Nguyen</h1>"))

    def test_file_names(self):
        self.assertEqual(export_cv.ascii_words("Senior DevSecOps Engineer"), "SeniorDevSecOpsEngineer")
        self.assertEqual(export_cv.ascii_words("Kỹ sư bảo mật (Đà Nẵng)"), "KySuBaoMatDaNang")

    def test_default_name_is_short(self):
        meta = {"company": "Globex (Globex Labs)", "role": "Senior Security Engineer - Remote (Hybrid)"}
        self.assertEqual(export_cv.default_name(None, meta), "CV_Globex_SeniorSecurityEngineer")
        meta = {"company": "(Stealth)", "role": "Full-Stack Security Engineer"}
        self.assertEqual(export_cv.default_name(None, meta), "CV_Stealth_FullStackSecurityEngineer")

    def test_recorded_name_is_kept_only_inside_this_job(self):
        job = temp_dir() / "jobs/acme/2026-01-a"
        self.assertEqual(export_cv.recorded_name(job, {"cv_pdf": "cv/Short.pdf"}, job / "cv"), "Short")
        self.assertIsNone(export_cv.recorded_name(job, {"cv_pdf": "../../other/x/cv/O.pdf"}, job / "cv"))
        self.assertIsNone(export_cv.recorded_name(job, {"cv_pdf": None}, job / "cv"))

    def test_preview_html_paginates_in_the_browser(self):
        html = export_cv.preview_html("---\nheader:\n  - text: Ho Chi Minh City\n---\n# Mai\n\n## Profile\n\nText.\n")
        self.assertIn("window.CvPagination.render", html)
        self.assertIn("fitPages();", html, "the pages shrink to a narrow frame")
        self.assertIn("resume-print-root", html)
        self.assertIn("Mai", html)

    def test_location_gets_a_pin_and_links_keep_their_icons(self):
        data, _ = export_cv.split_front_matter(
            "---\nname: A\nheader:\n  - text: Engineer\n  - text: Hanoi, Vietnam\n"
            "  - text: Site\n    link: https://a.example\n  - text: Remote\n    icon: languages\n---\n"
        )
        icons = [export_cv.contact_icon(item) for item in export_cv.header_items(data)[1:]]
        self.assertEqual(icons, ["map-pin", "link", "languages"])

    def test_photo_template_puts_the_photo_in_the_header(self):
        html = export_cv.render_cv_html(CV, "data:image/png;base64,AAAA")
        self.assertTrue(html.startswith('<header class="resume-header resume-header--photo"><img class="resume-photo"'))
        self.assertNotIn("resume-photo", export_cv.render_cv_html(CV), "classic has no photo")

    def test_photo_is_found_in_the_profile(self):
        root = temp_dir()
        self.assertIsNone(export_cv.find_photo(root, {}))
        (root / "profile/photo").mkdir(parents=True)
        (root / "profile/photo/me.jpg").write_bytes(b"x")
        self.assertEqual(export_cv.find_photo(root, {}), root / "profile/photo/me.jpg")
        (root / "profile/photo.png").write_bytes(b"x")
        self.assertEqual(export_cv.find_photo(root, {}), root / "profile/photo.png")

    def test_the_sent_cv_is_not_overwritten(self):
        root = temp_dir()
        sent = "cv/Sent.pdf"
        job = add_job(root, "acme", "2026-01-a", "JOB-2026-001", extra=f'cv_pdf: "{sent}"\ncv_used: "{sent}"\n')
        (job / "cv").mkdir()
        (job / "cv" / "cv.md").write_text(CV, encoding="utf-8")
        (job / sent).write_bytes(b"as sent")
        run = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "export_cv.py"), str(job)],
            env={**os.environ, DATA_ENV: str(root)},
            capture_output=True,
            text=True,
        )
        self.assertEqual(run.returncode, 1)
        self.assertIn("--force", run.stderr)
        self.assertEqual((job / sent).read_bytes(), b"as sent")

    def export(self, job, *args):
        """Runs main() without Chromium: (exit code, PDF name or None, stderr)."""
        done = {"pages": 1, "overflow": [], "previews": []}
        err = StringIO()
        with (
            mock.patch.dict(os.environ, {DATA_ENV: str(job.parents[2])}),
            mock.patch.object(export_cv, "export_pdf", return_value=done) as pdf,
            redirect_stdout(StringIO()),
            redirect_stderr(err),
        ):
            code = export_cv.main([*args, "--no-verify"])
        return code, pdf.call_args.args[1].name if pdf.called else None, err.getvalue()

    def role_job(self, extra=""):
        root = temp_dir()
        (root / "profile").mkdir()
        (root / "profile/career-profile.md").write_text(
            '---\nname: "Mai"\ncv_file_pattern: "MaiNguyen_<Company>_<Role>"\n---\n', encoding="utf-8"
        )
        (root / "profile/photo.png").write_bytes(b"x")
        job = add_job(root, "acme", "2026-01-a", "JOB-2026-001", extra=extra)
        (job / "cv").mkdir()
        (job / "cv/cv.md").write_text(CV, encoding="utf-8")
        return job

    def test_role_fills_the_pattern_and_wins_over_the_recorded_name(self):
        job = self.role_job('cv_pdf: "cv/Old.pdf"\n')
        self.assertEqual(self.export(job, str(job))[:2], (0, "Old.pdf"))
        # The option value is not taken for the job folder, wherever it stands.
        for args in ([str(job), "--role", "CloudSecurity"], ["--role", "CloudSecurity", str(job)]):
            self.assertEqual(self.export(job, *args)[:2], (0, "MaiNguyen_Acme_CloudSecurity.pdf"))
        self.assertIn('cv_pdf: "cv/MaiNguyen_Acme_CloudSecurity.pdf"', (job / "job.yml").read_text())

    def test_role_is_cleaned_but_not_shortened(self):
        job = self.role_job()
        self.assertEqual(self.export(job, str(job), "--role", "Kỹ sư - Cloud (AWS)")[1], "MaiNguyen_Acme_KySuCloudAWS.pdf")

    def test_name_still_replaces_the_whole_file_name(self):
        job = self.role_job('cv_pdf: "cv/Old.pdf"\n')
        self.assertEqual(self.export(job, str(job), "--name", "Custom")[:2], (0, "Custom.pdf"))

    def test_role_errors_are_clear(self):
        job = self.role_job()
        code, pdf, err = self.export(job, str(job), "--role", "Cloud", "--name", "Custom")
        self.assertEqual((code, pdf), (1, None))
        self.assertIn("not both", err)
        for args in (["--role"], ["--role", "!!!"]):
            code, pdf, err = self.export(job, str(job), *args)
            self.assertEqual((code, pdf), (1, None))
            self.assertIn("--role needs a value", err)
        other = job.parents[2] / "other.md"
        other.write_text(CV, encoding="utf-8")
        code, pdf, err = self.export(job, str(other), "--role", "Cloud")
        self.assertEqual((code, pdf), (1, None))
        self.assertIn("job folder", err)

    def test_role_keeps_the_template_suffix(self):
        job = self.role_job('cv_pdf: "cv/Old.pdf"\n')
        self.assertEqual(
            self.export(job, str(job), "--role", "Cloud", "--template", "photo")[:2], (0, "MaiNguyen_Acme_Cloud_Photo.pdf")
        )
        self.assertIn('cv_pdf: "cv/Old.pdf"', (job / "job.yml").read_text(), "an extra template leaves cv_pdf alone")

    def test_role_does_not_overwrite_the_sent_cv(self):
        sent = "cv/MaiNguyen_Acme_Cloud.pdf"
        job = self.role_job(f'cv_used: "{sent}"\n')
        (job / sent).write_bytes(b"as sent")
        code, pdf, err = self.export(job, str(job), "--role", "Cloud")
        self.assertEqual((code, pdf), (1, None))
        self.assertIn("--force", err)
        self.assertEqual(self.export(job, str(job), "--role", "Cloud", "--force")[:2], (0, "MaiNguyen_Acme_Cloud.pdf"))

    def test_set_cv_pdf_adds_then_replaces_the_field(self):
        path = add_job(temp_dir(), "acme", "2026-01-a", "JOB-2026-001", extra="cv_used: null\n") / "job.yml"
        export_cv.set_cv_pdf(path, "cv/A.pdf")
        self.assertTrue(path.read_text().endswith('cv_used: null\ncv_pdf: "cv/A.pdf"\n'))
        export_cv.set_cv_pdf(path, "cv/B.pdf")
        self.assertEqual(path.read_text().count("cv_pdf:"), 1)
        self.assertIn('cv_pdf: "cv/B.pdf"', path.read_text())


def chromium_available() -> bool:
    if export_cv is None:
        return False
    from playwright.sync_api import sync_playwright

    try:
        with sync_playwright() as p:
            p.chromium.launch().close()
        return True
    except Exception:  # noqa: BLE001
        return False


@unittest.skipUnless(chromium_available(), "Chromium for Playwright not installed (scripts/setup-pdf.sh)")
class ExportTest(unittest.TestCase):
    def test_exports_the_demo_job_and_records_cv_pdf(self):
        root = temp_dir()
        shutil.copytree(REPO_ROOT / "examples" / "demo-data", root, dirs_exist_ok=True)
        job = root / "jobs" / "globex-cloud" / "2026-10-application-security-lead"
        run = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "export_cv.py"), str(job), "--name", "Demo_CV"],
            env={**os.environ, DATA_ENV: str(root)},
            capture_output=True,
            text=True,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        pdf = job / "cv" / "Demo_CV.pdf"
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
        self.assertTrue((job / "cv" / "preview" / "page-01.png").exists())
        self.assertIn('cv_pdf: "cv/Demo_CV.pdf"', (job / "job.yml").read_text())
        self.assertIn("0 error(s)", run.stdout, "the CV is verified first")

    def test_photo_template_writes_a_second_file_and_keeps_cv_pdf(self):
        root = temp_dir()
        shutil.copytree(REPO_ROOT / "examples" / "demo-data", root, dirs_exist_ok=True)
        (root / "profile" / "photo.png").write_bytes((REPO_ROOT / "assets" / "icon.png").read_bytes())
        job = root / "jobs" / "globex-cloud" / "2026-10-application-security-lead"
        run = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "export_cv.py"), str(job), "--template", "photo", "--no-preview"],
            env={**os.environ, DATA_ENV: str(root)},
            capture_output=True,
            text=True,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(list((job / "cv").glob("*_Photo.pdf")), run.stdout)
        self.assertNotIn("cv_pdf:", (job / "job.yml").read_text(), "an extra template does not replace the CV")

    @unittest.skipUnless(shutil.which("pdftotext"), "pdftotext (poppler-utils) not installed")
    def test_pdf_text_has_no_split_words(self):
        # CV parsers read the PDF text layer. Words must come out whole.
        pdf = temp_dir() / "cv.pdf"
        cv = (REPO_ROOT / "examples/demo-data/jobs/globex-cloud/2026-10-application-security-lead/cv/cv.md")
        export_cv.export_pdf(cv.read_text(encoding="utf-8"), pdf, None)

        def words(*flags):
            return subprocess.run(["pdftotext", *flags, str(pdf), "-"], capture_output=True, text=True).stdout.split()

        self.assertEqual(len(words()), len(words("-raw")))
        for word in ("Security", "STRIDE", "Vulnerability", "Application"):
            self.assertIn(word, words())

    def test_manual_page_break_starts_a_new_page(self):
        result = export_cv.export_pdf(CV, temp_dir() / "cv.pdf", None)
        self.assertEqual(result["pages"], 2)
        self.assertEqual(result["overflow"], [])

    def test_pages_fill_to_the_bottom_margin(self):
        # Each page holds as much as fits: the first block of the next page
        # (with its heading, if any) would not fit at the end of this one. No
        # page ends with a heading, and nothing is cut or lost.
        from playwright.sync_api import sync_playwright

        bullet = "Built and ran {} automated security guardrails for cloud platform teams across regions."
        for summary_words in (0, 40, 80, 120, 160):
            lines = ["---", "name: SAMPLE PERSON", "---", "", "## Summary", "", "Engineer " * summary_words, "",
                     "## Experience", ""]
            for i in range(6):
                lines += [f"### Example Corp {i} (fictional)", "", f"Engineer {i}", f": 20{10 + i} - 20{11 + i}", ""]
                lines += [f"- {bullet.format(j) * (1 + j % 3)}" for j in range(5)] + [""]
            markdown = "\n".join(lines)
            s = export_cv.STYLE
            max_height = export_cv.mm_to_px(s["paper_height_mm"]) - s["margin_top"] - s["margin_bottom"]
            with sync_playwright() as p:
                browser = p.chromium.launch(args=["--font-render-hinting=none"])
                page = browser.new_page()
                page.set_content(export_cv.document_html(export_cv.render_cv_html(markdown)), wait_until="load")
                page.evaluate("() => document.fonts.ready")
                page.add_script_tag(path=str(export_cv.TEMPLATE_DIR / "paginate.js"))
                result = page.evaluate("(o) => window.CvPagination.render(o)", {"maxContentHeight": max_height})
                pages = page.evaluate(
                    """(maxHeight) => {
                      const pages = Array.from(document.querySelectorAll('.resume-print-root .resume-page'));
                      const bottom = (a) => {
                        const top = a.getBoundingClientRect().top + parseFloat(getComputedStyle(a).paddingTop);
                        return a.lastElementChild.getBoundingClientRect().bottom - top;
                      };
                      return pages.map((a, i) => {
                        const next = pages[i + 1];
                        let nextFits = false;
                        if (next) {
                          // Move the next page's lead (headings + one block) here and measure.
                          const lead = [];
                          for (const k of next.children) {
                            lead.push(k);
                            if (!/^(H2|H3|DL)$/.test(k.tagName)) break;
                          }
                          const clones = lead.map((k) => k.cloneNode(true));
                          a.append(...clones);
                          nextFits = bottom(a) <= maxHeight;
                          clones.forEach((k) => k.remove());
                        }
                        return {bottom: bottom(a), last: a.lastElementChild.tagName, nextFits,
                                items: a.querySelectorAll('li').length};
                      });
                    }""",
                    max_height,
                )
                browser.close()
            with self.subTest(summary_words=summary_words):
                self.assertEqual(result["overflowPages"], [])
                self.assertEqual(sum(p["items"] for p in pages), 30)
                for p in pages:
                    self.assertLessEqual(p["bottom"], max_height)
                    self.assertNotIn(p["last"], ("H2", "H3"))
                    self.assertFalse(p["nextFits"], pages)


if __name__ == "__main__":
    unittest.main()
