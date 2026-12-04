---
name: istack-mode
description: Entry point for outcome delegation. Routes a request to one of the istack playbooks (AFK run, meeting to shipped, bug fix, feature, experiment with prototype variants and keep or kill them, review a PR, research, steer, pick up or take over, pause, retro), sets the stake tier and keeps the ledger. Use when the user types /istack-mode, says they will be away or AFK and will check back in the morning, asks the agent to take over or own the outcome, or hands over work to finish end to end without check-ins.
disable-model-invocation: true
argument-hint: "[outcome, minutes URL, PR, or steering like 'continue']"
metadata:
  phase: entry
---

# istack-mode

Turn a request into a playbook, run it to a verified outcome, and keep the ledger as the source of truth.

## When to use
- The user hands over an outcome ("take over", "I'll be AFK", "get it merged, deployed and verified").
- The user starts from a meeting, a colleague's message, an issue or a PR.
- The user steers a run that is already going ("continue", "status?", "merged 1060, continue").

**Not for:** a one-line question or a single edit. Answer it directly.

## Steps
1. **Load context.** Read the profile at `$ISTACK_PROFILE` or `~/.istack/profile.md` if it exists: accounts, network quirks, model policy, reply language, tier defaults. Read the active ledger if one exists (`../ledger/SKILL.md`). *Done when:* you can state the profile facts and the ledger task in one line each, or that none exist.
2. **Pick one playbook.** Match the request to the table below. If two fit, pick the one whose first step is cheaper and say which you picked and why.

   | Signal in the request | Playbook |
   |---|---|
   | "AFK", "take over", "get it all done", a list of outcomes | `playbooks/afk-run.md` |
   | Meeting minutes, a recording link, pasted colleague messages | `playbooks/meeting-to-shipped.md` |
   | "continue", "go ahead", "status", "merged X", a one-line nudge | `playbooks/steer.md` |
   | New session on old work, "resume", "pick up", "take over that agent" | `playbooks/pickup-or-takeover.md` |
   | A bug report, stack trace, failing check, "broken" | `playbooks/bug-fix.md` |
   | A new capability with acceptance criteria | `playbooks/feature.md` |
   | "try a few versions", "prototype", "experiment", "which approach works better", keep or kill by a date | `playbooks/explore.md` |
   | A product or project idea to build from scratch, "10x", "100x", "moonshot", a whole-codebase transformation with a number in it | `../ambitious/SKILL.md` (a skill; its Steps are the playbook) |
   | A PR or diff to review, "show me the work" | `playbooks/review-a-pr.md` |
   | "research", "with authority", "compare", "what do others do" | `playbooks/research.md` |
   | A personal or prototype repo, "don't push" | `playbooks/personal-project.md` |
   | Deploy config, GitOps, infrastructure, cluster changes | `playbooks/infra-change.md` |
   | "pause", going offline, usage limit close | `playbooks/pause-safely.md` |
   | "what went wrong", "learn from this", "why did you keep" | `playbooks/retro.md` |

   *Done when:* one playbook is named.
3. **Copy the playbook into the todo list.** Copy its steps verbatim, one todo per step. Don't merge, skip or reorder steps; if a step doesn't apply, mark it done with the reason. *Done when:* the todo list mirrors the playbook.
4. **Set the stake tier.** Use the tier from the charter, else the playbook default, else the profile default. Read `principles/autonomy-by-stakes.md`. *Done when:* the tier, its "won't do without you" list and the playbook's name (`- Playbook: <name>`) are written in the ledger goal.
5. **Run the steps.** Each step names a sibling skill; read `../<skill>/SKILL.md` and follow it. Subagents must read `worker.md` first (`../fan-out/SKILL.md` explains briefs). Checkpoint the ledger after every milestone. *Done when:* every todo is done or recorded as blocked with an exact human step.
6. **Cite principles.** When a principle changes a decision, name it and the choice it changed. Cite only principles you read this session from `principles/`. *Done when:* the reply lists them.

## Examples
```text
/istack-mode I'll be away until 09:00. Take over: requests over the per-key limit get HTTP 429 on staging. Tier T2.
  → afk-run: goal with tier T2, slices W1–W3 to workers, ledger task rate-limit, summary waiting at 09:00
/istack-mode here are today's meeting notes, ship what we agreed
  → meeting-to-shipped: a brief with action items, then one tracker item per item
/istack-mode continue
  → steer: read the ledger, resume the next open item, reply with what moved
```

## Scripts
| Script | Runs | What it does |
|---|---|---|
| `scripts/guard.py` | As a hook on every prompt and every Bash call, in both hosts | Blocks secret-shaped prompts; denies hard reset, force-push, `git clean -f`, bare stash and literal secrets in commands |

## Red flags
| If you're thinking | Do this instead |
|---|---|
| "I'll write the steps for the user to run." | Run them. Hand over only what needs a human, as one command (`no-homework`). |
| "Tests pass, so it's done." | Check the running target and record a verdict (`seen-working`). |
| "The worker has been quiet a while; it's probably fine." | Inspect it now, then nudge, restart or take over (`parallel-and-visible`). |
| "The rate limit hit, I'll quietly continue on a smaller model." | Say so, record it, and ask or wait per the profile's model policy. |
| "The classifier blocked it; a script will get around that." | Record it in `blocked` and move on (`denied-means-stop`). |
| "I remember where we were." | Read the ledger and check the live state first (`ledger-is-truth`). |

## Verify
- [ ] One playbook was chosen and copied into the todo list.
- [ ] The ledger has a goal with tier, Definition of Done and "won't do without you".
- [ ] Every finished item has a verdict and evidence path in the tracker.
- [ ] Every open item is either running with a named owner or in `blocked` with an exact command.

## Reply
Lead with the answer, in the profile's reply language:
1. **Outcome:** one line, plus counts by state (verified / in progress / blocked).
2. **Table:** Question | Answer | Evidence, for the questions the user would ask next.
3. **Waiting on you:** numbered, one exact command or click each. Omit if empty.
4. **Principles applied:** name → the choice it changed.
5. **Ledger:** path to `SUMMARY.md`.

## Credits
The router-to-playbook shape and "copy steps verbatim into the todo list" follow pstack's `poteto-mode` by Lauren Tan. The single entry point echoes `using-agent-skills` in addyosmani/agent-skills.
