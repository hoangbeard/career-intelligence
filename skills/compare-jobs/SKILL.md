---
name: compare-jobs
description: "Compare and rank several jobs and recommend one. Use when the user asks to compare, rank or choose between jobs or offers."
---

# Skill: Compare jobs

> Follow `<plugin>/references/conventions.md` (read it once per session).
> `<plugin>` is two folders above this file; `career` is the plugin CLI.

A cross-job report. It does not belong to one job folder.

## Output

Use `<plugin>/templates/comparison.md`. Save to
`<data>/reports/comparison-YYYY-MM-<topic>.md`. Never save it inside
`jobs/`.

## Pick the jobs

1. Resolve each job through `<data>/jobs/index.json` (prefer the job ID). Do not
   guess from a similar name.
2. Read `job.yml` first, then `README.md` (the Decision Card) and
   `analysis.md`. Open `jd.md` or `notes.md`
   only when needed.
3. If the user gives a filter (month, domain, status…), filter `jobs/index.json`.
4. Include jobs in `following` and jobs with `Needs Info`. `Needs Info` means
   worth chasing; never rank it with `Skip`.

## Ranking order

1. Career Acceleration toward the profile's target roles.
2. Overall Match.
3. Pay (keep facts and `Estimated` apart).
4. Risk.

## Content

- Scores in tables. State assumptions and open points.
- Separate facts from inference.
- If the role mix differs a lot between jobs, show it as its own row.
- End with **one** clear decision and the next action for it.

## Save

The comparison does not change any `job.yml`. Update it only if the
user decides to change a job's `status` or `priority`, and then update that
job's `README.md` too.

Then save: `career save "<what changed>"` (rebuilds the index, commits and pushes; see "Saving work" in the conventions).
