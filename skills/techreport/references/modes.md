# Report modes

Each mode has a section skeleton in `../assets/<mode>.html`. `check_report.py` checks the required ids and their order. Headings state claims. Every mode opens with `verdict` and ends with `sources`.

## Analyse: what is wrong or weak, and the ranked fixes

**Use for:** a slow build, flaky releases, a costly service, an incident pattern, code that resists change, a "how healthy is X" audit.

| id | Holds |
|---|---|
| `verdict` | The answer with its number, the top three changes linked to findings (`#f1`), and the decisions needed |
| `context` | Scope and question, a facts strip (symptom measured, baseline or target, when measured), and where the problem sits as a diagram |
| `findings` | #, Finding (symptom, then cause), Evidence (number, log line, `path:line`), Known as (tag), Severity. Then what works and must not change, and where we got lucky |
| `plan` | #, Change, Fixes (finding ids), Impact, Effort, Owner, Done when (a measurable check on the real target) |
| `decisions` | D1 to Dn: the ask with options, a recommendation, an owner and a date; then open questions |
| `sources` | What was read, run and measured, with commands and time windows; still to verify; sources |

**Gather:**
- Measure first: test timings, CI history (`gh run list`), logs, metrics, profiles, error counts.
- Give every number its window ("p95 over 7 days to 2026-12-01").
- Find the cause in code, and say what triggers it.
- Lenses: `../../performance/SKILL.md` for speed, `../../security-check/SKILL.md` for exposure, `../../diagnose/SKILL.md` for one failure, `../../subtract/SKILL.md` for complexity.
- Rank changes by impact over effort. A change without a check that proves it worked is not done.

**Severity:** `high` means users or data are harmed now or soon. `medium` means cost, toil or a risk with a workaround. `low` means friction.

## Research: what others do, and what to take

**Use for:** "what can we learn from these repos", "how do others solve X", comparing our design with open-source or published ones, a technology choice with prior art.

| id | Holds |
|---|---|
| `verdict` | The recommendation, the top picks linked to candidates (`#c1`), and the decisions needed |
| `subject` (optional) | The question, which sources and why, how the outside work works (diagram), our baseline in two sentences |
| `comparison` | Dimension, Us (highlighted, with ref), each source, For us. Tags such as "leads", "matches" or "trails" are fine |
| `candidates` | #, Idea, From (permalink), For us (where it lands in our code), Impact, Effort, Confidence, Ring. Then "Not taking", with reasons |
| `plan` | Next steps as phases; a spike gets a time box and a stop rule. Then decisions |
| `sources` | How sources were found and ranked; versions and commits read; what was run; limits; the source list with dates and kind |

**Gather:**
- Use the source order in `../../research/SKILL.md`: official docs and the maintainers' own writing first, then the most-used examples read at commit permalinks, then community posts labelled `community`.
- Read the code behind a claim when you can. A benchmark from the project itself is `unverified` (self-reported) until you run it.
- For each idea, name the file or module in our code where it would land.

**Rings:** `adopt` (take it now; proven and it fits), `trial` (take it behind a flag or in one place), `assess` (spike it with a stop rule), `caution` (don't, and say why). Confidence: `verified`, `inferred` or `unverified`, using the tags.

## Plan: what we will build or change, and how

**Use for:** a new feature, a refactor, a migration, a system design change, a platform choice that is hard to reverse.

| id | Holds |
|---|---|
| `verdict` | The proposal in one sentence, the constraint it keeps, the first milestone, and the decisions needed |
| `context` | The problem with evidence (measured, with refs), goals (measurable), non-goals, and corrections to starting assumptions |
| `ambition` (optional) | The estimate divided by 30, and what stands in the way of that date: Pile (real, inherited, missing check), What, Action |
| `options` | Option, How, Cost, Risk, Verdict. Doing nothing is always a row. Then prior art |
| `design` | A target diagram (existing versus new), then Part, Today (with ref), Proposed, Why; interfaces, data and migration |
| `rollout` | Phases: name, size or date, owner, changes, Done when; then rollback per phase |
| `risks` | Risk, Likelihood, Impact, Mitigation, Owner |
| `decisions` | D1 to Dn as in Analyse; then unresolved questions |
| `sources` | What was read, measured or prototyped, at which commit; still to verify; sources |

**Gather:**
- Read the code the change touches and cite it.
- Measure today's numbers that the goals refer to.
- Run the ambition pass when anyone, including the model, gives an estimate in weeks or more: divide it by 30 and ask what would have to be true to hit that date. Sort each answer into a pile. Real constraints (a legal or security review, customer notice, a long migration) start now, as `ledger block` items. Inherited steps sized for human speed (a second design round, a week of QA) are questioned one by one. Missing checks ("we wouldn't know if it worked") become the first phase. The divided date is a question, not a commitment.
- If the design is uncertain, prototype the riskiest part in a scratch worktree, and cite what it showed.
- Every phase must leave the system working and be reversible, or say plainly that it is not.
- A plan is for deciding. Once approved, the work goes to `../../charter/SKILL.md` and `../../plan-slices/SKILL.md`. Don't keep it current as a task list.

**Size:** a mini plan is one screen per section, and is enough for most changes. Write a full plan for a change that crosses teams or services, migrates data, or cannot be rolled back.
