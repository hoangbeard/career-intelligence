"""`career verify-cv`: a CV may only claim what the work history supports."""

import unittest
from datetime import date
from pathlib import Path

from helpers import REPO_ROOT, temp_dir
from verify_cv import check, run

DEMO = REPO_ROOT / "examples" / "demo-data"

ACME = """---
company: "Acme Cloud Ltd"
slug: "acme"
start: "2019-01"
end: "present"
titles: ["Security Engineer", "Senior Security Engineer"]
aliases: ["Acme Vietnam"]
verified: true
---

# Acme Cloud Ltd

## Work performed

- Cut deployment time from 40 to 12 minutes across 30 services.
- Mentored a team of 4 engineers on threat modeling.
- Confidential: rotated the leaked signing keys for project bluebird after the March outage.

## Not done / do not claim

- Never ran a SOC 2 audit; no 50 person team.
"""


def cv(experience: str, summary: str = "Security engineer.") -> str:
    return f"""---
name: Test Person
---

## Summary

{summary}

## Experience

{experience}
"""


GOOD_ENTRY = """### Acme Cloud Ltd
**Senior Security Engineer**
  ~ 01/2019 - Present

- Cut deployment time from 40 to 12 minutes across 30 services.
"""


class VerifyCvTest(unittest.TestCase):
    def setUp(self):
        self.root = temp_dir("career-verify-")
        (self.root / "profile" / "work-history").mkdir(parents=True)
        (self.root / "profile" / "work-history" / "acme.md").write_text(ACME, encoding="utf-8")

    def findings(self, text, jd=""):
        report = check(text, self.root, jd, today=date(2026, 12, 1))
        return [f.message for f in report.errors], [f.message for f in report.warnings]

    def assertClean(self, text):
        errors, warnings = self.findings(text)
        self.assertEqual((errors, warnings), ([], []))

    def assertError(self, text, needle):
        errors, _ = self.findings(text)
        self.assertTrue(any(needle in e for e in errors), errors)

    def test_supported_cv_passes(self):
        self.assertClean(cv(GOOD_ENTRY))

    def test_alias_and_title_company_heading(self):
        self.assertClean(cv("### Security Engineer — Acme Vietnam\n**2019-01–Present**\n\n- Mentored a team of 4 engineers.\n"))

    def test_unknown_employer(self):
        self.assertError(cv(GOOD_ENTRY + "\n### Globex\n**Security Engineer**\n  ~ 01/2015 - 12/2018\n"), 'employer "Globex"')

    def test_title_not_held(self):
        self.assertError(cv(GOOD_ENTRY.replace("Senior Security Engineer", "Head of Security")), 'title "Head of Security"')

    def test_dates(self):
        self.assertError(cv(GOOD_ENTRY.replace("01/2019", "01/2017")), "starts 01/2017")

    def test_number_not_in_history(self):
        self.assertError(cv(GOOD_ENTRY + "- Reduced findings by 65%.\n"), "65 is not in the work history")

    def test_number_next_to_other_words(self):
        # 4 exists (team of 4) but not as services.
        self.assertError(cv(GOOD_ENTRY + "- Secured 4 services.\n"), "4 is not in the work history")

    def test_tenure_longer_than_history(self):
        self.assertError(cv(GOOD_ENTRY, summary="Security engineer with 15+ years of experience."), "15+ years")

    def test_tenure_within_history(self):
        self.assertClean(cv(GOOD_ENTRY, summary="Security engineer with 7+ years of experience."))

    def test_do_not_claim_section_is_not_evidence(self):
        self.assertError(cv(GOOD_ENTRY + "- Led a 50 person team.\n"), "50 is not in the work history")
        _, warnings = self.findings(cv(GOOD_ENTRY + "- Prepared for SOC 2.\n"))
        self.assertTrue(any("SOC 2" in w for w in warnings), warnings)

    def test_named_standard_in_jd_is_fine(self):
        text = cv(GOOD_ENTRY + "- Familiar with ISO 27001 controls.\n")
        self.assertTrue(self.findings(text)[1])
        self.assertEqual(self.findings(text, jd="We follow ISO 27001.")[1], [])

    def test_confidential_detail_copied(self):
        self.assertError(cv(GOOD_ENTRY + "- Rotated the leaked signing keys for project bluebird.\n"), "onfidential")

    def test_demo_cv_passes(self):
        job = DEMO / "jobs" / "globex-cloud" / "2026-10-application-security-lead"
        code, lines = run(job)
        self.assertEqual(code, 0, "\n".join(lines))

    def test_strict_fails_on_warnings(self):
        job = self.root / "jobs" / "acme" / "2026-12-lead"
        (job / "artifacts").mkdir(parents=True)
        (self.root / ".career-intelligence.json").write_text('{"workspace": 1, "data": "."}\n')
        (job / "artifacts" / "cv.md").write_text(cv(GOOD_ENTRY + "- Prepared for SOC 2.\n"), encoding="utf-8")
        self.assertEqual(run(job)[0], 0)
        self.assertEqual(run(job, strict=True)[0], 1)


if __name__ == "__main__":
    unittest.main()
