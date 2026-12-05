---
name: interview-prep
description: "Prepare the user for an interview: deepen the job's study guide into study notes and its interview questions into round-by-round outlines. Use when the user says \"prepare for the interview\", when a job moves to interview, or when they share process, pay or hiring facts to record."
---

# Skill: Interview prep

> Follow `<plugin>/references/conventions.md` (read it once per session).
> `<plugin>` is two folders above this file; `career` is the plugin CLI.

The JD pipeline already wrote two files for every job worth applying to:
`study-guide.md` (concepts, terms, what to review) and `interview.md` (common
questions with outlines, role questions). This skill **deepens** them when an
interview is booked, or writes them when they are missing.

## Goal

Follow "Write shared knowledge once" in the conventions.

1. **Study notes** go into the shared topics, `<data>/knowledge/<id>.md`
   (`<plugin>/templates/knowledge-topic.md`): deepen the 5–8 that matter most
   for this round. After reading, the user can explain each without searching:
   definition, how it works (stages or parts and the technique at each),
   common mistakes, evidence or "no work evidence", what not to claim. They
   serve every later job too.
2. **`study-guide.md`** (`<plugin>/templates/study-guide.md`): what is
   specific to this job: priorities, why each topic matters here, the plan.
3. **`interview.md`** (`<plugin>/templates/interview.md`):
   - Process: the rounds, what each tests and what to prepare, mapped to the
     topics.
   - Common questions: the link to the shared answers, plus the blocks that
     differ for this company and round.
   - Role questions: one per priority topic, plus questions the round is
     likely to ask.
   - Questions to ask them.

Outlines are short nested bullets with a "Do not say" line where overclaiming
is likely. No scripts to memorise.

## The question bank

The common questions come from `<plugin>/references/interview-questions.md`.
The user may change the list in `<data>/profile/interview/common-questions.md`
(same format: same `id` replaces, new `id` adds, `remove: [ids]` in the front
matter drops). When the user asks to add, change or drop a common question for
all jobs, edit that file, never the plugin's.

## Find the job

1. The job the user named, through `<data>/jobs/index.json` (prefer the job ID).
2. Otherwise the only job with `status: interview`.
3. Still unclear: ask once. Do not guess.

## Read

1. The job's `job.yml`, `jd.md`, `README.md` (Decision Card), `analysis.md`,
   `notes.md`, `study-guide.md` and `interview.md` (older jobs:
   `study-plan.md`, `interview-prep.md`).
2. The company profile: Hiring intel rows for `*` and for this job ID.
3. `<data>/profile/work-history/*.md`: evidence and the "Why I left" notes.
4. Standard references of the field for the study notes. Summarise; never
   invent personal experience.

## Writing rules

- Pick the 5–8 topics from the must-haves. Skip weak nice-to-haves.
- Reuse a topic before writing one; nothing job-specific goes into a topic.
- About half a page to one page per topic.
- A good topic names the stages or parts and the technique at each one, not
  only a list of tool names.
- STAR stories come only from work history. For a gap, write "study the
  concept; no work evidence".
- "Why are you leaving" and "why this company" come from work history and the
  JD. Never invent.

## Where facts go

| Kind | Place |
|---|---|
| Process, pay band, benefits, hiring note | Company profile, Hiring intel |
| Salary floor, what was said, how a round felt | Job `notes.md` |
| Knowledge that holds for any job | `knowledge/<id>.md` |
| Outlines that hold for any job | `profile/interview/common-answers.md` |
| Priorities and plan for this job | Job `study-guide.md` |
| Questions and outlines for this job | Job `interview.md` |

If the user only shares intel, merge it and rebuild the index. Refresh the pack
only when the job is `interview` or the user asks.

## Save

1. Write the topics, `study-guide.md` and `interview.md`; run
   `career format --write`.
2. Update `next_step` in `job.yml`, and `notes.md` with new rounds.
3. Keep the agent brief in `notes.md` current.
4. Merge new Hiring intel.
5. Update the job's `README.md` (status, next step, process, prep links; see
   "Job overview" in the conventions).
6. Save: `career save "<what changed>"` (rebuilds the index, commits and pushes; see "Saving work" in the conventions).

## Reply

Return `interview.md` and the study notes, not a link. If you only merged intel, confirm in one or
two lines with the scope and the job ID.
