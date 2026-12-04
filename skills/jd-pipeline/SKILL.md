---
name: jd-pipeline
description: "Analyze a job description end to end: capture and deduplicate it, score fit against work history, write the Decision Card and a tailored CV, and update the index. Use when the user shares a JD, a job link or file, or a recruiter message about a role."
---

# Skill: JD pipeline

> Follow `<plugin>/references/conventions.md` (read it once per session).
> `<plugin>` is two folders above this file; `career` is the plugin CLI.

Entry point when the user shares a job: "analyze this JD" plus a URL, text,
PDF, DOCX, image or a recruiter message.

Resolve `<data>` first (`career root`). Read
`<data>/profile/career-profile.md` and `<data>/profile/work-history/*.md`
before scoring.

## A. Capture and deduplicate

1. Get the JD text from the URL, file or message.
2. Check `<data>/index.json` for the same job: same `company_slug` and the same
   requisition (title plus the main responsibilities). If found, refresh that
   job. Do not allocate a new ID.
3. Search the web for duplicates only when the JD is thin (no company name,
   fewer than 8 bullets, or a hidden client). Record what you find in
   `source_urls`. Same title and city alone is not a duplicate.
4. For a new job:
   - get the latest data first: `career status --session-start`
     (fast-forwards from origin when nothing is unsaved), so another session's
     job is not missed;
   - `career next-id <YYYY>` (contact year);
   - create `<data>/jobs/<company-slug>/YYYY-MM-<role-slug>/` with `source.*`,
     `jd.md`, `metadata.yml` (`status: new`, from `<plugin>/templates/metadata.yml`),
     `notes.md`, `CONTEXT.md` (from `<plugin>/templates/context.md`) and `artifacts/`.
5. Posting links: put the posting URL in `source` and a separate application
   page in `apply_url` (see "Posting links" in the conventions). Under the Job ID
   line of a new `jd.md`, add one line with the links you have:
   `> **Posting:** <url> · **Apply:** <url> · [Overview](README.md)`. If the user
   pasted text with no URL, ask once for the link and carry on without it.
6. Contact details: if missing, ask once. Do not block the Decision Card.

## B. Extract

- Must-have vs nice-to-have requirements.
- Responsibilities, grouped.
- Role mix: estimate the share of each dimension in the profile's role mix.
- Who would succeed in this role.

## C. Research the company

Run the `company-analysis` skill before scoring, for every recommendation: the
company rows of the Decision Card come from it. It reuses research from the last
90 days. If a source cannot be reached, record that and carry on.

## D. Match against work history

Build the Requirement Match Matrix for every must-have and the soft skills table
(the `job-evaluation` skill, steps 2 and 3). Never invent evidence.

## E. Decide

Run the `job-evaluation` skill and the `career-prioritization` skill. Use
the `compensation-analysis` skill when pay is mentioned or unclear.

Recommendation: `Strong Apply`, `Apply`, `Apply If Interested`, `Needs Info`,
`Low Priority` or `Skip`. Use `Needs Info` when the job is worth chasing but a
key fact is missing.

For `Strong Apply`, `Apply`, `Apply If Interested`, or when the user says they
will apply, write a tailored CV to `artifacts/cv.md` in the format of
`<plugin>/templates/cv.md`:

- facts only from work history;
- follow the CV rules in the profile (layout, length, title rules);
- general skills and types of work only (see "Evidence and honesty" in
  the conventions).

Run `career verify-cv <job folder>` and fix every error before you go on (see
the `export-cv` skill, step 2).

Then export the PDF with the `export-cv` skill when the recommendation is
`Strong Apply` or `Apply`, or when the user says they will apply. For
`Apply If Interested`, offer the PDF instead. If the PDF tools cannot be
installed, still finish the Decision Card and say the PDF is missing.

## F. Save and reply

1. `report.md`: Decision Card first, from `<plugin>/templates/job-report.md`, at most 60
   lines. For `Skip` or `Low Priority`: the full card, then risks and sources
   only. Keep the study list on the card to 2–3 items. Do not create
   `interview-prep.md` here.
2. Update `CONTEXT.md` and `notes.md` (paths to artifacts).
3. Update `metadata.yml`: `status` (`analyzed` or `watching`), scores,
   `role_mix`, `recommendation`, `cv_markdown`, `last_checked_at`,
   `status_changed_at` (`cv_pdf` is set by the export).
4. If the job is (or just became) `interviewing`, run the `interview-prep` skill.
5. Write or refresh `README.md` from `<plugin>/templates/job-readme.md`, last, so it
   matches the files above and the exported CV.
6. Save: `career save "<what changed>"` (rebuilds the index, commits and pushes; see "Saving work" in the conventions).
7. Reply with the full Decision Card, plus the PDF path when you exported one.
