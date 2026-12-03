---
name: onboarding
description: "Set up a new user: turn the open (usually empty, private) repository into a career workspace, fill the career profile from a few short questions, and build the work history from an existing CV or an interview. Use when the user says set me up or get started, or when the status reports no workspace, no profile front matter or an empty work history."
---

# Skill: Onboarding

> Follow `<plugin>/references/conventions.md` (read it once per session).
> `<plugin>` is two folders above this file; `career` is the plugin CLI.

Goal: the user answers a few questions and shares their history once. After
that, every other skill works.

## 1. Check the setup

Run `career status` and read its status.

- **No workspace yet** ("workspace: none"): the user opened the repository
  that will hold their career records, usually a new, empty private
  repository. Confirm in one line that this repository is the one, and that it
  is private (on GitHub: `gh repo view --json visibility`, when available).
  Never set up a workspace in a public repository: warn and stop. Then run
  `career init` at the repository top. It adds the folders, the profile
  template and the files that tell agents to use this plugin.
- **The folder is not a git repository**: run `git init -b main` first, and
  tell the user to add a private remote later so other devices see the data.
- **An old private instance** (status says "old private instance"): run
  `career migrate`, show the dry run, and apply it with `--write` only after
  the user agrees.
- Profile and work history already filled: tell the user, show the status,
  and only fix what they ask for.

## 2. Career profile

Ask in **one** short message. Accept partial answers; never guess.

1. Full name, as it should appear on a CV.
2. Language for reports and chat (for example `en`, `vi`).
3. Time zone (offset such as `+07:00`), currency, city and country.
4. Two to four target roles.
5. The work dimensions they care about and the target share of each (the
   **role mix**, for example "hands-on engineering 70 / governance 30").
6. Optional: pay floor and target, preferred and avoided company types.

Write `<data>/profile/career-profile.md` from `<plugin>/templates/career-profile.md`:
front matter first, then the sections. Leave a section as `-` when the user
did not answer. Keep the default Overall Match weights unless they change
them.

## 3. Work history

Offer two ways and let the user pick:

- **From a CV or LinkedIn export** (file, PDF, or pasted text). Draft one file
  per employer from `<plugin>/templates/work-history.md` with `verified: false`. Put
  every number, date and title exactly as written. Then go through the files
  with the user to fill gaps: what they did **not** do, depth of each skill,
  why they left. Mark confidential detail with `Confidential:`.
- **Interview**: follow the `work-history` skill, one employer at a time,
  most recent first. The last 5 years matter most.

Set `verified: true` on a file only after the user confirms it.

## 4. Personal rules (optional)

If the user states lasting preferences ("never suggest agencies", "keep CVs to
one page", "write recruiter replies in English"), put them in
`<data>/instructions.md`. Agents read it after the conventions. It cannot override
the evidence and honesty rules.

## 5. Save and next step

1. Save: `career save "Onboarding: profile and work history"`.
2. Run `career status` and show the result.
3. Tell the user what to do next: paste a job link, a JD or a recruiter
   message. They can do it from any device that opens this repo with an agent.
