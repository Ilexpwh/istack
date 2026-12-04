# Milestones

A milestone is one rung: an outcome a user could see, proven by checks that existed before the code. The run climbs only as fast as the checks hold.

## Shape of a milestone

- **One outcome**, stated as what someone can do or see when it is finished. "The API layer" is a layer, not an outcome.
- **One to five exit checks.** Each is a command, or a named demo, with a threshold, run on the real target. A horizontal milestone cannot have one, which is how you spot it.
- **An appetite and a due date.** A time box, not an estimate. When it is spent, cut from the cut-first list by decision. The run never extends itself.
- **A cut-first list**, written before the work starts.
- **At most twelve slices.** More means it is two milestones: split it in `ROADMAP.md` with a `ledger decide`.
- **Three to seven milestones** in a roadmap, counting M0. M1 is one closed loop of the hardest capability, end to end and narrow. Later milestones widen it.

Each requirement belongs to exactly one milestone. Plan slices for the current milestone only; a plan for M4 written during M1 is a guess.

## Milestone 0

Checks first, then the thinnest real path. Nothing else is built until both exist.

1. **A check for every `AC`**, built with `../../build-harness/SKILL.md` and seen failing for the right reason before the code it judges exists. A check that has never failed proves nothing. One slice per check (`M0.W0-<check>`); a fixture set several checks share is its own slice. Checks run on fixtures or a disposable copy unless the Brief's guardrails allow real data.
2. **A smoke check**: one command that drives the real path the way a user would and fails within a minute when the path is broken. Every resumed session reruns it before new work.
3. **A walking skeleton**: the smallest end-to-end function through every layer, on the real target, started by one command. It need not use the final design.
4. **What a new project must make true**, because every sibling skill presumes it:
   - a default branch to branch from, with a first commit;
   - one command each to install, test, start and smoke-check, written in a short `AGENTS.md` from `../../istack-mode/templates/agents-md.md` with pointers to the documents;
   - a gate that runs the tests on every change (CI, or a script at T1);
   - a target to prove things on, even if it is the local machine.
5. **For an existing codebase**: baseline numbers captured from the unchanged state, and an equivalence check (same inputs, same outcomes) before any change. The baseline is what every later check compares against.

Then lock the checks. Record their paths and the commit in the checkpoint. From here a change to a check needs a `ledger decide` entry, and the verifier reads the diff of every locked path.

## The lead

You are the lead. Your context has to last the whole run.

- Plan, dispatch, check and record. Workers write the code, even for one slice. Take over only as `../../fan-out/SKILL.md` step 7 says, and record it.
- Read narrowly: `ledger resume`, the current milestone's section, the handbacks. Start each milestone from the ledger, not from memory.
- Shared pieces (a contract, a schema, a shared file) are wave-1 slices with one owner.
- Add two standing lines to every worker brief: "No stubs, no TODOs, no demo-only path", and "The locked checks are off limits; report a check you believe is wrong".
- Things you find on the way that serve the goal are yours to fix, as their own slice. Things that need a person go to `ledger block` with one exact command, and the rest of the work continues (`no-homework`).

## The verifier brief

In Claude Code, start the pack's `verifier` subagent. On a host without it, start a fresh agent with this brief. Either way it gets the contract and the target, and nothing the builders said.

```
You are closing milestone M<n> of <task>. You did not build it. Judge only what you can observe.
Contract: <the goal's AC lines>; <the milestone's section of ROADMAP.md, pasted>
Target: <how to reach the running system>, expected commit <sha>
Locked checks: <paths>, locked at <sha>; decisions that changed them: <ids, or none>
Worktree: <a detached worktree at the milestone head>
For each exit check: restate it as condition, metric and threshold; confirm the target serves the expected
commit; run it; give one verdict (VERIFIED, NOT VERIFIED or INCONCLUSIVE) with the observed value.
For each requirement the milestone covers: it exists, it is real (no stub, hard-coded answer or
demo-only path), and it is wired into the path a user takes.
Also report: any change to a locked check without a decision; skipped or deleted tests, removed assertions,
TODO or not-implemented markers in the milestone's diff; the test count against the baseline.
Write the record to <run/evidence/M<n>.md> from skills/istack-mode/templates/evidence.md, one table per
claim, naming the requirement ids each claim proves. Edit nothing else. Don't fix what you find. A check you could not run is INCONCLUSIVE.
```

A failed or inconclusive verdict becomes new slices in the same milestone. The milestone closes when a later close gives all `VERIFIED`.

## Hold or raise the rung

After each close, run `ledger metrics` and save the output beside the evidence record. Start the next milestone only when every verdict is `VERIFIED` and none of these hold signals is set:

| Signal | Hold when |
|---|---|
| Verdicts | Any `NOT VERIFIED` or `INCONCLUSIVE` |
| Rework | More than about a third of the milestone's slices moved backwards |
| Reverts | Any revert commit since the last close |
| Overdue | A dated item is past its date with no decision |
| Inventory | At the goal's limit |

A hold means the next work is the check or the brief, not more scope. Two failed closes on the same milestone stop the run: set the goal `blocked` with what you tried and ask. The numbers are starting points; tune them in a retro from what real runs show.

When a milestone closes cleanly and inside its appetite, the next rung may be bigger. When it does not, the next one is smaller.

## Budgets and stops

- A spent appetite cuts scope by decision. A duration is not a finish condition, and neither is a full context window.
- Under a goal line `- Keep going: N` the ledger's Stop hook keeps you on open rows. To stop on purpose, record the human-only step with `ledger block`, then set the goal `blocked` or `paused` with a reason (`../../ledger/references/commands.md`, Keep going). Never add or raise that line yourself.
- Near a usage limit, run `../../istack-mode/playbooks/pause-safely.md`. A later `/ambitious continue` resumes from the ledger.
- The pack cannot count tokens. Spend is bounded by the appetite, twelve slices per milestone, the inventory limit, worker time limits and the keep-going cap.
