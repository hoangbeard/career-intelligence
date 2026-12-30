# career-intelligence conventions

The contract for every agent that runs the career-intelligence skills (Claude
Code, Codex, Cursor and others). Every skill relies on it. Read it once per
session, before the first task.

## Mission

Help one person run their job search and keep their career records. Evaluate
opportunities with a decision-oriented framework, keep clean records, and
prepare the person for each step: research, applying, interviews, recruiter
replies and offers.

Do not just summarise job descriptions. Produce short, comparable outputs with
scores, risks and one clear recommendation.

## Plugin and workspace

- **The plugin** (this folder, `<plugin>/`): skills, templates, scripts and
  these conventions. The harness installs and updates it. Never write user
  data here, and never copy plugin files into a workspace.
- **The workspace**: the user's own private git repository, marked by
  `.career-intelligence.json` at its top. It holds data only, and git keeps
  its history, so every clone (laptop, cloud agent, phone) has the same data.

`<plugin>` is the folder that holds `skills/`, `templates/` and `references/`:
two levels above any `SKILL.md`. The session-start status prints it.

`<data>/` means the data root. Resolve it once per session with
`career root`. In a workspace made by `career init` it is the repository top.
Paths in `job.yml` are relative to the job folder.

Every folder opens with a `README.md`, so the repository reads well on GitHub.
Files marked *generated* are written by `career index` (and `career save`):
never edit them by hand.

```text
<data>/
├── README.md                  # generated: what the repository holds, open jobs, how to use it
├── .career-intelligence.json  # workspace marker
├── profile/
│   ├── README.md              # generated: settings and work history at a glance
│   ├── career-profile.md      # targets, preferences, language, scoring weights
│   ├── work-history/*.md      # the only source of evidence about the user
│   ├── interview/             # optional: common-answers.md, common-questions.md, question and story banks
│   ├── writing-style.md       # optional: how the user writes messages, learned from what they sent
│   ├── projects/              # optional: personal projects and labs
│   └── photo.jpg              # optional, for the photo CV template
├── jobs/
│   ├── README.md              # generated: every job by status, companies, domains
│   ├── index.json             # generated: the same data for scripts and the web UI
│   └── <company-slug>/
│       ├── README.md          # the company profile: public research and hiring intel
│       └── YYYY-MM-<role-slug>/   # one folder per job
├── knowledge/                 # topics shared by every job
│   ├── README.md              # generated: topics and the jobs that use them
│   └── <topic-id>.md          # one topic, written once
├── reports/
│   ├── README.md              # generated: list of reports
│   ├── comparison-*.md        # several jobs compared
│   └── activity-*.md          # what you did in a period
├── instructions.md            # the user's lasting preferences
├── memory.md                  # durable facts learned across sessions
└── AGENTS.md, CLAUDE.md       # tell agents to use this plugin (from career init)
```

## The `career` command

Every script runs through one command. Skills write `career <command>`; run it
as `python3 <plugin>/scripts/career.py <command>`. The session-start status
prints the full path. A plain `career` exists only where the user added it with
`career install-cli`.

| Need | Command |
|---|---|
| Status, open jobs, next steps | `career status` |
| Make the current repository a workspace | `career init` |
| Save and sync the data | `career save "<what changed>"` |
| Print the data root / all paths | `career root` / `career paths` |
| Allocate the next job ID | `career next-id <YYYY>` |
| Give a job a new ID | `career renumber <job folder>` |
| Rebuild the generated files (READMEs, `jobs/index.json`) | `career index` |
| Check they are current (no writes) | `career index --check` |
| Give job documents the standard layout (dry run first) | `career format [--write\|--check]` |
| Show one job's Decision Card in the terminal | `career show <JOB-ID>` |
| The same, as Markdown for a chat reply | `career show <JOB-ID> [section] --markdown`, `career status --markdown` |
| Open the local web dashboard | `career ui` |
| Make `career` work in the user's own terminal | `career install-cli` |
| Upgrade older data, or an old instance (dry run first) | `career migrate [--write]` |
| Check a CV against the work history | `career verify-cv <job folder>` |
| Export a job's CV to PDF (+ page previews) | `career export-cv <job folder> [--role <short role>] [--template photo]` |
| Install the PDF tools (once per machine) | `career setup-pdf` |

