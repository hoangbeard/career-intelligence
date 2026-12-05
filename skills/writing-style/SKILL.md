---
name: writing-style
description: "Learn how the user writes to recruiters and employers (greeting, forms of address, tone, structure, length, sign-off) from the messages they actually sent and the edits they made to drafts, and keep it in their writing-style profile. Use when the user asks to learn or update their style, or after a message they sent differs from the draft."
---

# Skill: Writing style

> Follow `<plugin>/references/conventions.md` (read it once per session).
> `<plugin>` is two folders above this file; `career` is the plugin CLI.

Messages drafted for the user should sound like the user. This skill reads
what they really sent and writes the patterns to
`<data>/profile/writing-style.md` (`<plugin>/templates/writing-style.md`).
Every skill that drafts a message reads that file first.

## When to run

- The user asks: "learn my writing style", "update my style", "write like me".
- The `recruiter-reply` skill (or any skill that drafts a message) finds no
  style file and the workspace has three or more sent messages: build it first.
- The user confirms a message was sent and the sent text differs from the
  draft: record the edit (see "Learn from edits").

## Collect the evidence

1. Find every message the user sent: files in `<data>/jobs/*/*/messages/`
   with `direction: sent` in the front matter, and conversation files with
   headings like `## <date> · sent · <name>`. Only the user's own text counts;
   recruiter messages show only how the other side writes.
2. Where a sent file has a draft in the same job (`direction: draft`, or the
   note says it was edited), compare them. What the user changed is the
   strongest signal, stronger than any single message.
3. Group the messages by language, channel (LinkedIn, email, Zalo, ...) and
   relationship (a recruiter younger or junior, a peer, a senior person, a
   foreign recruiter, a hiring team) and by type (ask for details, apply,
   decline, follow up, thanks after an interview, answer a rejection, short
   acknowledgement).

## What to extract

Describe the patterns; quote only short phrases (a few words) the user really
wrote. Never copy whole messages into the style file.

- **Address and pronouns:** greeting word by channel and language; how the
  user refers to themself and to the other person, and what decides it (age,
  seniority, the other person's own choice, the name they sign with). Note
  every exception the user made.
- **Structure by message type:** the order of parts, for example thanks →
  decision → reason → open door → good wishes → name.
- **Tone:** formal or casual, how warm, how direct; whether decisions are
  stated plainly; how much the user explains.
- **Phrases:** openings, ways to decline, ask, follow up and close that recur.
  Also phrases the user removed or never uses.
- **Length and layout:** typical number of sentences and paragraphs, lists or
  numbered questions, blank line before the signature, emoji, punctuation.
- **Signature:** the exact name form by language and channel.
- **Mixed language:** which English terms the user keeps inside messages in
  another language (role titles, tech terms).

Mark each pattern with how often it appears (for example `8 of 10 messages`)
and the date of the latest example, so newer habits win over older ones.
A pattern seen once is a note, not a rule.

## Learn from edits

When the user sends a message that differs from the draft:

1. Save the sent text in the message file (`direction: sent`) and say in its
   `note` what changed.
2. Add a dated row to **Edits learned** in the style file: what the draft said,
   what the user sent, the rule it suggests.
3. If the edit confirms or contradicts a rule, update that rule. Two edits in
   the same direction make a rule.

## Rules of use

- The style file changes wording only. It never overrides "Evidence and
  honesty", the data limits of the `recruiter-reply` skill or the recruiter
  message style rules on what may be said (no scores, floors or other jobs).
- When the user names a form of address for one person, it wins for that
  person; record it under **People** in the style file.
- Ask before writing a rule from a guess (for example why the user chose a
  pronoun). Put open questions in the file, not in every chat.

## Save

1. Write or merge `<data>/profile/writing-style.md`; set `updated_at` and
   `messages_read`. Keep earlier edits and people.
2. Save: `career save "<what changed>"` (rebuilds the index, commits and pushes;
   see "Saving work" in the conventions). When this skill runs inside another
   skill, that skill saves once at the end instead.
3. Reply with a short summary of the main rules (address, structure, tone,
   signature) and any open questions.
