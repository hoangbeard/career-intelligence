# Career workspace

This repository is a private **career-intelligence** workspace: one person's job
search and career records. The workflows, templates and rules live in the
[career-intelligence plugin](https://github.com/hoangbeard/career-intelligence),
not here.

## For agents

1. The career-intelligence plugin must be installed in your harness (Claude
   Code, Codex or Cursor). If its skills are not available, tell the user how
   to install it (see the plugin README) and stop.
2. Read the plugin's `references/conventions.md` before any task. It defines
   the data layout, evidence rules, output rules and how to save.
3. Then read `instructions.md` (the user's lasting preferences) and
   `memory.md` (durable facts) in this repository.
4. Save every change with `career save "<what changed>"`.

Only data lives here. Never copy plugin files (skills, scripts, templates)
into this repository.