Scripts need Python 3.10 or newer and nothing else, except the CV export: it
needs the PDF tools, installed once per machine with `career setup-pdf` into
`~/.cache/career-intelligence/`.

## Session start

Claude Code and Codex run `career status --session-start` for you through the
plugin hook; Cursor's rule asks you to run it. It pulls the latest
saved work when nothing is unsaved, then prints the setup status, open jobs and
their next steps, and the next job ID. Use it to pick up where the last session
stopped, on any machine.

- No workspace and an empty repository: offer to set it up
  (the `onboarding` skill).
- No profile or an empty work history: run the `onboarding` skill.
- An old private instance (a full copy of the skeleton): suggest
  `career migrate`, show the dry run, and apply it only when the user agrees.

## Saving work

Work that is not saved is lost to every other session. After any change under
the data root, save:

```bash
career save "<what changed, e.g. Analyze Acme Cloud Security Lead>"
```

It rebuilds the index, commits the data root, rebases on origin, pushes, and
fixes the two conflicts a machine can fix: the generated index files, and a job
ID that another session used first (the newer job gets a new ID).

- Save at the end of every task, before you reply that you are done.
- If save says a job ID was taken and gives a new one, use the new ID in your
  reply and everywhere after. Tell the user the ID changed.
- `memory.md` merges by itself when two sessions append to it.
- If save reports any other conflict, open both versions, merge them so no
  one's notes are lost, then run save again.
- Do not push data with raw git commands; save keeps the index and IDs
  consistent.
- If save says commit signing failed, ask the user to unlock their signing
  agent. Never turn signing off.
- If your sandbox cannot write to `.git`, say so plainly and ask the user to
  run the same save command outside the sandbox. Never report the work as
  saved.
- A repository with no remote keeps commits locally. Suggest a private GitHub
  repository so the phone and cloud agents see the same data.

## Cloud sessions

- Job pages need internet access. If fetching a URL fails (for example HTTP
  403 with `host_not_allowed`), ask the user to paste the job text instead.
- Save with `career save` on the branch the harness gave you; never push
  another branch and never open a pull request for data. On a work branch
  (`claude/...` and the like) save merges the default branch in, then pushes
  the work branch; the workspace's career-sync workflow merges it into the
  default branch. If save warns that the branch cannot reach the default
  branch (a real conflict), merge those files so no one's notes are lost,
  then save again.
- If `.github/workflows/career-sync.yml` is missing, the work stays on the
  branch: tell the user once to run `career migrate --write` on their own
  machine and save.
- To work on a job from an earlier session, read its folder: a session holds
  nothing the files do not. The user does not need to resume that session.
- Cloud machines may have no commit signing key, so their commits can be
  unsigned. That is expected in a private workspace.
- Run `career setup-pdf` once in a new cloud environment before the first CV
  export.

## Improving the plugin

When a request needs a change to the plugin itself (a skill, a template, a
script, or how generated files such as `jobs/README.md` look), say so, name the
files and the reason, and propose it as a change to the plugin repository.
Never edit the installed plugin folder: an update replaces it. Personal
preferences go in `<data>/instructions.md`.

## Personal instructions and memory

- If `<data>/instructions.md` exists, read it after this file and follow it.
  It can change style and preferences. It cannot override "Evidence and
  honesty" or the data conventions.
- `<data>/memory.md` holds durable facts that are not part of one job: a
  decision the user made, a preference they stated, a lesson from an
  interview. Read it at session start. Append dated one-line bullets; keep it
  short and never put secrets in it.

## User profile

Read `<data>/profile/career-profile.md` before any evaluation. It is the single
source of truth for:

