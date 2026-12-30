---
name: recruiter-reply
description: "Draft a reply to a recruiter, hiring manager or agency (accept, decline, postpone, ask for details, follow up) and log the conversation. Use when the user needs to answer a recruiter message, or says that a message or application was sent."
---

# Skill: Recruiter reply

> Follow `<plugin>/references/conventions.md` (read it once per session).
> `<plugin>` is two folders above this file; `career` is the plugin CLI.

## Style

Follow "Recruiter message style" in the conventions. Do not restate those rules
here.

Write in the language of the conversation you answer. If there is none, use
the profile `language`.

Write in the user's own voice: follow `<data>/profile/writing-style.md` for the
greeting, forms of address, structure, phrases, length and signature. If the
file is missing and the workspace has three or more sent messages, run the
`writing-style` skill first.

## Before writing

1. Resolve the job through `<data>/jobs/index.json`. Mention the job ID to the user,
   never in the message to the recruiter.
2. Read `job.yml`: `contact_person`, `contact_channel`,
   `contact_history`, `conversation_history`. Use the right name and form of
   address.
3. Read the Decision Card in `README.md` (reasons to chase, risks) so that a reason to decline or a
   question matches the existing assessment. Do not invent new reasons.
4. If pay is the topic, check the company Hiring intel and `notes.md` so you
   never state a wrong or private number.
5. If `interview.md` has "What you told them", keep the message consistent with
   it. When the user wants to change a value they gave, say so in the reply.

## Data limits

- Never put the user's floor, target or walk-away point in the message.
- Never reveal internal scores, the company assessment or other jobs.
- Never claim experience that is not in work history.

## Save

1. Save the draft in the job's `messages/`, for example
   `linkedin-reply-<name>.md` or `email-decline-<name>-YYYY-MM-DD.md`. No Job
   ID line in `messages/` files: they are kept as sent. Start the file with
   the message front matter of the conventions (`direction: draft`, `to:` the
   person you answer); save the message you were answering too
   (`direction: received`). When another person writes about a job that already
   has a `contact_person`, keep `contact_person` as it is (ask which one the
   user will work with) and save their messages in their own file.
2. When the user confirms it was sent: set `direction: sent` and the date in
   the file, add an entry to `contact_history` and
   `conversation_history`, update `last_checked_at`. If the user gives the text
   they actually sent, keep that text in the file. When it differs from the
   draft, record the edit with the `writing-style` skill ("Learn from edits").
3. When the user confirms that a message or an application was sent, or reports
   what they said, and the job has an `interview.md`: refresh its "What you told
   them" section (see the conventions) and fix the answer outlines in the same
   file that no longer match. Without that file, the `interview-prep` skill
   collects these facts when it writes it.
4. If the message changes the status (`applied`, `declined`…), change it only
   when the user confirms it was sent, never for a draft: update `status`,
   `status_changed_at` and `status_history`, and write the reason in
   `notes.md`. A refusal sent to someone who invited the user is `declined`,
   not `skipped` (see "Status" in the conventions).
5. New facts from the recruiter (process, package, benefits): merge into the
   company Hiring intel, scoped to the job.
6. If the status, next step or open questions changed, update the job's
   `README.md` (see "Job overview" in the conventions).
7. Save: `career save "<what changed>"` (rebuilds the index, commits and pushes; see "Saving work" in the conventions).

## Reply

Return the message ready to copy and paste. Add one or two lines with the job
ID and any assumption you made.
