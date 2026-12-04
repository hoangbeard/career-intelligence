# Changelog

## 2.1.0 — 2026-12-04

- New `career verify-cv <job folder>`: checks a tailored CV against the work
  history in code. Errors: an employer with no work-history file, a title not
  held, dates outside the employment, a number the history does not back (or
  backs only for other words), more years of experience than the history
  spans, a `Confidential:` line copied into the CV. Warnings: named standards
  and years in neither the history nor the JD. `--strict` fails on warnings.
- `career export-cv` runs the check first and stops on errors
  (`--no-verify` only after the user confirms the claim).
- Work-history files take optional `aliases` for other names of an employer.

## 2.0.0 — 2026-12-03

The skeleton becomes a plugin for Claude Code, Codex and Cursor.

- Install from this repository as a marketplace; updates arrive through the
  harness instead of `git merge upstream/main`.
- Your data lives in your own private **workspace** repository, marked by
  `.career-intelligence.json`. `career init` creates it from an empty repo.
- One CLI, `career <command>`, replaces the separate script calls.
- Skills move to `skills/<name>/SKILL.md` (Agent Skills format); the generated
  per-harness wrappers are gone.
- Shared rules move from `AGENTS.md` to `references/conventions.md`.
- The PDF tools install into `~/.cache/career-intelligence/` so plugin updates
  keep them.
- `career migrate` turns an old private instance into a workspace.
- Removed: `scripts/create-instance.sh`, `scripts/sync_wrappers.py`.