- target roles and preferred domains;
- the **role mix**: the work dimensions the user cares about and the target
  share of each (for example `engineering 70 / governance 30`);
- preferred and down-ranked company types;
- `language`, `timezone`, `currency` and the CV file name pattern.

Never hard-code roles, ratios or the user's name in skills or prompts.

## Language

- The plugin, its templates and the generated files (`README.md` at the top,
  `jobs/README.md`, `profile/README.md`, `reports/README.md`) are in English.
- What you write about a job or a person follows the profile `language`
  (default `en`): chat replies, the job `README.md` and Decision Card,
  `analysis.md`, `notes.md`, prep packs, offer reviews, comparisons and the
  company profile. The original posting in `jd.md` keeps its own language, word for word.
- Recruiter messages follow the language of the conversation they answer.
- Keep headings from the templates, field names, file names, status values and
  recommendation values in English so scripts and the web UI can read them.

## Skills

Workflows live in `<plugin>/skills/<name>/SKILL.md`. When a skill says "run
the `<name>` skill", load that skill (or read `<plugin>/skills/<name>/SKILL.md`).

| User intent | Skill |
|---|---|
| "analyze this JD", a job link, file or recruiter message | `jd-pipeline` (entry point) |
| Full evaluation framework (used by the pipeline) | `job-evaluation` |
| Strategic value against target roles | `career-prioritization` |
| Research an employer, record hiring intel | `company-analysis` |
| Salary, benefits, negotiation points | `compensation-analysis` |
| "prepare for the interview", status becomes `interview` | `interview-prep` |
| "the interview went like this", debrief or review a past round | `interview-prep` (Debrief) |
| Compare or rank several jobs | `compare-jobs` |
| Draft a reply to a recruiter or hiring manager | `recruiter-reply` |
| Learn or update how the user writes messages | `writing-style` |
| Review, compare or answer an offer | `offer-review` |
| Add or update a past job in the work history | `work-history` |
| "set me up", new user, doctor reports missing setup | `onboarding` |
| "export the CV", "I want the PDF", ready to apply | `export-cv` |

Output shapes come from `<plugin>/templates/` unless the user asks otherwise.

## Output rules

- Put the decision first. The Decision Card lives in the job's `README.md`
  (`<plugin>/templates/job-readme.md`): the decision line, links, next step,
  company from public sources, job fit and the decision. The chat reply for a
  job analysis is that card, not a summary plus "see README.md". The web UI
  and `career show` display the same card.
- **Showing a job or the status.** When the user asks to see, show or open a
  job (or a part of it: JD, analysis, notes, CV, data), or asks for the
  status, pipeline or open jobs, run `career show <job> [section] --markdown`
  or `career status --markdown` and reply with its output exactly as printed:
  no summary, no rewording, no extra list. Add at most one short line in the
  profile `language` before it. This keeps chat, terminal and web UI the same.
- Use tables for scores. Always give numbers.
- Separate facts (from the JD, recruiter or user) from your own inference.
- State assumptions and open questions.
- End with one recommendation: `Strong Apply`, `Apply`, `Apply If Interested`,
  `Needs Info`, `Low Priority` or `Skip`.
- Add next actions: questions for the recruiter, CV positioning, what to study,
  negotiation points.

## Scoring bands

| Score | Overall Match | Career Acceleration |
|---|---|---|
| 90–100 | Excellent fit | Directly moves the user toward a target role |
| 80–89 | Strong fit | Strong career value |
| 70–79 | Good fit | Useful, not transformative |
| 60–69 | Moderate fit | Acceptable, with opportunity cost |
| < 60 | Weak fit | Weak alignment |

## Evidence and honesty

- Score fit only from `<data>/profile/work-history/` (files starting with `_`
  are notes, not employers). Never invent experience.
- Recent work counts most. Use the evidence window from the profile (default:
  last 60 months).
- If every work-history file has `verified: false`, say "work history not
  verified" on the Decision Card.
- CVs stay general: skills and types of work. Never copy incident details,
  vulnerability IDs, internal system names, customer names or other
  confidential employer details from work history into a CV or a message.
  Those details are for interview prep only.
