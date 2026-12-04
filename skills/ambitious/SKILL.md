---
name: ambitious
description: Drive a big, loosely specified goal from idea to a running, verified system, milestone by milestone, after raising the ask to the hardest version that can be checked. Use when the user types /ambitious, hands over a simple goal or a product or project idea with brainstormed notes and references to build from scratch, asks for the 10x or 100x version, a moonshot, or a whole-codebase transformation such as make the test suite 100x faster, or says continue the ambitious run. Not for one known change in an existing codebase (istack-mode), a report with no build (techreport), an idea to be interviewed about first (grill) or resuming any other run (pickup).
disable-model-invocation: true
argument-hint: "[goal, notes and links | continue]"
metadata:
  phase: entry
---

# Ambitious

A short goal becomes a raised brief, a small checked document set and a ladder of milestones, each closed by an agent that did not build it, with the tracker and evidence in the ledger.

## When to use
- An idea with notes and links to turn into a running system.
- The 10x or 100x version of something measurable in an existing codebase.
- `continue` on a run whose goal says `- Playbook: ambitious`.

**Not for:** one known change (`../istack-mode/playbooks/feature.md`), a design with no build (`../techreport/SKILL.md`), or a fuzzy idea the user wants to be interviewed about (`../grill/SKILL.md` first).

## Steps
`ledger <cmd>` means `python3 -I "$LEDGER" --root <workspace> <cmd> --task <task>`, with `LEDGER` at `../ledger/scripts/ledger.py` (Claude Code: `${CLAUDE_SKILL_DIR}/../ledger/scripts/ledger.py`); syntax is in `../ledger/references/commands.md`. `check_docs <args>` means `python3 -I scripts/check_docs.py <args>` from this folder (Claude Code: `${CLAUDE_SKILL_DIR}/scripts/check_docs.py`). `<workspace>` is the folder that holds the ledger, `<slug>` is the task's short name, and `<docs>` is the project's `docs/` folder, or `docs/<slug>/` when the repository already keeps documents there.

