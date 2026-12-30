---
date: 2026-10-28
time: "18:00"
direction: note
channel: video
contact: "Dana Whitlock (Engineering Manager, Globex Cloud)"
subject: "Review of round 1: hiring manager"
---

Private. Review of the [round 1 record](2026-10-28-round-1-hiring-manager.md).

| Question | Answer | Why |
|---|---|---|
| A security gate you built | Strong | Real numbers and a rollout in steps |
| An open critical finding at release | Weak | No owner, no time limit, no record of the decision |
| ASVS level for the gateway | Partial | Right level, but could not explain the difference to level 3 |
| Managing people | Strong | Honest, with the champions group as evidence |

## Better answers

- **Open critical finding:**
  - Fix or mitigate first; an exception is the last choice.
  - The exception has an owner, a reason, a compensating control and an end date.
  - Evidence: the severity gate at Initech. Do not claim an exception process there: the work history does not mention one.
- **ASVS level:**
  - Level 2 is for applications that handle sensitive data; level 3 is for the most critical ones and asks for more depth in design and verification.
  - Evidence: ASVS as a checklist in web feature reviews at Vandelay.

## Follow-ups

- Study ASVS levels and practise one code review in Go.
- Ask in round 2 who approves gate exceptions today.