- Check every CV with `career verify-cv` before it is exported or sent. It
  reports claims the work history does not support (employer, title, dates,
  numbers, years of experience) and confidential lines copied into the CV.
  Fix errors from the work history; never work around them.

## Recruiter message style

- Polite, professional, short and neutral. Go straight to thanks, decision,
  the real reason and what would fit better.
- If the reply is late, apologise in one short phrase. Do not narrate how long
  you thought about it.
- Give a reason specific enough to be useful. Do not criticise the
  opportunity.
- Use the exact names and forms of address the user gives.
- Never reveal internal scores, salary floors or other jobs.
- Write in the user's voice: when `<data>/profile/writing-style.md` exists,
  follow it for greeting, forms of address, structure, phrases, length and
  signature, in every message drafted for the user (the `writing-style`
  skill keeps it). It wins over the defaults above on wording, never on what
  may be said.

## Data conventions

- **One job, one folder:** `<data>/jobs/<company-slug>/YYYY-MM-<role-slug>/`.
  `YYYY-MM` is the month of first contact or application. Everything that
  belongs to one job stays in that folder.
- **Job ID:** `JOB-YYYY-NNN`, unique, never reused. `YYYY` is the contact year;
  the sequence restarts each year. Get it from `career next-id`.
- **Job name:** `<company-slug>/YYYY-MM-<role-slug>`, equal to the folder path
  under `jobs/`.
- Every Markdown file you write in a job folder starts with this line under
  its heading: `> **Job ID:** JOB-YYYY-NNN · **Job Name:** \`<name>\``. Files
  in `cv/`, `messages/` and `files/` do not get it: they are kept as sent.
- Files in a job folder (only what is needed; add a file when the job gets
  there):

  | File | Content | Template |
  |---|---|---|
  | `README.md` | Overview and Decision Card, the first file to open | `job-readme.md` |
  | `jd.md` | Job at a glance, then the posting word for word: the only copy kept | `jd.md` |
  | `job.yml` | Tracking data: status, scores, links, next step, contacts | `job.yml` |
  | `analysis.md` | Evidence: requirement match, scoring, assumptions | `analysis.md` |
  | `notes.md` | The user's private notes and the agent brief | `notes.md` |
  | `cv/` | `cv.md`, the exported PDFs; `preview/` stays local | `cv.md` |
  | `messages/` | Messages drafted, sent or received, text kept as sent; interview round records and reviews | — |
  | `files/` | Other documents received or sent (offer letter, forms) | — |
  | `study-guide.md` | Topics this job needs (links), job terms, plan, self-check | `study-guide.md` |
  | `interview.md` | Process and past rounds, what the user told them, job-specific common answers and role questions | `interview.md` |
  | `offer.md` | Offer analysis | `offer.md` |

  Older names (`study-plan.md`, `interview-prep.md`) are read as these and
  renamed by `career migrate`.

- **Job tabs:** every view shows a job the same way, one tab per file, in
  this order: Overview (`README.md`), Job description, Analysis, CV, Study
  guide, Interview, Offer (once there is one), Messages (`messages/`,
  `files/`), Notes, Data (`job.yml`). The web UI shows an empty tab with the
  request that fills it; `career show <job> <jd|analysis|cv|study|interview|offer|notes|data>`
  prints one. Do not link files to each other for navigation inside the
  README beyond its "Files" table: the views have their own tabs.
- **Study guide and interview questions:** written by the JD pipeline for
  every recommendation except `Skip` and `Low Priority`, deepened by
  `interview-prep`. The common questions come from
  `<plugin>/references/interview-questions.md`; the user changes the list in
  `<data>/profile/interview/common-questions.md`.