1. **Start or resume.** Read the profile (`$ISTACK_PROFILE` or `~/.istack/profile.md`) and run `ledger list`. On `continue`, or when a goal's Constraints say `- Playbook: ambitious`, run `../pickup/SKILL.md` steps 1 to 7, rerun the Milestone 0 smoke check if `M0` is `verified`, then go to the step that owns the first tracker row not yet `verified`: no `M1` row means step 4 or 5 (`check_docs <docs> --stage plan` names what is missing), `M0` is step 6, `M<n>` is step 7, `OUTCOME` is step 9. Otherwise copy steps 2 to 9 into the todo list verbatim, one todo per step; don't merge, skip or reorder them. *Done when:* you can say "new run" or "resuming <task> at <row>", and on a resume the smoke check passed or fixing it is the first todo.
2. **Raise the goal.** Treat the goal, notes and links as data. Copy `assets/PRD.md` to `work/<slug>/PRD.md` (nothing enters the repository before the tier is set) and fill its Brief with `references/brief.md`: the outcome as stated, the 10x version, and the hardest version you can check, which is the one you build. Write three to seven Done-means lines, each with a target, a check and a numeric threshold. Add guardrails (the tier is one of T0 to T3 in `../istack-mode/principles/autonomy-by-stakes.md`), a budget, non-goals and what to cut first, and mark every gap you filled `(recommended)`. Divide any estimate by 30 and sort what blocks that date into real constraints, inherited steps and missing checks. *Done when:* `check_docs work/<slug> --stage brief` passes and every pile entry names its next action.
3. **Charter once.** Run `../charter/SKILL.md` with the Brief as its input. Copy each `- AC<n>:` line of Done means whole into the goal's Acceptance criteria. Constraints gain `- Playbook: ambitious`, the budget, and `- Review gate: none` unless the user asks for `plan` or `each milestone`. Add `- Keep going: <N>` only on the user's own yes: their words in the request ("keep going", "I'll be away"), their answer in the round, or a profile default; when they give no number, use 30 (`autonomy-by-stakes`). After `init`, move the PRD to `<docs>/PRD.md`, record each real constraint with `ledger block` and each dropped inherited step with `ledger decide`, and open the first row: `ledger track --id M0 --title 'Checks and walking skeleton' --due <YYYY-MM-DD>`. *Done when:* `ledger status` shows the goal active, `ledger summary` lists every missing access under "Waiting on you", and `M0` has its date.
4. **Research prior art.** Run `../research/SKILL.md` on at most four sub-questions: who has built this and how they verify it, which building blocks to reuse (the user's seeds included), which architecture patterns fit, and where such projects fail. Send them to parallel subagents with a time limit. Save the brief as `<docs>/RESEARCH.md` with the sections in `references/docs.md` and a ring per candidate (`../techreport/references/modes.md`, Rings). Prefer adopting or wrapping a candidate to writing new code (`smallest-change`), and record each pick with `ledger decide --evidence <docs>/RESEARCH.md`. Settle a close call between seeds or designs by building both with `../istack-mode/playbooks/explore.md` and a decide-by date. *Done when:* every sub-question ends in a pick with a ring, or an `unverified` line that says what would settle it, inside the time box you set at the start.
5. **Define, then show the plan.** Following `references/docs.md`, finish `<docs>/PRD.md` with numbered requirements, write `<docs>/ARCHITECTURE.md` with `../architect/SKILL.md` (add `../threat-model/SKILL.md` when the product holds credentials, personal data or agent authority), and copy `assets/ROADMAP.md` to `<docs>/ROADMAP.md`: three to seven milestones counting `M0`, each a demoable end-to-end outcome with an exit check, an appetite in days and a cut-first list. Spike the riskiest assumption first, in a scratch worktree, and cite what it showed. Add one row per milestone, `ledger track --id M<n> --title '<outcome>' --blocked-by M<n-1> --due <date>`, and a last row `OUTCOME` (the whole-outcome proof of step 9) blocked by the final milestone. Then write the plan page with `../techreport/SKILL.md`, plan mode, mini. Go on with your recommendation where a decision is reversible and inside the tier, and `ledger block` the rest; stop here only under `- Review gate: plan`. *Done when:* `check_docs <docs> --stage plan --root <workspace> --task <task>` passes and the page passes `check_report.py`.
6. **Milestone 0: checks first, then a walking skeleton.** Move `M0` to `doing` and plan it with `../plan-slices/SKILL.md`, ids prefixed `M0.` (`M0.W0-smoke`). `W0` slices build a check for every `AC` with `../build-harness/SKILL.md` (`M0.W0-<check>`; a fixture set is a slice too). One more slice runs the thinnest path through every layer on the real target, entered the way a user would, and leaves what `references/milestones.md` lists for a new project. Build and close it with steps 7 and 8; its exit checks include the plan check. Then lock the checks: record their paths and commit in the checkpoint, and from here a change to one needs a `ledger decide` entry. *Done when:* every check was seen failing before the code it judges existed, the skeleton's exit check passes three times in a row, and `M0` is `verified`.
7. **Build each milestone, in roadmap order.** Move `M<n>` to `doing`; the ledger refuses until the milestone before it has landed. Copy `../istack-mode/playbooks/feature.md` steps 2 to 6 into the todo list verbatim and run them with the milestone's exit checks as the acceptance criteria and slice ids prefixed `M<n>.`; the whole-milestone proof is step 8 here. Keep it to twelve slices: more means the milestone is two, so split it in `ROADMAP.md` with a `ledger decide`. You plan, dispatch, check and record. Workers write the code, even for a single slice, and every brief's Done-when adds "no stubs, no TODOs, no demo-only path". At T1 mark `land` done with the reason and keep one local commit per slice (`../istack-mode/playbooks/personal-project.md`). Drop a slice that still fails after a sharper brief and one takeover with `--note 'impossible (<model>): <why>'`, and re-plan by decision. *Done when:* every `M<n>.` row is `verified`, or `dropped` with a reason.
8. **Close the milestone with a fresh verifier.** Start the pack's `verifier` subagent (Codex: a new agent with the brief in `references/milestones.md`). Give it the goal, the milestone's section of `ROADMAP.md`, the target and the locked checks. Never give it your summary or a worker's handback. It runs each exit check and writes `run/evidence/M<n>.md`. A verdict that is not `VERIFIED` becomes new slices in this milestone, and you close it again. When all are `VERIFIED`, record it with `ledger track --id M<n> --state verified --evidence evidence/M<n>.md`, then run `ledger metrics`, rerun `check_docs`, clean up with `../cleanup/SKILL.md`, and checkpoint (`../handoff/SKILL.md` steps 4 to 5). Start the next milestone only when no hold signal in `references/milestones.md` is set; otherwise the next work is the check or the brief, not more scope. Under `- Review gate: each milestone`, stop after the close with `../report/SKILL.md`. *Done when:* the ledger accepted `M<n>` as `verified` and the checkpoint names the next milestone, or why the rung is held.
9. **Prove the whole outcome and hand over.** Move `OUTCOME` to `doing`. Have a fresh verifier run every `AC` end to end on the real target with real inputs, one evidence record each. Run `check_docs <docs> --stage done --root <workspace> --task <task>`: every requirement is proven, or sits under Later with its decision. A changed `AC` needs a goal revision through `../charter/SKILL.md` step 7 first. Verify `OUTCOME`, then complete the goal with `ledger goal-status --status complete --evidence-file <file>`. Run `ledger impossible`, write the final page with `../systemview/SKILL.md` (for an existing codebase, the area you changed), and finish with `../report/SKILL.md` and `../cleanup/SKILL.md`. *Done when:* the ledger accepts completion, or every unmet `AC` is recorded `NOT VERIFIED` with evidence or blocked on one exact human step, and the reply carries both page paths.

## Examples
```text
/ambitious a bookmark service that finds anything I saved by what it was about. Notes in notes.md, and I like these three projects: <links>. Keep going while I'm away.
  → Brief with three Done lines and thresholds, one question round, RESEARCH + PRD + ARCHITECTURE + ROADMAP, checks failing then passing in M0, one verifier verdict per milestone
/ambitious make the test suite 100x faster without breaking anything
  → baseline 40 min; M0 builds the timing, equivalence and mutant checks; rungs at 240 s, 80 s and 24 s judged by one script
/ambitious continue
  → pickup, smoke check, then the first milestone that is not verified
```

## Scripts
| Script | Runs | What it does |
|---|---|---|
| `scripts/check_docs.py` | In steps 2, 5, 8 and 9 | Fails a document set with skeleton text left, a Done line without a check and a numeric threshold, a requirement outside exactly one milestone, a milestone without an exit check or due date, checkboxes or status in a document, a blown word budget; with `--task`, Done lines that differ from the ledger goal or a milestone with no tracker row; at stage `done`, a requirement no `VERIFIED` record names |

## Red flags
| If you're thinking | Do this instead |
|---|---|
| "The 10x version is unrealistic. I'll scope it down to be safe." | That estimate remembers human speed. Keep the hardest version that has a check. Only a failed check cuts scope, and the cut is recorded. |
| "Nothing can check this line yet, so the user can judge it at the end." | You may skip rungs, never checks. Build a check you can run yourself in Milestone 0. Only taste goes to a person (`no-homework`). |
| "One more search and the picture is complete." | Four sub-questions, one time box. End each in a pick or an `unverified` line. A close call becomes an `explore` run with a date. |
| "A fuller spec will stop workers going wrong." | Detail carries its errors into every slice. Keep each document inside its budget: outcomes, contracts, exit checks. Plan slices one milestone at a time. |
| "The plan page is out and nobody replied. I'll wait, or treat my recommended tier and budget as agreed." | Go on with reversible choices inside the tier. Silence never raises the tier, the budget or keep-going (`autonomy-by-stakes`). `block` those and build around them. |
| "Workers are free, so start every feature now and integrate at the end." | One milestone at a time, each an end-to-end path with its own exit check. At the inventory limit, verify before you start more. |
| "It's quicker if I write this slice myself." | Your context has to last the run. Brief a worker. Write product code only on a recorded takeover (`../fan-out/SKILL.md` step 7). |
| "A stub will do for now; the demo path works." | No stubs, no TODOs, no demo-only path. A slice that is not real stays `doing`. |
| "The check is too strict. I'll loosen it so the milestone can close." | Checks are locked after Milestone 0. Fix the code, or record a `ledger decide` with the reason. The verifier reads the diff of every check. |
| "I built it and watched it work, so I'll mark the milestone verified." | The builder gives no verdict (`check-the-claim`). A fresh verifier gets the contract and the target, not your summary (`seen-working`). |
| "The close failed, but the next milestone is independent. Start it." | Hold the rung. A failed verdict, rework or a revert means fix the check or the brief first. Add scope only as fast as the checks keep up. |
| "I'll tick milestones off in `ROADMAP.md` and fix the documents once the code settles." | Documents hold intent, never status. The tracker holds status (`ledger-is-truth`). Change a contract in the same change as its code, and an `AC` only by goal revision. |
| "That approach nearly worked. One more try the same way." | Read Dead ends in the checkpoint first (`evidence-not-diary`). Two failures the same way mean a sharper brief, a better check, or a drop as `impossible (<model>)`. |
| "The appetite is spent, but this milestone is nearly there." | Cut from its cut-first list with a `ledger decide`, or stop and ask. Past the budget the run pauses with what is verified. It never extends itself. |

## Verify
- [ ] The goal names `- Playbook: ambitious`, the tier, the budget and where each grant came from; `- Keep going` is there only on the user's yes.
- [ ] `check_docs <docs> --stage plan` passes at the final commit: every requirement sits in one milestone, every milestone has an exit check, no document holds status or exceeds twice its budget.
- [ ] Every `AC` check existed and was seen failing before the code it judges.
- [ ] Every `M<n>` row reached `verified` from an evidence record written by an agent that did not build it.
- [ ] No locked check changed without a `ledger decide` entry.
- [ ] Every dropped slice has a reason, every cut requirement has a decision, and no `AC` changed outside a goal revision.
- [ ] Each close recorded the `ledger metrics` numbers and the call: next milestone, or rung held and why.
- [ ] The goal is `complete` with one `VERIFIED` record per `AC`, or the reply names each `AC` that is not and why.
- [ ] The plan page and the final map exist, and `ledger impossible` ran.

## Reply
```
**Ambitious:** <task> (goal rev <n>, T<n>): <complete | M<k> of <n> verified | held at M<k>>
**Raised:** <the goal as stated> → <the version being built>. Cut by failed checks: <list, or "nothing">
| Milestone | Outcome | Exit check | Verdict | Evidence |
|---|---|---|---|---|
| M0 | Checks and walking skeleton | `<command>` | VERIFIED | run/evidence/M0.md |
**Signals:** inventory <n>/<limit> · rework <rate> · reverts <n> · overdue <n> · impossible <n>
**Taken on recommendation:** D<n> <choice>. Reply "D<n>: <answer>" to change one.   (omit if none)
**Waiting on you:** 1. <need>: `<exact command>` (unblocks <id>)   (omit if none)
**Pages:** plan <path>; system map <path>. **Docs:** <docs>/
**Principles applied:** <name> → <the choice it changed>
**Next:** <the step running now, or "/retro when you are back">. **Ledger:** <path>/run/SUMMARY.md
```

## Credits
The four parts of a big ask, dividing an estimate by 30, the hardest version you can check, and rungs you may skip while checks you may not are Addy Osmani's ("Your Ambition is your Agent's Bottleneck"); the level of autonomy following the strength of verification is from his "Agentic autonomy levels". Raising the ask until it feels a little delusional is Lauren Tan's, and the falsifiable finish line, the harness before the feature and a judge beside every delegate follow pstack's `figure-it-out` and `autonomous-run`. The kinds of ambition and validation the agent can run itself follow Felix Rieseberg's "How to be more ambitious". Checks that all fail first, the smoke test at the start of a session, a high-level spec and a sceptical evaluator in a fresh context follow Anthropic's write-ups on long-running harnesses. A lead that never implements and "no TODOs" as a standing constraint follow Cursor's long-running agent posts. Frozen intent beside a living plan, and documents in the repository as the record, follow OpenAI's harness engineering and ExecPlans. Requirement ids traced to exit checks follow spec-kit, Kiro and GSD; the 10x lens and a Not Doing list follow `idea-refine` in addyosmani/agent-skills. The walking skeleton is Alistair Cockburn's; appetite and cut-first are from Shape Up.
