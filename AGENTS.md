# career-intelligence: guide for agents working on the plugin

This repository is the **career-intelligence plugin**. It is public and holds
no personal data. People install it in Claude Code, Codex, Cursor or Oh My Pi and use it
in their own private workspace repository.

If you were sent here to *use* the plugin (analyse a job, update a CV), you are
in the wrong repository: open the user's workspace instead. The rules for that
work are in [`references/conventions.md`](references/conventions.md).

## Layout

| Path | Content |
|---|---|
| `skills/<name>/SKILL.md` | The workflows (Agent Skills format). One folder per skill. |
| `references/conventions.md` | The contract every skill relies on: data layout, evidence, output, saving |
| `templates/` | Output shapes; `templates/workspace/` is what `career init` writes |
| `scripts/career.py` | The one CLI (`career <command>`); other scripts are its subcommands |
| `scripts/lib/` | Shared code: paths, layout, flat YAML, git, jobs, snapshot (shared by the views), terminal styles |
| `scripts/ui/` | The web dashboard (`career ui`): static HTML, CSS and JS, no build step and no external requests |
| `hooks/session-start.json`, `hooks/codex-session-start.json` | Session-start status: hook JSON for Claude Code, plain text for Codex |
| `rules/career-intelligence.mdc` | Always-on rule for Cursor |
| `extensions/omp.ts`, `package.json` | Session-start status for Oh My Pi (`omp.extensions` entry point) |
| `.claude-plugin/`, `.codex-plugin/`, `.cursor-plugin/`, `.agents/plugins/` | Plugin manifests and marketplaces |
| `examples/` | Fictional demo workspace and JDs |
| `tests/` | `python3 -m unittest discover -s tests` |

## Rules

- **No personal data.** `scripts/guard.py` (pre-commit and CI) refuses a
  workspace marker or data folders. Examples use made-up people and companies.
- **One source per fact.** Workflow text lives in `skills/`, shared rules in
  `references/conventions.md`. Do not copy rules into skills or manifests.
- **Portable skills.** Refer to plugin files as `<plugin>/...` and to user
  data as `<data>/...`; run scripts as `career <command>`. Never use a
  harness-specific variable inside a skill.
- **Never hard-code** roles, ratios, languages or the user's name: they come
  from the user's career profile.
- **Scripts:** Python 3.10+, standard library only (the PDF export is the one
  exception, with locked packages in `requirements-pdf.txt`).
- **Versions:** `version` must be the same in `.claude-plugin/plugin.json`,
  `.codex-plugin/plugin.json` and `.cursor-plugin/plugin.json`. Bump it for
  every release; users only receive changes when it changes. Add a line to
  `CHANGELOG.md`. The tests check both. When the change reaches `main`, the
  `release` job in `ci.yml` creates the tag `v<version>` and the GitHub
  Release; do not push the tag by hand. Each workspace's `career-sync`
  workflow fetches the plugin at that tag.
- **Data format changes** need a step in `scripts/migrate.py` so existing
  workspaces upgrade with `career migrate`.

## Check before you commit

```bash
python3 -m unittest discover -s tests
python3 scripts/guard.py
CAREER_INTELLIGENCE_DATA=examples/demo-data python3 scripts/career.py index --check
```

With Claude Code installed, also run `claude plugin validate .`.
