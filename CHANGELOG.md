# Changelog

## 1.6.0 — 2026-12-30

- **`career export-cv <job> --role CloudSecurity`** shortens only the role part
  of the PDF name: the rest comes from `cv_file_pattern` and `job.yml`, also
  when `cv_pdf` already has a name. `--name` still replaces the whole name;
  using both is an error.
- **`declined` and `skipped` no longer overlap.** `declined`: someone invited
  you and you have sent them a refusal. `skipped`: you dropped the job without
  refusing anyone, or the posting closed. A decision or a draft does not change
  the status; your confirmation that the message was sent does. Scores and
  recommendations never set it. The values and your data stay the same, so
  there is nothing to migrate. Jobs you closed earlier may use `declined` in
  the old, wider sense: to review them, ask your agent to go through your
  declined jobs and correct the ones where you never sent a refusal.

## 1.5.0 — 2026-12-30

- **Past interview rounds have a place.** Tell your agent how an interview went
  and it writes a record of the round in the job's `messages/` (what was asked,
  what you answered) and, if you want, a private review with better answers.
  "Past rounds" in `interview.md` links both, so you can reread them from the
  Interview tab. Weak answers go into the preparation for the next round.
- **"What you told them" in `interview.md`.** One table of what the employer
  already heard: pay, notice period, language level, location and form answers,
  with when and where, the latest value marked, and a "Not claimed" list. It is
  refreshed when you confirm that a message or application was sent, and never
  holds your private floor or scores.
- **`career format` keeps both sections in place.** They are optional: older
  interview files stay valid and there is nothing to migrate.
- **A message or round record opened in the web UI** shows its subject, date and
  person, not only the file name.
- **The demo workspace** now has a job in the interview stage with one past
  round.

## 1.4.0 — 2026-12-18

