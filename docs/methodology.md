# The method

**Delegate outcomes. Trust the ledger. Done means seen working.**

istack is a way of working with coding agents when you hand over a whole outcome rather than sit at the keyboard. You state what should be true, agree a short charter once, and walk away. The agent runs the outcome from issue to verified release. You come back to a ledger that tells you what is done, what is blocked on you, and the evidence for each.

It was written from one engineer's real runs: multi-day sessions, hundreds of pull requests, parallel agents in worktrees, specs that arrived as meetings and chat messages. Every rule below traces to something that went wrong or worked in those runs.

## What goes wrong without it

| Failure seen in real runs | What fixes it |
|---|---|
| The agent writes a numbered list of steps for the human to do, when it had a shell. | [`no-homework`](../skills/istack-mode/principles/no-homework.md): do it, hand over only what needs a human, as one exact command. |
| "Tests pass" or "PR merged" is reported as done; the running service still misbehaves. | [`seen-working`](../skills/istack-mode/principles/seen-working.md) and [`prove-it-live`](../skills/prove-it-live/SKILL.md): one verdict per claim, on the real target, with evidence. The ledger accepts `verified` only from a record whose verdict is `VERIFIED`. |
| Work is built faster than anyone can check it, and nothing says when to stop or kill it. | Checks first (`W0` slices in [`plan-slices`](../skills/plan-slices/SKILL.md)), an inventory limit, `ledger metrics`, and keep-or-kill dates in the [`explore`](../skills/istack-mode/playbooks/explore.md) playbook. |
| Context is lost across compactions, days and machines; the agent "remembers" wrongly. | [`ledger`](../skills/ledger/SKILL.md): a fixed goal, a short state, a tracker, decisions and evidence, restored by hooks. |
| Parallel subagents get stuck and nobody notices until the human asks. | [`parallel-and-visible`](../skills/istack-mode/principles/parallel-and-visible.md) and [`fan-out`](../skills/fan-out/SKILL.md): named workers, time limits, an unprompted status board, takeover. |
| A rate limit silently switches the run to a weaker model. | The same principle: never downgrade silently; the profile sets the model policy. |
| Environment facts (accounts, network quirks, tool versions) are re-taught every session. | A private profile at `~/.istack/profile.md`, read at the start of every run ([`istack-setup`](../skills/istack-setup/SKILL.md)). |
| New input mid-run is acknowledged in chat but never reaches the plan. | Goal revisions through the ledger, with the instruction recorded as the reason. |
| Hundreds of installed skills, overlapping and unused. | One entry point, about 30 skills with distinct triggers, a routing eval, and a sprawl audit in setup. |
| Secrets pasted into prompts end up in plain-text history. | [`secrets-stay-out`](../skills/istack-mode/principles/secrets-stay-out.md) and a guard hook that stops the prompt before it is sent. |

## Four ideas

### 1. Delegate outcomes, not tasks
A task is "add a rate limiter". An outcome is "requests over the limit get HTTP 429 on staging, and I've seen it". The agent owns every stage between them: issue, change, review, merge, release, proof. The [charter](../skills/charter/SKILL.md) states the outcome and its Definition of Done in terms of the running system.

### 2. The ledger is how you steer
Long runs outlive any conversation. The [ledger](../skills/ledger/SKILL.md) holds the goal, the state of every change (`todo → doing → pr-open → merged → released → verified`), decisions with reasons, the steps only you can take, and evidence. Because the state lives there, you steer with one-liners: "continue", "status?", "merged 1060, continue". Each one is read against the ledger, not against memory.

### 3. Done means seen working
Merged, released, verified and accepted are four different facts. Verification restates each claim as a check (condition, metric, threshold), confirms the target serves the change, compares before and after, and records `VERIFIED`, `NOT VERIFIED` or `INCONCLUSIVE` with an evidence file. A clear `NOT VERIFIED` is useful; "should work" is not.

### 4. Autonomy follows stakes
The same person wants a team staging service handled with no check-ins and a personal app reviewed after every wave. So autonomy is set per outcome, in the charter:

| Tier | Scope | Agent may | Agent asks before |
|---|---|---|---|
| T0 | Read and explore | Read, search, run tests, write scratch files and throwaway worktrees | Changing the product or anything shared |
| T1 | Personal project | Edit, test, commit locally, review gate per wave | Pushing or anything shared |
| T2 | Team, non-production | Issue → PR → merge → staging deploy → verify | Production, shared infra, spend beyond budget |
| T3 | Production, irreversible | Prepare, dry-run, stage with a rollback | Executing it |

## How a run goes

```mermaid
flowchart LR
  I[Intake<br/>minutes, messages, issues] --> C[Charter<br/>outcome, DoD, tier]
  C --> D[Design] --> P[Plan slices]
  P --> B[Build<br/>fan-out, tdd]
  B --> V[Verify] --> R[Review<br/>independent]
  R --> S[Land<br/>PR, CI, merge, release]
  S --> L[Prove it live]
  L --> Rep[Report<br/>Q / A / evidence]
  Rep --> Learn[Retro]
  Ledger[(Ledger)] -.- C & P & B & S & L & Rep
```

The [`/istack-mode`](../skills/istack-mode/SKILL.md) router picks one of thirteen [playbooks](playbooks.md) and copies its steps into the agent's todo list, so a run follows the same path every time.

## Your part

1. Send the mission: an outcome and its inputs, or just forward the meeting. The [mission template](../skills/istack-mode/templates/mission.md) is copyable.
2. Answer one numbered round of questions, or let the recommended answers stand.
3. Leave.
4. Come back to `SUMMARY.md`: a Question / Answer / Evidence table, then "Waiting on you" with one exact command per item.
5. Steer with one-liners. Run `/retro` when something kept going wrong.

## What it deliberately doesn't do

- **No planning theatre.** The charter is one page and one question round. Plans are slices with acceptance criteria, not documents.
- **No hosted service, database or transcript ingestion.** The ledger is local files written by the agent; hooks only save and restore them.
- **No autonomy past the tier.** Production and irreversible actions are staged with exact commands, never executed without you.
- **No replacement for craft skills you already like.** Use another pack's TDD or review skill if you prefer it; the outcome loop still holds.

See [comparison.md](comparison.md) for how this relates to pstack, agent-skills, the Cursor team kit and Matt Pocock's skills. For how the pack itself is built and how to extend it, see [philosophy.md](philosophy.md) and [evolving.md](evolving.md).
