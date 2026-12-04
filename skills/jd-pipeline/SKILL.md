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

1. Get the JD text from the URL, file, image or message. Keep only the text:
   never save the original file, page capture or attachment in the workspace.
2. Check `<data>/jobs/index.json` for the same job: same `company_slug` and the same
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
   - create `<data>/jobs/<company-slug>/YYYY-MM-<role-slug>/` with:
     - `jd.md`: the JD in Markdown from `<plugin>/templates/jd.md`, whatever
       format it came in;
     - `job.yml` from `<plugin>/templates/job.yml` (`status: analyzed`,
       `status_history: ["<today> | analyzed"]`);
     - `notes.md` from `<plugin>/templates/notes.md`.
   - A recruiter message that came with the JD goes to `messages/`.
5. Posting links: put the posting URL in `source` (or the received file name
   when there is no URL), `source_type` for how it arrived, and a separate
   application page in `apply_url` (see "Posting links" in the conventions).
   If the user pasted text with no URL, ask once for the link and carry on
   without it.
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
will apply, write a tailored CV to `cv/cv.md` in the format of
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

## F. Prepare: study guide and interview questions

Skip this part for `Skip` and `Low Priority`.

1. `study-guide.md` from `<plugin>/templates/study-guide.md`:
   - **Core concepts of the role:** the 8–15 concepts anyone in this role
     family must explain (for DevSecOps: SAST, DAST, SCA, SBOM, secrets and
     IaC scanning, container and Kubernetes security, supply chain, policy as
     code), each in one or two sentences, with why it matters in this JD.
   - **Terms from this job:** tools, frameworks, standards and products the
     JD or the company names that are not core concepts.
   - **What to review:** the gaps and partial matches from step D, by
     priority, with the user's level from the work history and one way to
     practise each. Short notes for the top three.
   - **Check yourself:** five to ten questions.
   Reuse the topic ids of earlier study guides for the same concepts.
2. `interview.md` from `<plugin>/templates/interview.md`:
   - **Common questions:** every question of
     `<plugin>/references/interview-questions.md`, changed by
     `<data>/profile/interview/common-questions.md` when it exists, each with
     an outline built from the work history, the profile, the JD and the
     company profile. Outlines, not paragraphs.
   - **Role questions:** five to ten, from the must-haves and the study
     guide's "Check yourself", with the topic id.
   - **Process:** what is known from the company's Hiring intel, or "Not
     known yet".
   The `interview-prep` skill deepens both files when an interview is booked.

## G. Save and reply

1. `analysis.md` from `<plugin>/templates/analysis.md`: the evidence
   (requirement match, soft skills, CV positioning, pay, career, risks,
   sources and assumptions). For `Skip` or `Low Priority`: risks and sources
   only.
2. `job.yml`: `status` (`analyzed` or `following`), `match_score`,
   `career_score`, `role_mix`, `recommendation`, `next_step`, `blocker`,
   `last_checked_at`, `status_changed_at`, and a `status_history` entry for
   a new status (`cv_pdf` is set by the export).
3. `notes.md`: the agent brief (open questions, do not re-ask).
4. If the job is (or just became) `interview`, run the `interview-prep` skill.
5. `README.md` from `<plugin>/templates/job-readme.md`, last, so it matches
   the files above and the exported CV. It holds the Decision Card; keep the
   study list on it to 2–3 items and point to the study guide.
6. Save: `career save "<what changed>"` (rebuilds the index, commits and
   pushes; see "Saving work" in the conventions).
7. Reply with the Decision Card as written in `README.md` (see "Output
   rules"), plus the PDF path when you exported one. End with one line on
   where to see it again: `career show <JOB-ID>` in a terminal, or
   `career ui` for the dashboard.
