![Career Intelligence logo](assets/logo.svg)

# career-intelligence

> A plugin for Claude Code, Codex, Cursor and Oh My Pi that runs your job search and
> keeps your career records in **your own private git repository**. Analyse
> job descriptions and companies, score fit against your verified work
> history, tailor CVs, prepare interviews, answer recruiters and review offers.

[![ci](https://github.com/hoangbeard/career-intelligence/actions/workflows/ci.yml/badge.svg)](https://github.com/hoangbeard/career-intelligence/actions/workflows/ci.yml)
[![security](https://github.com/hoangbeard/career-intelligence/actions/workflows/security.yml/badge.svg)](https://github.com/hoangbeard/career-intelligence/actions/workflows/security.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

## Why

A job search produces scattered material: job descriptions, recruiter chats,
company research, CV versions, interview notes, offers. Chat assistants forget
it between sessions and score jobs against a vague idea of you.

career-intelligence gives the AI subscription you already pay for a fixed
method and a fixed place for everything:

- **Decision first.** Each job gets a short Decision Card with scores, risks,
  company research and one recommendation.
- **Scored against you.** Fit comes only from your verified work history and
  your own targets. Skills never invent experience and never copy confidential
  employer details into a CV, and `career verify-cv` checks every CV against
  the work history in code before it is exported.
- **A career record, not just a tracker.** Every job, company, conversation,
  CV sent, rejection and offer is a plain Markdown/YAML file with git history.
  Years later you can still see what you applied for, what you said and why.
- **Your data stays yours.** The plugin holds only tools. Your data lives in a
  private repository you own; open it on your laptop, in a cloud agent or on
  your phone.

## How it works

```mermaid
flowchart LR
  P[career-intelligence plugin<br/>skills, templates, CLI] -- installed in --> H[Claude Code / Codex / Cursor / Oh My Pi]
  H -- opens --> W[your private repo<br/>the workspace]
  W --> J[jobs/company/YYYY-MM-role/<br/>Decision Card, JD, CV, notes]
  W --> C[jobs/company/README.md<br/>research, hiring intel]
  W --> I[jobs/README.md, jobs/index.json<br/>every job by status]
  W --> V[career ui / career show<br/>dashboard and terminal views]
```

1. Install the plugin once in your harness.
2. Create an empty **private** repository and open it with the harness.
3. Say **"set me up"**. The plugin turns the repo into a workspace, asks a few
   questions (language, target roles, role mix, pay) and builds your work
   history from your CV.
4. Paste a job link, attach a JD or a recruiter message and say **"analyze
   this JD"**. You get the Decision Card, a tailored CV (Markdown and PDF), and
   everything is committed and pushed.
5. See everything at a glance: `career ui` opens a local dashboard, and
   `career show <JOB-ID>` prints one job in the terminal.

Plugin updates bring new skills; your data never mixes with the plugin.

## Install

### Claude Code

```text
/plugin install career-intelligence --marketplace hoangbeard/career-intelligence
```

Or in two steps: `/plugin marketplace add hoangbeard/career-intelligence`, then
`/plugin install career-intelligence@career-intelligence`. Update with
`/plugin marketplace update career-intelligence`.

For **Claude Code on the web and the mobile app**, add the plugin to your
claude.ai account (Customize → Plugins) so cloud sessions load it, and give the
environment network access to the job sites you use.

#### Cloud sessions and branches

A cloud agent works on its own branch (`claude/...`, `codex/...`, `cursor/...`)
and may only push that branch. The workspace handles this for you:

- `career save` on such a branch pushes it and first merges the default branch
  in, so the branch always holds the latest data.
- The workflow `.github/workflows/career-sync.yml` (added by `career init`, or
  `career migrate --write` in an older workspace) merges each pushed agent
  branch into the default branch within a minute, so your laptop, `career ui`
  and the next session see the work. Branches stay 14 days after their last
  commit, then a weekly run deletes them. Commit the workflow; it needs GitHub
  Actions enabled and a default branch that the Actions bot may push to (no
  branch protection that requires pull requests).
- On your own machine, work on the default branch and save; no feature branch
  is needed for data.
- To continue a job later, start a **new** session and name the job ID ("add the
  salary the recruiter sent to JOB-2026-014"). Everything about the job is in
  its folder, and a new session starts from the latest data. Resume an old
  session only to finish what it was doing; its save merges the newer data in.

### Codex

```bash
codex plugin marketplace add hoangbeard/career-intelligence
```

Then open `codex`, run `/plugins` and install **Career Intelligence**. Update
with `codex plugin marketplace upgrade career-intelligence`.

### Cursor

Add the plugin from the Cursor marketplace, or test it locally. Cursor reads
local plugins from `~/.cursor/plugins/local`; a symlink to a clone elsewhere is
skipped, so copy the files in:

```bash
git clone https://github.com/hoangbeard/career-intelligence ~/.cursor/plugins/local/career-intelligence
```

Restart Cursor (or run **Developer: Reload Window**), open **Customize** and
check that the career-intelligence skills and the `career-intelligence` rule
are listed. Update with `git -C ~/.cursor/plugins/local/career-intelligence pull`
and reload. If the marketplace copy is installed too, remove one of them: Cursor
loads both.

Cursor has no session-start hook, so the always-on rule in `rules/` does that
job: it makes the agent run `career status --session-start` when the open
folder is a career workspace.

### Oh My Pi

[Oh My Pi](https://github.com/can1357/oh-my-pi) (`omp`) reads the Claude Code
catalog, so it installs the same way:

```bash
omp plugin marketplace add hoangbeard/career-intelligence
omp plugin install career-intelligence@career-intelligence
```

Or from inside `omp`: `/marketplace add hoangbeard/career-intelligence`, then
`/marketplace install career-intelligence@career-intelligence`. Run
`/reload-plugins` to load the skills in the open session, and restart `omp` once
so the session-start extension (`extensions/omp.ts`) loads. Update with
`omp plugin upgrade career-intelligence@career-intelligence`.

To try a clone without installing it, point `omp` at the extension for one run:
`omp -e <clone>/extensions/omp.ts`.

### Any other agent

The skills follow the open Agent Skills format (`skills/<name>/SKILL.md`), and
the CLI is plain Python. Point your agent at `references/conventions.md` and
`skills/`.

## Start a workspace

```bash
gh repo create my-career --private --clone && cd my-career
```

Open the folder with your agent and say "set me up". It runs `career init`,
which adds:

```text
my-career/
├── .career-intelligence.json   # marks the workspace
├── AGENTS.md, CLAUDE.md        # tell any agent to use this plugin
├── profile/career-profile.md   # targets, role mix, language, pay
├── profile/work-history/*.md   # the only evidence source
├── profile/writing-style.md    # your voice in messages, learned from what you sent
├── jobs/README.md, index.json  # generated: every job by status
├── jobs/<company>/README.md    # the company: research, hiring intel
├── jobs/<company>/YYYY-MM-<role>/   # one job, see below
├── knowledge/                  # topics written once, linked by every job
├── reports/                    # comparisons across jobs
├── instructions.md             # your lasting preferences
├── memory.md                   # facts agents keep across sessions
└── README.md                   # generated: what is here, links, how to use it
```

One job keeps only what is needed, and opens on GitHub at its README:

```text
jobs/acme/2026-11-cloud-security-lead/
├── README.md      # overview and Decision Card (open this first)
├── jd.md          # the job at a glance, then the posting word for word
├── job.yml        # status, scores, links, contacts, next step
├── analysis.md    # the evidence behind the scores
├── notes.md       # your private notes and the agent brief
├── study-guide.md # topics to review for this role, linked from knowledge/
├── interview.md   # rounds, what you told them, job-specific questions; shared answers are merged in
└── cv/            # cv.md and the exported PDF
```

`messages/`, `files/` and `offer.md` appear when they are needed. Generated files start with a "Generated by `career index`" line; delete
that line and the file is yours, never overwritten.

If you installed the plugin from this repository's marketplace, it also adds
`.claude/settings.json` that points Claude Code there, so a fresh clone on
another machine offers the plugin. The file grants no permissions. A plugin
added on claude.ai follows your account and needs no such file.

## See your search

The agent runs the plugin's scripts for you. For your own terminal,
ask the agent once to run `career install-cli` (or run
`python3 <plugin>/scripts/career.py install-cli`): it adds a `career` command
to `~/.local/bin` that always uses the newest installed plugin. Then, in your
workspace:

```bash
career ui                 # dashboard on http://127.0.0.1:8765 (this machine only)
career show JOB-2026-007  # one job in the terminal: status, scores, next step, Decision Card
career status             # pipeline and open jobs with their next steps
```

The dashboard shows the pipeline, scores, next steps, and every job with its
Decision Card, JD, analysis, CV (PDF) and messages, plus the companies,
profile and reports. Press `/` to search, `g j` for jobs, `t` to switch light, dark or system theme.
The terminal views use the same labels, colours and score bands. In a chat
("show job 7", "show status") the agent replies with the same view as
Markdown (`--markdown`), so it reads the same in Claude Code, Codex, Cursor or Oh My Pi.
Inside Claude Code you can also type `! career show 7 --color` to print the
terminal view directly.

In the dashboard, the CV tab shows the CV exactly as it will print (same
template and page breaks), the PDF, and the Markdown. **Export PDF** checks the
CV against your work history, builds the PDF and saves it to the repository;
when the PDF already exists the button downloads it. This button is the only
thing in the dashboard that writes.

## What you can ask

| Ask your agent | Skill |
|---|---|
| "Set me up" | [`onboarding`](skills/onboarding/SKILL.md) |
| "Analyze this JD" (link, file, image or text) | [`jd-pipeline`](skills/jd-pipeline/SKILL.md) |
| "Research this company" | [`company-analysis`](skills/company-analysis/SKILL.md) |
| "Is this salary fair?" | [`compensation-analysis`](skills/compensation-analysis/SKILL.md) |
| "Compare these jobs" | [`compare-jobs`](skills/compare-jobs/SKILL.md) |
| "Prepare me for the interview" | [`interview-prep`](skills/interview-prep/SKILL.md) |
| "The interview went like this…", "Review my last round" | [`interview-prep`](skills/interview-prep/SKILL.md) |
| "Reply to this recruiter" | [`recruiter-reply`](skills/recruiter-reply/SKILL.md) |
| "Learn my writing style" | [`writing-style`](skills/writing-style/SKILL.md) |
| "Review this offer" | [`offer-review`](skills/offer-review/SKILL.md) |
| "Add my last job to my history" | [`work-history`](skills/work-history/SKILL.md) |
| "Export my CV to PDF" | [`export-cv`](skills/export-cv/SKILL.md) |

Supporting skills: [`job-evaluation`](skills/job-evaluation/SKILL.md) and
[`career-prioritization`](skills/career-prioritization/SKILL.md).

## The `career` CLI

Skills call one command; you rarely need it yourself. Agents run it as
`python3 <plugin>/scripts/career.py`; `career install-cli` adds `career` to
your own terminal.

| Command | Does |
|---|---|
| `career status` | Setup check, open jobs, next steps (runs at session start) |
| `career init` | Make the current repository a workspace |
| `career save "<message>"` | Rebuild the index, commit, sync and push, fixing index and job ID clashes |
| `career merge <ref>` | Merge an agent branch into the current branch, fixing the same clashes (the career-sync workflow runs it) |
| `career index [--check]` | Rebuild or check the generated READMEs and `jobs/index.json` |
| `career format [--write\|--check]` | Same headings and layout in every job document (dry run first) |
| `career next-id <YYYY>` | Next free job ID |
| `career renumber <job dir>` | Give a job a new ID |
| `career migrate [--write]` | Upgrade older data (dry run first) |
| `career verify-cv <job dir>` | Check a CV against the work history: employers, titles, dates, numbers, confidential details |
| `career export-cv <job dir> [--role ROLE] [--template photo]` | Check the CV, then export it to PDF with page previews (`--role` shortens the role in the file name, `photo` adds your avatar) |
| `career show <job> [section]` | One job in the terminal (`jd`, `analysis`, `notes`, `cv`, `data`) |
| `career ui [--port N]` | Local web dashboard |
| `career status --markdown`, `career show <job> --markdown` | The same views as Markdown, for chat replies |
| `career install-cli` | Add `career` to your own terminal (`~/.local/bin`); `--uninstall` removes it |
| `career setup-pdf` | Install the PDF tools once per machine (into `~/.cache/career-intelligence`) |

Python 3.10+ and git; nothing else, except the PDF export (locked packages and
Chromium, installed by `career setup-pdf`).

## Upgrading from a private instance

Before career-intelligence was a plugin, you used it through a full private
copy of this repository. Open that copy with the plugin installed and run:

```bash
career migrate            # dry run: lists what moves
career migrate --write    # removes the skeleton copy, moves data/ to the top, upgrades the layout
career save "Upgrade to the plugin workspace"
```

Your data and its history stay; the tools now come from the plugin.

## Try the demo

`examples/demo-data` is a fictional security engineer with one job in the
interview stage:

```bash
cp -R examples/demo-data /tmp/demo && cd /tmp/demo && git init -q
```

Open `/tmp/demo` with your agent and ask: "analyze the JD in
<plugin>/examples/jds/acme-fintech-cloud-security.md".

## What it runs, downloads and sends

| When | What happens | Network |
|---|---|---|
| A session starts | A hook runs `career status --session-start`, which shows open jobs and next steps. In a workspace with no unsaved changes it first runs `git pull --ff-only` | Your git remote |
| A skill changes your data | `career save` commits the workspace, syncs and pushes it | Your git remote |
| You share a job link or ask for research | The agent opens the page and searches the web with its own tools | The sites it visits |
| You set up a workspace | `career init` writes the files [listed above](#start-a-workspace), including the `career-sync` workflow | None |
| A cloud agent pushes its branch | The `career-sync` workflow, in your GitHub Actions, merges it into the default branch and pushes. A weekly run deletes merged agent branches older than 14 days | GitHub (it downloads this plugin) |
| You export a CV for the first time | `career setup-pdf` installs hash-locked Python packages and Chromium into your user cache. On Linux with root or passwordless sudo, it also installs the system libraries Chromium needs | PyPI, Playwright's servers, your system package mirror |
| You run `career ui` | A web server for the dashboard, on `127.0.0.1` only | None |
| You run `career install-cli` | Writes a `career` launcher to `~/.local/bin` | None |

There is no server of our own, no analytics and no telemetry.

## Privacy

- Keep your workspace repository private. It holds CVs, pay and conversations.
- This repository never stores personal data; `scripts/guard.py` (pre-commit
  and CI) refuses it. `examples/` is fictional.
- Agents send what they read to their model provider, and cloud agents copy
  your repository into their sandbox. Use them only if you accept that.

The full [privacy policy](PRIVACY.md) says what data the plugin handles, where
it goes and how to delete it.

## Help

Ask your agent for the status first ("show status"): it lists problems and the
command that fixes each one.

| Problem | Fix |
|---|---|
| The skills do not show up | Check that the plugin is enabled, then start a new session |
| No status when a session starts | Install Python 3.10 or newer, available as `python3` |
| The PDF export says the tools are missing | Run `career setup-pdf` once on that machine |
| A save cannot push | Run `git status` in the workspace and check your remote and sign-in |

Still stuck, or have an idea?
[Open an issue](https://github.com/hoangbeard/career-intelligence/issues),
without personal data in it. Report security problems privately, as described
in [SECURITY.md](SECURITY.md).

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md) to report a problem or send a change,
[`AGENTS.md`](AGENTS.md) for the layout and rules, and
[`CHANGELOG.md`](CHANGELOG.md) for releases.

## License

[MIT](LICENSE) © Pham Huy Hoang (HoangBeard)

The CV template embeds the Inter font by Rasmus Andersson, under the SIL Open
Font License 1.1 ([`scripts/cv/fonts/OFL.txt`](scripts/cv/fonts/OFL.txt)).
