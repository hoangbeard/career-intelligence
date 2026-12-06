---
name: compensation-analysis
description: "Extract or estimate pay and benefits, compare with the user's numbers, and prepare negotiation points. Use when a job mentions pay or the user asks about salary."
---

# Skill: Compensation analysis

> Follow `<plugin>/references/conventions.md` (read it once per session).
> `<plugin>` is two folders above this file; `career` is the plugin CLI.

Use when a JD or recruiter mentions pay or benefits, or the user asks about
salary. Use the profile `currency`. Convert other currencies and say so.

## Extract

Base salary or range, guaranteed extra months, performance bonus, signing
bonus, equity (options, RSU), insurance, retirement, training budget,
certification support, leave, remote policy, equipment, other benefits.
Include local items the market uses.

## Estimate when missing

Base the estimate on company type, seniority, domain scarcity, location,
market data and required experience. Label every estimate `Estimated` and give
the basis.

## Evaluation

| Component | Value | Quality |
|---|---|---|
| Base salary | | |
| Bonus | | |
| Equity | | |
| Insurance | | |
| Learning support | | |
| Flexibility | | |
| Total package (yearly) | | |

## Negotiation notes

Always give:

- the minimum acceptable range (from the profile floor, if set);
- a strong target range;
- questions for the recruiter;
- non-salary points to negotiate.

## Where facts go

- Ranges from public sources: **Public pay range** of the company file, with the
  level, source and date.
- Pay or benefit facts from the JD, the recruiter or the user: Hiring intel of
  the company file (`compensation` or `benefits`), scoped to the job unless
  clearly company-wide.
- The user's floor, target, walk-away point and what they already said: the
  job's `notes.md`. Never in Hiring intel, never in a message to a recruiter.