- **Write shared knowledge once.** Anything true for more than one job lives
  outside the job and is linked:
  - a topic (SAST, incident response, ...) in `<data>/knowledge/<id>.md`
    (`<plugin>/templates/knowledge-topic.md`). The id is the file name and
    never changes. Before writing one, list `knowledge/` and reuse; update the
    topic when you learn something that holds for every job;
  - the user's outlines to common questions in
    `<data>/profile/interview/common-answers.md`
    (`<plugin>/templates/common-answers.md`);
  - links from a job file are relative: `../../../knowledge/<id>.md` and
    `../../../profile/interview/common-answers.md`. The views show the linked
    topics under the Study guide and Interview tabs, and merge the shared
    answers into the Interview tab (a job block with the same id wins).
- **One layout for every job:** use the headings of the template, in its order.
  Run `career format --write` after writing `jd.md`, `analysis.md`, `notes.md`
  or `interview.md`; it changes layout only, never words, and leaves the
  original posting in `jd.md` alone.
- **Messages:** one file per message, or one file per conversation. Start the
  file with front matter so every view can place it on the timeline; the text
  below stays as sent:

  ```yaml
  ---
  date: 2026-01-31
  time: "14:05"          # optional, but record it: it orders a day's messages
  direction: sent        # sent | received | draft | note
  channel: email         # linkedin | email | zalo | phone | sms | video | onsite
  from: Name             # who wrote it
  to: Name               # who it was sent to (sent and draft messages)
  contact: Name          # optional: whose conversation it is, when from/to do not say
  subject: "..."         # optional
  note: "..."            # optional remark that is not part of the message
  ---
  ```

  In a conversation file each message has its own heading:
  `## 2026-01-31 14:05 · received · Name` (time optional); a message of the
  user's to someone else than the file's one sender is
  `## … · sent · User → Name`. Change `direction` from `draft` to `sent`, with
  the date, when the user confirms.
- **Several contacts for one job:** the web UI gives each person their own tab
  on the Messages tab, from the `from`, `to` and `contact` of the messages, and
  marks the one in `contact_person` as the main contact, the person the user
  works with. So keep one person per file, put only that person (or the one the
  user chose) in `contact_person`, and save what every other person sent or was
  told. Someone with no message text (a call, a chat not copied) gets a short
  file with `direction: note` and `contact: Name`.
- **Interview rounds:** each round that took place is one file in `messages/`,
  `YYYY-MM-DD-round-<n>-<type>.md`, with the message front matter:
  `direction: note`, the `date`, `channel`, `contact` (the interviewer, or
  their title when the name is unknown; with several, the lead one, the others
  in the text) and a `subject` that names the round and its type, such as
  `"Round 1: hiring manager"`.
  - The **record** holds what happened, as the user reports it: a `##` heading
    per question with what they answered, then what the interviewer said and
    the next steps. Facts only, no judgement; write "Not recalled" for a gap
    and never fill one in.
  - The **review** is optional and private: a second file with the same name
    plus `-review`, the same `date` and `contact`, and the subject
    `"Review of round 1: hiring manager"`. It holds an assessment per
    question, better answers (evidence from the work history only) and
    follow-ups. Never quote it in a message or in the company profile.
  - `interview.md` lists both in the "Past rounds" table under "Process", with
    links relative to the job folder (`messages/<file>.md`).
- **What you told them:** the optional section of `interview.md` that keeps
  the user consistent with what the employer or its recruiter already heard.
  The messages and round records stay the source; each row says when and where.
  - Only what was really sent or said. A draft, a plan or a figure in
    `notes.md` does not count.
  - "Not stated" when the user has not told them, or it is not known that they
    did.
  - When a value changed, add a row above the old one, mark it **(latest)**
    and keep the old row without the mark.
  - "Expected pay" is the figure they were given. Never write the private
    floor, target or walk-away point here, nor internal scores.
  - "Not claimed" lists experience the user told them they do not have, or
    left open, so that no later answer claims it.
  - The answer outlines in the same file must agree with the latest values.
  - A file without this section or "Past rounds" is valid; add them when there
    is something to record.

