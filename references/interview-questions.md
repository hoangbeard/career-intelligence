# Common interview questions

The questions almost every employer asks, whatever the role. The `jd-pipeline`
and `interview-prep` skills put them at the top of each job's `interview.md`,
each with an answer **outline** built from the user's work history, the career
profile, the JD and the company profile. Outlines are short nested bullets to
speak from, never a script or a model paragraph.

## How to change the list

The plugin keeps this default. A user who wants other questions writes
`<data>/profile/interview/common-questions.md` in the same format:

- a question with the same `id` replaces the default one;
- a new `id` adds a question (in its `order`);
- `remove: [id, id]` in the front matter drops default questions.

Each question has an `id` (stable, lowercase), an `order`, what the interviewer
is checking, how to build the outline, where the facts come from, and what not
to say.

---

### intro · Tell me about yourself

- order: 10
- checks: a clear story in 60–90 seconds that ends at this job.
- outline: Now (current or last role, scope, one result) → Before (one or two
  earlier steps that built the skills the JD asks for) → Next (why this role
  is the logical next step).
- facts: the two most recent work-history files, target roles in the profile,
  the JD's top three must-haves.
- avoid: a life story, reading the CV line by line, claims the work history
  does not support.

### leaving · Why are you leaving (or why did you leave) your last job?

- order: 20
- checks: a positive, honest reason; no bitterness; no risk you leave them the
  same way.
- outline: one factual sentence (the reason) → what you want more of → how
  this job gives it.
- facts: the "Why I left" notes in work history, `memory.md` decisions.
- avoid: blaming a manager or company, pay as the only reason, details under
  NDA.

### company · What do you know about us?

- order: 30
- checks: you did your homework and chose them on purpose.
- outline: what they sell and to whom → one recent fact (funding, product,
  growth) → why it matters for this team → one question it raises for you.
- facts: the company profile (`jobs/<company>/README.md`) and its sources.
- avoid: reciting the About page, facts older than a year without saying so.

### motivation · Why this role? What interests you about it?

- order: 40
- checks: fit between what you want and what the job is.
- outline: two parts of the JD that match your direction → one thing you
  want to learn there → how it fits your target role mix.
- facts: the Decision Card (Why chase, Direction), the career profile.
- avoid: "I need a job", generic praise, parts of the JD you would avoid.

### strengths · What are your strengths?

- order: 50
- checks: strengths that matter for this job, with proof.
- outline: two or three strengths, each → one example (situation, what you
  did, result) → why it matters for this role.
- facts: work-history achievements; the matched must-haves in `analysis.md`.
- avoid: adjectives with no example, numbers the work history does not hold.

### weaknesses · What is your weakness?

- order: 60
- checks: self-awareness and a plan, not a disguised strength.
- outline: one real gap relevant but not central to the job → what you are
  doing about it (course, lab, habit) → the progress so far.
- facts: gaps in `analysis.md`, the study guide, courses in work-history notes.
- avoid: "I work too hard", a gap that is a must-have of this job.

### achievement · What is the project or result you are proudest of?

- order: 70
- checks: depth, ownership and impact.
- outline: STAR: Situation → Task (your part) → Action (two or three steps,
  decisions and trade-offs) → Result (what changed, measured only if the work
  history has the number) → what you would do differently.
- facts: the strongest relevant story in work history.
- avoid: "we" with no clear "I", confidential names, invented metrics.

### challenge · Tell me about a difficult situation, a conflict or a failure.

- order: 80
- checks: how you behave under pressure and with people; what you learn.
- outline: STAR, short on the problem, long on what you did → the lesson →
  what you do differently since.
- facts: work-history stories (incidents, disagreements, missed deadlines).
- avoid: blaming others, a story with no lesson, confidential details.

### future · Where do you see yourself in three to five years?

- order: 90
- checks: ambition that fits what they can offer; you will stay a while.
- outline: the skill or scope you want to grow → how this role builds it →
  the kind of role it leads to (from the profile targets).
- facts: target roles and direction in the career profile; Growth on the
  Decision Card.
- avoid: a job they cannot offer, "your job", "my own company".

### hire · Why should we hire you?

- order: 100
- checks: a clear summary of fit.
- outline: three matches between the JD's must-haves and your evidence → one
  thing you add that others may not → how you close your main gap.
- facts: the Requirement Match Matrix in `analysis.md`.
- avoid: comparing yourself with other candidates, overclaiming the gaps.

### salary · What are your salary expectations?

- order: 110
- checks: whether you fit the band; how you negotiate.
- outline: ask for their range first → if pressed, a researched range (not one
  number) → what else matters (bonus, benefits, remote, growth).
- facts: pay research in the company profile and `analysis.md`. The floor in
  `notes.md` is private: use it to decide, never say it.
- avoid: the floor, current pay unless the user chooses to share it.

### logistics · When can you start? Work mode, location, notice period.

- order: 120
- checks: practical fit.
- outline: notice period or start date → work mode and location you accept →
  anything they must know early (visa, planned leave).
- facts: the career profile (location, work mode), `memory.md`.
- avoid: promises you cannot keep.

### ask · Do you have any questions for us?

- order: 130
- checks: interest and judgement.
- outline: three or four questions: the team and who you report to → what
  success looks like in 6 months → the biggest problem now → the next step in
  the process. Add the open questions from the Decision Card.
- facts: "Before applying" on the Decision Card, `notes.md` open questions.
- avoid: pay and holidays in the first round, questions the website answers.
