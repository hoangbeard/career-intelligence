---
name: export-cv
description: "Export a job's tailored CV (cv/cv.md) to PDF with the CV template (classic, or photo on request), check the page previews, and record the file in job.yml. Used by the JD pipeline when the recommendation is Strong Apply or Apply, and when the user asks for the PDF, says they will apply, or wants to send the CV."
---

# Skill: Export CV to PDF

> Follow `<plugin>/references/conventions.md` (read it once per session).
> `<plugin>` is two folders above this file; `career` is the plugin CLI.

Resolve `<data>` first (`career root`). Find the job through
`<data>/jobs/index.json` (prefer the job ID).

## Steps

1. The job must have `cv/cv.md`. If not, write it first (see the CV step
   in the `jd-pipeline` skill) in the format of `<plugin>/templates/cv.md`.
2. Check the claims first:

   ```bash
   career verify-cv <data>/jobs/<company-slug>/<slot>
   ```

   It compares `cv.md` with the work history: employers, titles, dates,
   numbers, years of experience, named standards and confidential details.
   - **Error:** the CV says something the work history does not support. Fix
     `cv.md` from the work history. If the user says the claim is true, update
     the work history with them (the `work-history` skill) instead; never only
     silence the check.
   - **Warning:** check it, fix it or tell the user why it stays (for example a
     course year that is not in the work history).

   Export runs the same check and stops on errors. Use `--no-verify` only after
   the user confirms the claim in this session, and say so in the reply.
3. Export:

   ```bash
   career export-cv <data>/jobs/<company-slug>/<slot>
   ```

   It writes `cv/<cv_file_pattern>.pdf` (pattern from the profile, for
   example `MaiNguyen_<Company>_<Role>`), one PNG per page in
   `cv/preview/` (local only, not committed), and sets `cv_pdf` in `job.yml`. The default
   leaves out text in parentheses and anything after " - " in the company and
   role, and a later export keeps the name already in `cv_pdf`.

   If the role in the name is still long or cut in the wrong place, pass
   `--role` with a short role, for example `--role CloudSecurity`. It fills the
   pattern again with the company from `job.yml` and this role, also when
   `cv_pdf` already has a name.

   Use `--name` only for a fully custom name. It replaces the **whole** file
   name, so include every part, for example `--name MaiNguyen_Acme_CV_2026`,
   never the role alone. The two options cannot be used together.

   If the target is the CV already sent (`cv_used`), the script stops. Pass
   `--role` or `--name` to write a new version. Use `--force` only when the user says to
   overwrite the sent file.
4. If it says the PDF tools are not installed, run `career setup-pdf` once
   (needs internet; about one minute), then export again. If setup fails in a
   cloud session, say so plainly, keep `cv.md`, and note it in the agent brief of `notes.md`.
5. Open every `cv-preview/page-NN.png` and check: nothing cut off, no near-empty
   last page, the header and section titles look right. A warning that content
   "does not fit" means one block is taller than a page: shorten it.
6. If the profile CV rules set a page limit and the PDF is longer, shorten
   `cv.md` (facts only from work history) and export again.
7. Update the CV links in the job's `README.md` (see "Job overview" in
   the conventions).
8. Save: `career save "Export CV for <job ID>"` (commits the PDF
   and previews so the user can open them on any device).
9. Reply with the PDF path, the page count, the verify-cv result and anything
   you changed to make it fit. Do not change `cv_used`: that is the CV actually sent, which only the
   user confirms.