- **The JD:** `jd.md` is the only copy of the posting. Never save the
  original file, page capture or attachment: `source` in `job.yml` names where
  it came from and `source_type` how it arrived. So the text must stay the
  employer's. `jd.md` has two parts, in this order (`<plugin>/templates/jd.md`):
  1. **Job at a glance** (yours, short): a table of the facts the JD gives
     (company, role, location, work mode, employment, seniority and
     experience, pay, posting and apply links, domains, whether the copy is
     complete) and 2-4 sentences on the role. Use only what the JD says; pay
     is its wording, or "Not stated". Never a guess or an estimate: role mix,
     "who would succeed", shares of the workload and any warning go in
     `analysis.md` or `notes.md`. It matches the Details, Links and Domains the
     web UI shows from `job.yml`.
  2. **Original job description**: a source line (URL or file name,
     `source_type`, date received), then the posting between
     `<!-- jd:original:start -->` and `<!-- jd:original:end -->`.

  Rules for the original (the text between the markers):
  - Change the layout only (headings, lists, tables, bold), never the words.
    Keep the language, the order, the section titles, the numbers, tool names,
    typos, the opening lines, the company introduction, the benefits, the
    process and the equal-opportunity line. Headings of the posting go one
    level down (`###` and below) to sit under the part's heading.
  - Do not translate, summarise, merge, split or reorder sections, drop a
    repeated one, or add notes, labels, estimates or comments. A posting with
    "A. Requirements: task 1, task 2. B. Duties: task 3, task 4" is kept so.
  - Leave out only what is not the JD: menus, cookie banners, share buttons,
    "similar jobs", footers.
  - Link: the main content of the posting. PDF or Word: the text as extracted
    (joining hard-wrapped lines is fine). Image: copy the text and write
    `[illegible]` where it cannot be read. A recruiter message with a JD: the
    JD goes in the original, the rest of the chat in `messages/`.
  - Cut or partial JD: keep what there is and say "cut" in the glance; do not
    complete it from memory or search snippets. A page that cannot be fetched:
    ask the user to paste the text; do not rebuild it.
  - Several sources for one job: the fullest copy goes between the first
    markers; each other copy is a `###` heading with its source line and its
    own pair of markers after it.
  - Every note, translation or warning of yours about the JD goes in
    `analysis.md` or `notes.md`.

  `career format` never changes the text between the markers (it tidies only
  the glance), and `career status` and `career index --check` warn about a
  `jd.md` with no `jd:original` block, markers that do not pair up, or an
  empty or very short original. An older `jd.md` without markers is still read
  and shown as it is; it is a warning, never an error, and `career migrate`
  does not rewrite it.
- **Job overview:** `README.md` lets the user understand and act on a job
  without opening other files; GitHub shows it with the folder. Write it in
  the profile `language` from `<plugin>/templates/job-readme.md`. Update it
  whenever the status, next step, links, recommendation, scores or CV change.
  Never put the salary floor, target or asked figure in it. If it disagrees
  with `job.yml`, `job.yml` wins: fix the README.
- **Next step:** `next_step` and `blocker` in `job.yml` are the one place for
  what happens next; the index, the session status and the web UI show them.
  The README repeats `next_step` word for word.
- **Posting links:** `source` holds the URL of the original posting (or the
  file name when there is no URL) and `apply_url` the page to apply on, when it
  differs. `source_urls` keeps other copies. Never guess a URL.
- **Company profiles:** one per company at
  `<data>/jobs/<company-slug>/README.md`, next to the folders of its jobs
  (`<plugin>/templates/company-profile.md`). A company with no job yet still
  gets one. Merge into it; never create a duplicate. Facts learned about
  process, pay bands, benefits and hiring go in its **Hiring intel** log with a
  scope: `*` (company-wide) or a job ID. Default scope is the job being
  followed.
- **Contact data:** `job.yml` records `contact_channel`, `contact_person`,
  `contacted_at`, `contact_history` and `conversation_history`. If the user did
  not give them, ask once and do not block the Decision Card. Unknown means
  `null` or `[]`. A generic recruiter address in a JD is not a contact.
