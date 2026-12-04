# <Role> · <Company>

> **Job ID:** JOB-YYYY-NNN · **Job Name:** `<company-slug>/YYYY-MM-<role-slug>`

<!--
README.md of the job folder: the overview and the Decision Card. GitHub shows
it with the folder; the web UI and the chat reply use the same card.
- Write the text in the profile `language`. Keep headings as below, and field
  names, status and recommendation values in English.
- At most 70 lines. Each table cell holds at most two short sentences.
- Facts come from jd.md, job.yml, the company README and the work history;
  the evidence goes in analysis.md. Never include the salary floor, target or
  asked figure, or other jobs.
- Leave out a row or section with nothing to say. Remove these comments.
- For Skip or Low Priority: the header, the decision line, Job fit, Risks and Files.
-->

<!-- The decision line mirrors job.yml; `career index` (and so `career save`)
rewrites it when the status, scores or recommendation change. Status shows as
its label: ⚪ Analyzed, 🟢 Following, 🔵 Applied, 🟣 Interview, 🟡 Offer,
✅ Accepted, 🟠 Declined, 🔴 Rejected, ⚫ Skipped. An optional short note may
follow (why it closed, what is pending). -->
**<Recommendation>** · Match **<n>**/100 (<band>) · Career **<n>**/100 (<band>) · Status **<mark> <Label>** · <optional note>

<Role> · <location, work mode> · <seniority, inferred> · Role mix <JD> vs <target>

<!-- Only URLs from job.yml. Without a posting URL write "No posting link recorded". -->
**[→ Apply on <site>](<apply_url>)** · [Original posting](<source>) · Posted YYYY-MM-DD · checked YYYY-MM-DD

<!-- Only for a blocker that must be cleared first:
> ⚠️ **Clear this first:** <one or two sentences>
-->

**Next:** <one action, with a date when there is one; same text as `next_step` in job.yml>

**Main reason:** <one sentence>

## Company

<!-- Researched YYYY-MM-DD; the full profile is ../README.md. -->

| Item | Summary | Source · confidence |
|---|---|---|
| Overview | Founded, latest milestone, ownership, products | |
| Finance and business | | |
| Employee reviews | | |
| Hiring activity | | |
| Pay range | As stated, or `Estimated`; compared with the target in words only | |
| Interview process | | |
| Leadership | | |
| Controversies | Findings, or `not found` / `not accessible` / `not checked` | |

## Job fit

| Area | Matches | Gaps |
|---|---|---|
| Technical must-haves | | |
| Technical nice-to-haves | | |
| Soft skills | | |

**Direction:** <which target roles it serves, role mix, opportunity cost>

**Growth in 2–3 years:** <what the user would learn, exit options, pay ceiling>

## Decision

**Why chase:** <up to 3 points>

**Risks:** <up to 3 points>

**Before applying:** <recruiter questions · 2–3 things to study · CV angle · what not to claim>

<!-- After applying, add "## Sent": the CV and the answers actually sent. -->

## Files

| For | File |
|---|---|
| Evidence: requirement match, scoring, assumptions | [analysis.md](analysis.md) |
| Job description | [jd.md](jd.md) |
| Company | [company profile](../README.md) |
| CV | [cv.md](cv/cv.md) · [PDF](cv/<file>.pdf) |
| Messages | [messages/](messages/) |
| Interview prep, offer | <links that exist> |
| Private notes, agent brief | [notes.md](notes.md) |
| Tracking data | [job.yml](job.yml) |
