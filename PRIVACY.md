# Privacy policy

This policy covers the career-intelligence plugin. Last updated: 11 December
2026.

## In short

- The plugin has no server, no account, no analytics and no telemetry. Its
  author does not receive your data.
- Your data is plain files in a folder and git repository that you control.
- Your AI provider reads what the agent reads, and your git remote receives
  what you save.

## What the plugin handles

It works with what you give it: your CV or LinkedIn export, work history,
career targets and pay, job descriptions, messages with recruiters (including
their names and contact details), offers, interview notes, and your photo if
you use the photo CV template.

From these it writes your workspace files: your profile, one folder per job,
company research, tailored CVs, a writing-style profile learned from messages
you sent, and `memory.md` and `instructions.md` with facts and preferences you
stated. The agent reads them in later sessions. You can read, edit or delete
any of them. The skills do not read Claude's memory or your past chats.

The data is used only to do what you ask: score jobs, write CVs and messages,
prepare interviews and review offers.

## Where your data goes

| Recipient | What it receives | When |
|---|---|---|
| Your AI provider (for example Anthropic, OpenAI or Cursor), under its own terms | Whatever the agent reads, including workspace files and files you attach | While you use the agent |
| The git remote of your workspace, if it has one | Your workspace files and their history | `career save`, which the skills run after they change data |
| Websites and search services that your agent uses | Search terms such as company names and job titles, and the job links you share | When the agent opens a job posting or researches a company |
| GitHub Actions in your repository | A copy of your workspace for the run | When the `career-sync` workflow merges a cloud agent's branch |

Two things download without sending your data: `career setup-pdf` gets Python
packages from PyPI and Chromium from Playwright's servers, and the
`career-sync` workflow gets this plugin from GitHub. The session-start status
runs `git pull` from your own remote.

The author does not sell or share your data, because the author never has it.

## Storage and retention

- Workspace files stay until you delete them. Git history keeps earlier
  versions; to remove something for good, rewrite the history or delete the
  repository, on your machine and on the remote.
- Outside the workspace, the plugin writes only tools, when you ask for them:
  the PDF tools (`career setup-pdf`) and the `career` command for your terminal
  (`career install-cli`).
- Removing the plugin leaves your workspace as it is.
- Your AI provider and your git host keep data according to their own
  policies.

## Your choices

- Keep the workspace repository private.
- Without a git remote, `career save` only commits on your machine.
- Delete `.github/workflows/career-sync.yml` if you do not want the workflow.
- Other people's details, such as a recruiter's name, are in your files too.
  Handle them as the law where you live requires.

## Age

The plugin is a job search tool for adults. It is not meant for people under 18.

## Contact and changes

Questions about this policy:
[open an issue](https://github.com/hoangbeard/career-intelligence/issues), without
personal data in it. Security problems: report them privately, as described in
[SECURITY.md](SECURITY.md). Changes to this policy are listed in
[CHANGELOG.md](CHANGELOG.md).
