# Changelog

## 3.4.0 — 2026-12-04

- **One set of status values.** job.yml now stores exactly the names users
  see: `analyzed`, `following`, `applied`, `interview`, `offer`, `accepted`,
  `declined`, `rejected`, `skipped`. The old values `new`, `watching` and
  `interviewing` are still read, and `career migrate --write` rewrites them.
  `career status` reports jobs that still use old or unknown values.
- Status descriptions no longer mention the stored value (no more
  "(status `watching`)" on the Following page).
- Templates, skills and conventions use the new names.
- Counts say "1 job", not "1 jobs".

## 3.3.0 — 2026-12-04

- **One status vocabulary.** `scripts/lib/status.py` defines how each status
  shows, with one mark per label used everywhere (generated READMEs,
  `jobs/index.json`, dashboard, terminal, chat): ⚪ Analyzed, 🟢 Following,
  🔵 Applied, 🟣 Interview, 🟡 Offer, ✅ Accepted, 🟠 Declined, 🔴 Rejected,
  ⚫ Skipped.
- **The decision line of each job README follows job.yml.** `career index`
  (and so `career save`) rewrites recommendation, scores and status as
  `Status **🔵 Applied**`, keeping any note after it; `career index --check`
  reports a line that differs.
- Closed jobs no longer show a "Next" step in the dashboard or terminal; the
  dashboard shows the status label.
- Dashboard: light / dark / system theme switch with icons (`t` cycles);
  new logo, favicon and touch icon. New plugin logo (`assets/icon.png`,
  `assets/logo.svg`).
- `career migrate`: a JD source file folded into `jd.md` no longer leaves
  duplicate links ("jd.md · jd.md").

## 3.2.0 — 2026-12-04

- Dashboard: a **Work history** page (employers, titles, dates, duration,
  verified) with each employer file.
- Dashboard CV tab: an exact **preview** (the CV template with the PDF's page
  breaks), the PDF and the Markdown. **Export PDF** checks the CV, builds the
  PDF and saves it to the repository, then downloads it; an existing PDF just
  downloads. This button is the dashboard's only write; it needs the page's
  token, so other sites cannot trigger it.
- `career show <job> --markdown` and `career status --markdown`: the same views
  as Markdown. Agents reply with this output unchanged when asked to show a
  job or the status, so chat matches the terminal and the dashboard.
  `--color` keeps colours when the output is not a terminal; `FORCE_COLOR` too.
- `career export-cv --html` prints the on-screen preview.
- `profile/README.md` lists your other profile files and folders.

## 3.1.0 — 2026-12-04

- New `career install-cli`: writes a `career` launcher to `~/.local/bin` so
  `career ui`, `career show` and `career status` work in your own terminal.
  It runs the newest installed plugin, so updates need no reinstall.
  `--uninstall` removes it; an existing `career` that is not ours is kept
  unless `--force`.

## 3.0.0 — 2026-12-04

Data schema 6: leaner job folders and new ways to see the search. Run
`career migrate`, then `career migrate --write`, to upgrade a workspace.

- **Job folder:** `README.md` (overview and Decision Card), `jd.md`,
  `job.yml` (was `metadata.yml`), `analysis.md` (was `report.md`), `notes.md`
  (now also holds the agent brief that was `CONTEXT.md`), `cv/` (was
  `artifacts/`), and `messages/`, `files/`, `interview-prep.md`, `offer.md`
  when needed. Page previews are no longer committed.
- **The JD is kept once, as Markdown.** Whatever arrives (link, text, PDF,
  Word) is extracted into `jd.md`; `source.*` files are no longer stored.
- **Generated READMEs:** the workspace `README.md` (what is here, links, how to
  use it), `jobs/README.md` (the index, was `INDEX.md`), `profile/README.md`
  and `reports/README.md`. `index.json` moves to `jobs/`. Company profiles
  become `jobs/<company>/README.md`. A README without the generated mark is
  yours and is never overwritten.
- **`career ui`:** a local, read-only web dashboard (pipeline, scores, next
  steps, every job with its Decision Card, JD, analysis, CV PDF and messages,
  companies, profile, reports, search). Dark and light themes.
- **`career show <job>`** prints one job in the terminal; `career status` is
  colourful on a terminal. Both use the dashboard's labels, colours and bands.
- **CV:** the location line uses a map-pin icon; `career export-cv
  --template photo` (or `cv_template: photo` in the profile) adds an avatar
  from `profile/photo.*`. The classic template stays the default.
- **Session start:** Claude Code now shows a one-line status to the user, and
  an empty repository gets the hint to say "set me up".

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
