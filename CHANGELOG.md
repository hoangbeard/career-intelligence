# Changelog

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
