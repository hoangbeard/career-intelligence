---
name: offer-review
description: "Analyse a job offer, compare it with the target and other options, plan the negotiation, and record the decision. Use when the user receives, negotiates, accepts or declines an offer."
---

# Skill: Offer review

> Follow `<plugin>/references/conventions.md` (read it once per session).
> `<plugin>` is two folders above this file; `career` is the plugin CLI.

## Find the job

Resolve the job through `<data>/jobs/index.json`. Set `status: offer` when the
offer arrives (update `status_changed_at`).

## Read

- The offer as received. Save the document in the job's `files/` (for
  example `offer-YYYY-MM-DD.pdf`) or the text in `messages/`.
- `README.md` and `analysis.md`, `notes.md` (floor, target, what was already said), the company
  Hiring intel and the career profile.
- Other active jobs in `interview` or `offer`, from `jobs/index.json`.

## Analyse

Write `offer.md` in the job folder from `<plugin>/templates/offer.md`:

1. **Terms:** title, level, start date, base, bonus, equity with vesting,
   benefits, work mode, probation, notice period, non-compete or other
   restrictive clauses. Mark anything missing or vague.
2. **Total package per year** in the profile `currency`, with the
   assumptions used.
3. **Against the user's numbers:** floor, target and the current package, if
   the profile or notes have them.
4. **Against the market** (the `compensation-analysis` skill), labelled
   `Estimated` when not sourced.
5. **Did the role change?** Compare title, scope and level with the JD and the
   interviews.
6. **Risks:** contract clauses, team or company signals from the process.
7. **Other options:** how it ranks against other active jobs. Use
   the `compare-jobs` skill if there are two or more offers.

## Negotiate

- What to ask for, in priority order, with the reason for each.
- A realistic counter-offer range.
- Non-salary items: start date, title, remote days, training budget, equity.
- A short script for the call and a written follow-up. Draft messages with
  the `recruiter-reply` skill.

Never reveal the user's floor or other offers' details unless the user decides
to.

## Decide

End with one recommendation: `Accept`, `Negotiate`, `Wait` (with what to wait
for) or `Decline`, and the next action with a date.

## Save

1. `offer.md`, and the offer in `files/` or `messages/`.
2. Pay and benefit facts from the offer: company Hiring intel, scoped to the
   job.
3. When the user confirms that the final answer was sent: `status: accepted` or
   `declined`, `status_changed_at`, `status_history`, reason in `notes.md`. If accepted, offer to close other active jobs politely.
4. Update the job's `README.md` (status, next step, offer review link; see
   "Job overview" in the conventions).
5. Save: `career save "<what changed>"` (rebuilds the index, commits and pushes; see "Saving work" in the conventions).
