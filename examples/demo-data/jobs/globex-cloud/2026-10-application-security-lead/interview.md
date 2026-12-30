# Interview: Globex Cloud (fictional) / Application Security Lead

> **Job ID:** JOB-2026-001 · **Job Name:** `globex-cloud/2026-10-application-security-lead`

## Process

| Round | Format | What it tests | Prepare |
|---|---|---|---|
| 1. Hiring manager | 45 min, video | Experience, motivation, working with teams | Done |
| 2. Technical, 2026-11-04 | 90 min, video, two AppSec engineers | Threat modelling, ASVS, code review in Go | ASVS levels, one Go review, gate exceptions (weak in round 1) |
| 3. Final talk | With the CTO | Not known yet | — |

### Past rounds

| Round | Date | Interviewer | Record | Review |
|---|---|---|---|---|
| 1: hiring manager | 2026-10-28 | Dana Whitlock, Engineering Manager | [record](messages/2026-10-28-round-1-hiring-manager.md) | [review](messages/2026-10-28-round-1-hiring-manager-review.md) |

## What you told them

| Item | What was stated | When and where |
|---|---|---|
| Current pay | Not stated | — |
| Expected pay | USD 6,500 gross per month plus 13th month **(latest)** | 2026-10-28, [round 1](messages/2026-10-28-round-1-hiring-manager.md) |
| Expected pay | USD 6,000 gross per month plus 13th month | 2026-10-22, [application](messages/email-jordan-blake-application-2026-10-22.md) |
| Notice period | 30 days | 2026-10-22, [application](messages/email-jordan-blake-application-2026-10-22.md) |
| Language level | English: professional working level | 2026-10-22, [application](messages/email-jordan-blake-application-2026-10-22.md) |
| Location and work mode | Ho Chi Minh City, two office days a week are fine | 2026-10-22, [application](messages/email-jordan-blake-application-2026-10-22.md) |

### Not claimed

- Direct reports: told them there were none, only a champions group of 8 engineers.
- What ASVS level 3 adds: could not say in round 1.

## 1. Common questions

### salary · What are your salary expectations?

- USD 6,500 gross per month plus the 13th month
  - Why it moved from 6,000: the role also mentors two engineers
- **Do not say:** a new figure without a reason; it already changed once

### hire · Why should we hire you?

- Built gates that teams kept using
  - Initech: scanning with a severity gate across 60 repositories
- Brings teams along
  - Initech: champions group with 8 engineers
- **Do not say:** that you managed people

## 2. Role questions

### A team wants to ship with an open critical finding. What do you do?

- Answer outline:
  - Fix or mitigate first; an exception is the last choice
  - An exception has an owner, a reason, a compensating control and an end date
  - Evidence: the severity gate at Initech
- **Do not claim:** that you ran a formal exception process

### Which ASVS level fits our API gateway?

- Answer outline:
  - Level 2: it handles sensitive customer data
  - Level 3 is for the most critical applications and asks for more depth
  - Evidence: ASVS as a checklist in feature reviews at Vandelay
- **Do not claim:** ownership of an ASVS programme

## 3. Questions to ask them

- Who approves exceptions to the security gates today?
- How much of the time goes to SOC 2 evidence?