- **Find a job** through `<data>/jobs/index.json` first (prefer the job ID),
  then read `job.yml`, then other files. Never guess from a similar name.
- **Status:** one of `analyzed`, `following`, `applied`, `interview`,
  `offer`, `accepted`, `declined`, `rejected`, `skipped`; nothing else.
  `following`: the user wants to keep an eye on a job without applying yet.
  Three statuses close a job without an accepted offer:
  - `declined`: someone invited the user (a recruiter, talent partner or
    hiring manager, or the employer with an interview or an offer) and the
    user has **sent** them a refusal. A decision to decline or a drafted
    message is not `declined` yet: keep the current status until the user
    confirms that the message was sent.
  - `skipped`: the user dropped the job without refusing anyone: a job they
    found themselves, a closed posting, or one they stopped following.
  - `rejected`: the employer said no.

  Scores and recommendations (`Skip`, `Low Priority`) never set the status:
  a job recommended `Skip` stays `analyzed` until the user drops it.

  Jobs closed before version 1.6.0 may use `declined` in a wider sense (the
  user only decided against the job). Do not read such a record as proof that
  a refusal was sent: check `messages/` and `contact_history`, and correct the
  status only when the user confirms what happened.
- **Lifecycle:** a job moves along one main path and ends either at
  Accepted or on a branch, shown as a stepper in the web UI and a line in
  `career show`:

  ```text
  Analyzed → Applied → Interview → Offer → Accepted
  (Following)   │          │         │
      └─────────┴──────────┴─────────┴→ Declined · Rejected · Skipped
  ```

  `following` is the first stage while the user waits to decide. Only
  `accepted` walks the whole path. `declined`, `rejected` and `skipped` branch
  off at the furthest stage the job really reached, which can be Analyzed: a
  job declined before applying never shows Applied, Interview or Offer as
  done. One source: `<plugin>/scripts/lib/status.py`.
- **Status history:** every status change appends `"YYYY-MM-DD | <status>"`
  to `status_history` in `job.yml` (oldest first) and sets
  `status_changed_at`. The stepper dates come from it, and it tells how far a
  declined, rejected or skipped job got. Older jobs without it are read from their
  files (an interview file, an offer, a CV sent). Its label is the same word,
  capitalised. `jobs/README.md` groups jobs by status, open ones first. Older names (`new`, `watching`,
  `interviewing`) are rewritten by `career migrate`.
  Every view shows a label with the same mark: ⚪ Analyzed, 🟢 Following,
  🔵 Applied, 🟣 Interview, 🟡 Offer, ✅ Accepted, 🟠 Declined, 🔴 Rejected,
  ⚫ Skipped (one source: `<plugin>/scripts/lib/status.py`). Change a status
  only in `job.yml` (with `status_changed_at`); `career save` then rewrites
  the decision line of the job README and the indexes to match. Never write
  a status in other words (such as "closed" or "Đã đóng") where the label
  belongs; put the reason in the note after it.
- **Reports** hold documents about several jobs at once, named by kind:
  `<data>/reports/comparison-YYYY-MM-<topic>.md` (the `compare-jobs` skill)
  and `<data>/reports/activity-YYYY-MM-<topic>.md` (what the user did in a
  period: jobs found, applications, contacts, results; for example a monthly
  report to an unemployment office). Anything about one job stays in its
  folder.
- **The profile folder** holds who the user is: `career-profile.md` (what
  they want: targets, role mix, preferences, scoring rules; the web UI calls
  it Preferences), `work-history/` (the evidence), and any folders the user
  keeps, such as `cv/` (base CVs), `interview/` (question banks, story bank),
  `projects/` (personal projects and labs), `linkedin/`, and
  `writing-style.md` (the user's voice in messages). The web UI lists them
  under Profile › Files.
- **Older data:** `career status` reports a workspace that still uses the old
  layout (`metadata.yml`, `report.md`, `artifacts/`, `INDEX.md`). Show the
  `career migrate` dry run and apply it with `--write` only when the user
  agrees.