- **`jd.md` keeps the posting word for word.** It now has two parts: a short
  "Job at a glance" (facts from the JD and `job.yml`, nothing estimated; pay is
  the JD's wording or "Not stated") and "Original job description", the
  employer's text with its own language, order and section titles, between
  `<!-- jd:original:start -->` and `<!-- jd:original:end -->` with a source
  line. Only the layout may become Markdown: no translating, summarising,
  merging or added notes. Role mix, estimates and warnings stay in
  `analysis.md` and `notes.md`. The `jd-pipeline` skill, the conventions and
  the template say so. Not saving the original file stays as it was.
- **`career format` never changes the original posting.** For a `jd.md` with
  the markers it tidies only "Job at a glance".
- **Soft checks.** `career status` and `career index --check` warn about a
  `jd.md` with no `jd:original` block, markers that do not pair up, or an
  empty or very short original. They do not fail. `career migrate` does not
  rewrite any `jd.md` and lists those jobs; restore them by hand.
- **The web UI's Job description tab** and `career show <job> jd` show the two
  parts apart: the glance on top, then the posting with its source. A `jd.md`
  from before the markers is still shown as it is, with a note.
- **The demo workspace** has its JD in the new format.

## 1.3.1 — 2026-12-16

- **A contact whose name is not in Latin letters gets a tab.** A name such as
  李伟 or Анна was dropped, so its messages had no contact.

## 1.3.0 — 2026-12-16

- **The web UI's Messages tab has one tab per contact.** When several people
  write about the same job, each has their own timeline and you still see who
  they all were. The person in `contact_person` comes first, marked as the main
  contact you work with; "All" shows everyone together.
- **Messages can name their contact** with `to:` or `contact:` in the front
  matter. Older files are matched by sender and file name; nothing to migrate.
- **The demo workspace** has a job that three made-up recruiters wrote about.

## 1.2.1 — 2026-12-11

- **A new workspace grants no permissions.** `career init` no longer allows
  `career`, web search, web fetch or reading plugin files in
  `.claude/settings.json`; Claude Code asks you instead. An existing workspace
  keeps its file: delete the `permissions` block there if you do not want it.
- **Ready for the plugin added on claude.ai.** `career init` writes
  `.claude/settings.json` only when the plugin came from this repository's
  marketplace, so another copy does not add it a second time. If you switch
  to the claude.ai copy, remove `extraKnownMarketplaces` and `enabledPlugins`
  for career-intelligence from that file in your workspace.
- **`career` in your terminal finds the claude.ai copy.** If you installed the
  command before, run `career install-cli` once from the new copy.
- **Privacy policy** in `PRIVACY.md`: what the plugin handles, where it goes
  and how to delete it.
- **README** lists everything the plugin runs, downloads and sends, adds help
  for common problems, and no longer says `career` is on the PATH in Claude
  Code.

## 1.2.0 — 2026-12-10

- **No more `bin/` folder**, which the claude.ai plugin directory refuses.
  Claude Code no longer puts `career` on the agent's PATH: agents run
  `python3 <plugin>/scripts/career.py`, as they already do in the other
  harnesses, so Claude Code may ask you to allow that command. A `career`
  added to your own terminal with `career install-cli` keeps working.

## 1.1.1 — 2026-12-10

- **The CV preview in `career ui` no longer flashes.** The dashboard redrew the
  whole page each time its window got focus. It now redraws only when a file
  changed, and no longer prints `BrokenPipeError` when the browser drops a
  request.
- **The CV preview fits a narrow window.** The pages shrink to the frame instead
  of being cut off on both sides. Line and page breaks stay as in the PDF.

## 1.1.0 — 2026-12-07

- **Cloud sessions reach the default branch by themselves.** Cloud agents work
  on their own branch (`claude/...`, `codex/...`, `cursor/...`) and may only
  push that branch. `career save` on such a branch now merges the default
  branch in before it pushes (with the same index and job ID fixes as a
  rebase), and pushes a branch that has no upstream yet instead of keeping the
  commit local. A conflict with the default branch no longer blocks the save:
  the branch is pushed and save says what to merge.
- **`career merge <ref>`** merges an agent branch into the current branch,
  rebuilding the index and renumbering a job ID that the default branch took
  first. Any other conflict changes nothing.
- **`.github/workflows/career-sync.yml`** in the workspace runs `career merge`
  each time an agent branch is pushed, so the laptop, `career ui` and new
  sessions see the work without a pull request; merged branches are deleted 14
  days after their last commit. `career init` adds it; in an existing
  workspace run `career migrate --write`, then save and push it. Later
  versions update it through `career migrate` unless you edited it.

## 1.0.0 — 2026-12-06

First public release, in the Claude Code, Codex and Cursor marketplaces (Oh My Pi
reads the Claude Code catalog). The version numbering restarts here: everything
below this entry is the history from before the plugin went public, under its
old 0.x to 3.x numbers. The features are those of 3.9.0.

- **Upgrading from 3.x.** Update the plugin through your harness. Your workspace
  data needs no change: `career migrate` follows the data schema (now 6), not the
  plugin version.
- **`career install-cli`.** The launcher now runs the most recently installed
  plugin copy instead of the highest version number, so a leftover 3.x copy in a
  cache no longer outranks 1.0.0. A launcher written by an earlier version keeps
  choosing the highest number, and running `career install-cli` through it
  writes the old launcher again. Replace it once from the 1.0.0 copy by naming
  that copy (Claude Code path shown; use the plugin folder of your harness):

  ```bash
  CAREER_INTELLIGENCE_PLUGIN="$HOME/.claude/plugins/cache/career-intelligence/career-intelligence/1.0.0" career install-cli
  ```

  Then `career paths` should print that folder as `plugin root`. Users who
  never ran `career install-cli` are not affected.

> Entries below are the history before the first public release (0.x to 3.x).

## 3.9.0 — 2026-12-06

- **Oh My Pi.** The plugin now installs in [Oh My Pi](https://github.com/can1357/oh-my-pi)
  (`omp plugin marketplace add hoangbeard/career-intelligence`). Oh My Pi reads
  the Claude Code catalog and skills as they are; a small extension
  (`extensions/omp.ts`, declared in `package.json`) gives it the same
  session-start status that Claude Code gets from a hook.
- **`career install-cli`** also finds the copy installed by Oh My Pi.
- **Cursor.** The README says how to test the plugin locally and what to check.

## 3.8.0 — 2026-12-06

- **Web UI shell.** The header (breadcrumbs, title, subtitle, page actions) and
  the footer (plugin, version, repository, license, author) stay fixed on every
  page; only the page body scrolls. Headings no longer sit inside the content.
- **Sidebar.** A button at its foot (or `[`) shrinks it to icons only and back;
  the choice is remembered.

## 3.7.1 — 2026-12-05

- **Dashboard.** Active pipeline comes before Needs attention and Activity,
  and those two cards end at the same line (and no longer run off a narrow
  screen). Everything on "Where you stand"
  opens the Jobs page filtered to what it counts (status, target role, open
  jobs, month, application date, best match first); the filters live in the
  address, `#/jobs?show=open&month=&applied=&role=&sort=`.
- **Page footer.** Plugin name and version, repository, license and author,
  read from the plugin manifest.

## 3.7.0 — 2026-12-05

- **Writing style.** A new `writing-style` skill learns how the user writes to
  recruiters and employers (greeting, forms of address, structure, tone,
  phrases, length, signature) from the messages they sent and the edits they
  made to drafts, and keeps it in `profile/writing-style.md` (new template
  `writing-style.md`). `recruiter-reply` and every other drafted message
  follow it for wording; when a sent message differs from the draft, the edit
  is recorded so the next draft is closer.
- **Lifecycle branches.** Declined, Rejected and Skipped now branch off at the
  furthest stage a job really reached, drawn below the stepper in the web UI
  and as the path taken in `career show` (`✓ Analyzed → ✕ Declined`). Before,
  a declined job showed Applied, Interview and Offer as done. Jobs without a
  history no longer count `interview.md` (written for every job as
  preparation) as an interview, and an analysis written after the
  application no longer dates the first stage.

## 3.6.0 — 2026-12-05

- **Shared knowledge.** Topics (SAST, incident response, ...) are written once
  in `knowledge/<id>.md` and linked from each job's study guide and interview
  file; outlines to common questions are written once in
  `profile/interview/common-answers.md` and merged into every Interview tab,
  where a job block with the same id wins. `career index` writes
  `knowledge/README.md`. New templates `knowledge-topic.md` and
  `common-answers.md`; the study guide template now links topics instead of
  defining them.
- **Messages timeline.** The Messages tab shows chat bubbles on a timeline,
  newest first, each folded until opened. Message files take a small front
  matter (date, direction, channel); older files are read from their names.
- **One layout for job documents.** `career format [--write|--check]` gives
  `jd.md`, `analysis.md`, `notes.md` and `interview.md` the same headings and
  lists in every job, without changing words.

## 3.5.0 — 2026-12-04

- **Job lifecycle.** Every job walks Analyzed → Applied → Interview → Offer →
  Accepted (Following is the first stage, Declined ends the last). Rejected
  and Skipped stop after the furthest stage reached. The web UI shows it as a
  stepper on each job, `career show` and the Markdown view as one line. A new
  `status_history` in job.yml dates each step; older jobs are read from their
  files.
- **Fixed job tabs:** Overview, Job description, Analysis, CV, Study guide,
  Interview, Offer (once there is one), Messages, Notes, Data. Empty tabs say
  what to ask the agent. `career show <job> study|interview` print them.
- **Study guide** (`study-guide.md`, was `study-plan.md`): core concepts of the
  role family, terms of this job, what to review by priority, and
  self-check questions, with stable topic ids for future courses and labs.
  The JD pipeline writes it for every job worth applying to.
- **Interview** (`interview.md`, was `interview-prep.md`): the common questions
  from `references/interview-questions.md` (12 questions, each with what it
  checks, how to outline the answer and what not to say), changeable per user
  in `profile/interview/common-questions.md`, then role questions from the
  study guide. `career migrate --write` renames the old files and their links.
- **Web UI redesign.** One page frame for every page (title, subtitle,
  actions, titled sections, toolbars). Dashboard: where you stand, funnel with
  conversion, needs attention (blockers and due dates), active pipeline board,
  monthly activity, fit by domain. Jobs grouped under clear status headings,
  closed groups folded. Companies as a table with filters; a company page
  without the duplicated name and with a readable job list. Job page: company
  name links to its profile, Posting and Apply buttons top right (no
  duplicates), the README header and its file table hidden (the tabs replace
  them), a Links card. Profile with tabs: Overview, Work history (a timeline,
  no horizontal scroll), Preferences (`career-profile.md`), Files (the other
  folders in `profile/`). Sidebar without the status list; counts aligned.
- Tables with an empty header row (`| | |`) render as label and value.
- **Reports by kind:** `comparison-*` and `activity-*` (a period's job search
  activity, e.g. for an unemployment office), grouped in `reports/README.md`
  and the web UI. Personal projects belong in `profile/projects/`.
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
