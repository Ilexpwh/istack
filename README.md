<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.svg">
  <img src="docs/assets/hero-light.svg" alt="istack. Delegate outcomes. Trust the ledger. Done means seen working. 34 skills, 13 playbooks, 12 principles, 2 hooks. Example tracker item W1, Limiter middleware, moving from todo to verified overnight." width="100%">
</picture>

<p align="center">
  <a href="https://github.com/Ilexpwh/istack/actions/workflows/ci.yml"><img src="https://github.com/Ilexpwh/istack/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/version-0.8.0-blue" alt="version 0.8.0">
  <img src="https://img.shields.io/badge/license-MIT-green" alt="MIT licence">
  <img src="https://img.shields.io/badge/hosts-Claude%20Code%20%7C%20Codex-555" alt="hosts: Claude Code and Codex">
  <a href="docs/skillevaluator/README.md"><img src="https://img.shields.io/badge/NVIDIA%20SkillEvaluator%20Tier%201%20gate-34%2F34%20skills-2B4FC6" alt="NVIDIA SkillEvaluator Tier 1 gate: 34 of 34 skills"></a>
  <a href="docs/evaluation.md"><img src="https://img.shields.io/badge/routing%20evals-144%2F144-2B4FC6" alt="routing evals 144 of 144"></a>
</p>

A methodology pack for coding agents, for when you hand over a whole outcome instead of sitting at the keyboard. You say what should be true, agree a one-page charter, and walk away. The agent takes it from issue to verified release, in parallel where it can. You come back to a ledger that answers "is it done?", lists the one command that needs you, and links the evidence for everything else.

It packages one engineer's way of running agents across many repositories (multi-day runs, specs that arrive as meetings, hundreds of pull requests) into one router, 13 playbooks, 34 skills, a ledger engine and two hooks, for Claude Code and Codex.

```
/istack-mode I'll be away until 09:00. Take over and finish this outcome end to end:
Outcome: requests over the per-key limit get HTTP 429 on staging
Done means: merged, released to staging, and seen working under a 200-request burst
Tier: T2. Don't touch production.
```

## Why

Agents are good at tasks. Delegated outcomes fail in the gaps between tasks, and istack closes each gap with a principle, a skill or a hook:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/why-dark.svg">
  <img src="docs/assets/why-light.svg" alt="Six gaps and what closes them. Homework handed back: no-homework. Done without evidence: prove-it-live. Lost context: ledger. Silent parallel failure: fan-out. Re-taught environment: istack-setup. Secrets in prompts: guard hook." width="100%">
</picture>

The full argument is in [docs/methodology.md](docs/methodology.md).

## Quickstart

**Claude Code**
```sh
claude plugin marketplace add Ilexpwh/istack
claude plugin install istack@istack
```

**Codex**
```sh
codex plugin marketplace add Ilexpwh/istack
codex plugin add istack@istack      # then trust the hooks in /hooks
```

**Skills only (any agent that reads SKILL.md)**
```sh
npx skills add Ilexpwh/istack
```

Then run `/istack-setup` once to write your private profile, and start with `/istack-mode`. Walkthrough: [docs/getting-started.md](docs/getting-started.md).

## The method in one picture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/flow-dark.svg">
  <img src="docs/assets/flow-light.svg" alt="How a run goes: 01 Intake, 02 Charter, 03 Design, 04 Plan, 05 Build, 06 Verify, 07 Review, 08 Land, 09 Prove live, 10 Report, 11 Learn. The ledger records goal, tracker, decisions, blockers and evidence at every step." width="100%">
</picture>

One router, [`/istack-mode`](skills/istack-mode/SKILL.md), reads your request, picks a playbook, copies its steps into the agent's todo list, sets the stake tier and keeps the ledger. You steer with one-liners ("continue", "status?", "merged 31, continue"); each is read against the ledger, not the agent's memory.

## Your part

Say what should be true. Then leave.

1. **Send the mission.** An outcome and its inputs, or just forward the meeting minutes or a colleague's message.
2. **Answer one round of questions.** Numbered, each with a recommended answer. If you're already gone, the agent proceeds on the recommendations and records that it did.
3. **Walk away.** Issues, worktrees, parallel workers, PRs, CI, merge, staging release and live checks happen without check-ins inside your tier.
4. **Come back to the summary.** A Question / Answer / Evidence table, then "Waiting on you" with one exact command per item.
5. **Steer with one-liners.** `continue` · `status?` · `merged 31, continue` · `everything deployed?`

What you come back to, from an overnight run (`run/SUMMARY.md`):

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/summary-dark.svg">
  <img src="docs/assets/summary-light.svg" alt="Example run summary. Is it done? 1 of 3 verified; 1 merged, 1 doing (TRACKER.md). What needs me? 1 item, B1 (BLOCKED.md). What was decided? Token bucket per API key (DECISIONS.md). W1 Limiter middleware: verified. W2 Per-key limits in gateway config: merged. W3 Docs, limits and Retry-After: doing. Waiting on you: B1, sign in to the staging deploy CLI with deployctl login --env staging (unblocks W2)." width="100%">
</picture>

## Principles

| | |
|---|---|
| **Delegation** | [outcome-not-task](skills/istack-mode/principles/outcome-not-task.md) · [no-homework](skills/istack-mode/principles/no-homework.md) · [autonomy-by-stakes](skills/istack-mode/principles/autonomy-by-stakes.md) |
| **Truth** | [ledger-is-truth](skills/istack-mode/principles/ledger-is-truth.md) · [evidence-not-diary](skills/istack-mode/principles/evidence-not-diary.md) · [seen-working](skills/istack-mode/principles/seen-working.md) |
| **Execution** | [parallel-and-visible](skills/istack-mode/principles/parallel-and-visible.md) · [smallest-change](skills/istack-mode/principles/smallest-change.md) · [check-the-claim](skills/istack-mode/principles/check-the-claim.md) |
| **Safety** | [clean-shared-hosts](skills/istack-mode/principles/clean-shared-hosts.md) · [secrets-stay-out](skills/istack-mode/principles/secrets-stay-out.md) · [denied-means-stop](skills/istack-mode/principles/denied-means-stop.md) |

Agents cite a principle by name when it changes a decision, and only after reading it that session. One line each: [docs/principles.md](docs/principles.md).

## Stake tiers

Autonomy is set per outcome, in the charter, not globally.

| Tier | Scope | The agent may | It asks before |
|---|---|---|---|
| **T0** | Read and explore | Read, search, run tests, write scratch files and throwaway worktrees | Changing the product or anything shared |
| **T1** | Personal project | Edit, test, commit locally; review gate per wave | Pushing, anything shared |
| **T2** | Team, non-production | Issue → PR → merge → staging deploy → verify, no check-ins | Production, shared infra, spend |
| **T3** | Production, irreversible | Prepare, dry-run, stage with a rollback | Executing it |

## Skills

Thirty-four skills by lifecycle phase. Full catalog with descriptions: [docs/skills.md](docs/skills.md).

| Phase | Skills |
|---|---|
| Entry | [`istack-mode`](skills/istack-mode/SKILL.md) · [`ambitious`](skills/ambitious/SKILL.md) · [`istack-setup`](skills/istack-setup/SKILL.md) |
| Intake | [`intake`](skills/intake/SKILL.md) · [`research`](skills/research/SKILL.md) |
| Charter | [`charter`](skills/charter/SKILL.md) · [`grill`](skills/grill/SKILL.md) |
| Design | [`architect`](skills/architect/SKILL.md) · [`frontend-ui`](skills/frontend-ui/SKILL.md) |
| Plan | [`plan-slices`](skills/plan-slices/SKILL.md) |
| Build | [`fan-out`](skills/fan-out/SKILL.md) · [`tdd`](skills/tdd/SKILL.md) · [`diagnose`](skills/diagnose/SKILL.md) |
| Verify | [`prove-it-live`](skills/prove-it-live/SKILL.md) · [`build-harness`](skills/build-harness/SKILL.md) · [`verify-kit`](skills/verify-kit/SKILL.md) |
| Review | [`review-change`](skills/review-change/SKILL.md) · [`show-the-work`](skills/show-the-work/SKILL.md) · [`security-check`](skills/security-check/SKILL.md) · [`threat-model`](skills/threat-model/SKILL.md) · [`subtract`](skills/subtract/SKILL.md) · [`performance`](skills/performance/SKILL.md) |
| Ship | [`land`](skills/land/SKILL.md) · [`deploy-safely`](skills/deploy-safely/SKILL.md) · [`cleanup`](skills/cleanup/SKILL.md) |
| Report | [`report`](skills/report/SKILL.md) · [`draft-message`](skills/draft-message/SKILL.md) · [`systemview`](skills/systemview/SKILL.md) · [`techreport`](skills/techreport/SKILL.md) |
| Ledger | [`ledger`](skills/ledger/SKILL.md) · [`handoff`](skills/handoff/SKILL.md) · [`pickup`](skills/pickup/SKILL.md) |
| Learn | [`retro`](skills/retro/SKILL.md) |
| Workspace | [`workspace`](skills/workspace/SKILL.md) |

Every skill follows one template ([docs/authoring.md](docs/authoring.md)): a trigger-first description, When to use / Not for, steps that each end in *Done when*, a Red flags table drawn from real runs, a Verify checklist, and an exact Reply shape.

**Subagents** (Claude Code): [`worker`](agents/worker.md), [`reviewer`](agents/reviewer.md), [`verifier`](agents/verifier.md), [`security-auditor`](agents/security-auditor.md), [`ci-watcher`](agents/ci-watcher.md).

## Playbooks

| Playbook | For |
|---|---|
| [afk-run](skills/istack-mode/playbooks/afk-run.md) | Hand over outcomes and walk away |
| [meeting-to-shipped](skills/istack-mode/playbooks/meeting-to-shipped.md) | Minutes or a message thread become verified work |
| [steer](skills/istack-mode/playbooks/steer.md) | "continue", "status?", "merged X, continue" |
| [pickup-or-takeover](skills/istack-mode/playbooks/pickup-or-takeover.md) | New session on old work, or a stuck agent |
| [bug-fix](skills/istack-mode/playbooks/bug-fix.md) · [feature](skills/istack-mode/playbooks/feature.md) | The core delivery paths |
| [explore](skills/istack-mode/playbooks/explore.md) | Build several variants, cut most, keep or kill the rest by a dated threshold |
| [review-a-pr](skills/istack-mode/playbooks/review-a-pr.md) | Explain, review, draft the review and the reply |
| [research](skills/istack-mode/playbooks/research.md) | A cited answer from authoritative sources |
| [personal-project](skills/istack-mode/playbooks/personal-project.md) | T1: local commits and a gate per wave |
| [infra-change](skills/istack-mode/playbooks/infra-change.md) | Deploy config and cloud resources, with a rollback |
| [pause-safely](skills/istack-mode/playbooks/pause-safely.md) · [retro](skills/istack-mode/playbooks/retro.md) | Stop cleanly; learn from the run |

A goal that starts from an idea, or asks for the 10x version, goes to [`/ambitious`](skills/ambitious/SKILL.md) instead. It raises the goal to the hardest version that can be checked, researches prior art, writes a short PRD, architecture and roadmap, builds the checks first, then runs the `feature` playbook once per milestone, each closed by a fresh verifier.

## The ledger

One local, git-ignored ledger per outcome, written by the agent through a small CLI (`skills/ledger/scripts/ledger.py`, Python standard library) and restored by hooks after compaction or a restart.

```
.context-ledger/tasks/<outcome>/
  GOAL.md        objective, constraints, acceptance criteria; changed only by explicit revision
  STATE.md       current state, decisions, verification, dead ends, next actions, open questions
  HANDOFF.md     generated recovery packet
  run/
    SUMMARY.md   Question / Answer / Evidence, then "Waiting on you" with exact commands
    TRACKER.md   todo → doing → pr-open → merged → released → verified (| blocked | dropped)
    DECISIONS.md BLOCKED.md GLOSSARY.md evidence/
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/ledger-dark.svg">
  <img src="docs/assets/ledger-light.svg" alt="Tracker states todo, doing, pr-open, merged, released, verified; blocked or dropped from any state, each with a reason. Gates: pr-open needs a PR, verified needs evidence, complete means complete. Example evidence file run/evidence/w1-staging.md: claim, target, baseline, treatment, verdict VERIFIED." width="100%">
</picture>

Merged, released, verified and accepted are four different facts, and the engine keeps them apart:

- **`pr-open` needs a PR.** The tracker won't record the state without the link.
- **`verified` needs evidence.** An evidence file or URL must exist: claim, target, baseline, treatment, verdict.
- **Complete means complete.** The outcome can't close while any item is unfinished or any blocker is open.

See a real (synthetic) one in [examples/afk-run](examples/afk-run/).

## The workspace map

Real work crosses repositories. [`/workspace`](skills/workspace/SKILL.md) gives agents an index of where each repository lives and a map of how they depend on each other, and a script checks both against the code.

```
<workspace root>/
  AGENTS.md        routing rules, and one pointer line per repository
  map/<name>.md    one connection card per repository
```

```
## Depends on
- billing (http): charges and refunds orders. At `src/clients/billing.ts:3` has `billing-svc`.

## Used by
- web (http): lists and places orders. From `map/web.md`.
```

- **Every line cites code.** A card holds edges, one cited line each, and no summary. Used by is generated from the other cards, so read it before you change what a repository offers.
- **The map says when it is stale.** `stale` reads the cited lines again at HEAD. A changed line, a new edge, a renamed file, or a new use of something the card ruled out turns the card stale or broken. A card is stamped only when every token is on the line it cites.
- **The ledger uses it.** Tracker rows name their repository and branch, and the first time a session works in a repository the hook says what it depends on and what uses it.

## The verification kit

Every session used to work out again how to start a product and how to drive it. [`/verify-kit`](skills/verify-kit/SKILL.md) writes that down once, in the repository, and a script says which part of it the code has moved under.

```
<repository>/.verify/
  README.md            Launch, Doctor, Drive, Evidence, Cleanup, Helpers, Checks
  features/<name>.md   one user journey: how to reach it, how to drive it, what proves it
  helpers/             the scripts the kit calls
  evidence/            what drives captured; never committed
```

```
---
feature: search-notes
covers: notes/search.py, notes/server.py
checked: 2026-12-08 50abf13d5e4d sha256:8f577d807309
---
```

- **It was run before it was written down.** Doctor passed against a running instance and failed against a stopped one, each journey was seen failing once before a pass counted, and a fresh agent drove one journey from the pointer line alone.
- **It says when it is stale.** A journey names the code that is its own. `stale` lists the journeys whose code changed since they were last driven, and `/verify-kit audit` drives those and the three oldest stamps.
- **A stamp is a claim, not a verdict.** It says someone drove the journey against that code. `stale` can only add work, `check` never fails because a journey is stale, and a verdict on a change still comes from [`prove-it-live`](skills/prove-it-live/SKILL.md) on the target.

## Hooks

| Hook | Does |
|---|---|
| Ledger | Restores the goal, state and run section at session start and after compaction, from wherever the agent has `cd`'d to; checkpoint reminders; writes `HANDOFF.md` before compaction and at stop. Answers a status question with the tracker rows as stored. Holds a stop once when a command with `gh pr create` in it printed a pull request's address that no tracker row records. Tells the agent, without holding anything, when git's reflog records a merge this session's command names and the branch's row doesn't say so. In a workspace with a map, tells a session what a repository depends on and what uses it the first time it works there. When a goal carries `- Keep going: N`, it keeps the agent on open tracker rows, within that cap. |
| Guard | Stops a prompt that contains a secret before it reaches the model. Denies `git reset --hard`, force-push, `git clean -f`, bare `git stash` and literal secrets in shell commands. |

`ISTACK_GUARD=off` turns the guard off; `ISTACK_GUARD_SECRETS=warn` downgrades prompt blocking to a warning; `ISTACK_SYNC_GUARD=warn` or `off` stops the ledger hook holding a stop. Details: [docs/compatibility.md](docs/compatibility.md).

## Compatibility

| Host | Skills | Playbooks | Subagents | Hooks |
|---|---|---|---|---|
| Claude Code | ✓ | ✓ | ✓ | ✓ |
| Codex | ✓ | ✓ | workers follow `worker.md` | ✓ (trust in `/hooks`) |
| Other `SKILL.md` agents (`npx skills`) | ✓ | ✓ | — | — |

Python 3.10+ on macOS or Linux for the ledger and hooks. Context cost in Claude Code: about 3.6k tokens of skill descriptions in every session (`claude plugin details istack`); a skill's body loads only when it is used.

## How it compares

| | Stance | What istack took from it |
|---|---|---|
| [pstack](https://github.com/cursor/plugins/tree/main/pstack) | Go deep first, then fan out; no planning. | Router to playbooks, citable principles, worker contract, run-proven review |
| [agent-skills](https://github.com/addyosmani/agent-skills) | Senior-engineer discipline at every lifecycle step. | Lifecycle phases, Red flags and Verify sections, routing evals in CI |
| [Cursor team kit](https://github.com/cursor/plugins/tree/main/cursor-team-kit) | Concrete PR, CI and verification procedures. | CI babysitting rules, three-verdict verification, CLI and UI harnesses |
| [mattpocock/skills](https://github.com/mattpocock/skills) | Small composable skills; the human stays in control. | Grilling with recommended answers, glossary and gated decisions |
| **istack** | **Delegate the outcome and walk away.** | **Adds the run ledger with evidence gates, stake tiers, meeting intake and a guard hook** |

They combine well. What istack borrowed from each, and what it adds: [docs/comparison.md](docs/comparison.md). Measured side by side with [NVIDIA SkillEvaluator](docs/skillevaluator/README.md#compared-with-six-engineering-packs), 12 of istack's 30 skills have no close counterpart in any of six well-known packs, and those 12 are the delegation layer.

## Checked, not claimed

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/scorecard-dark.svg">
  <img src="docs/assets/scorecard-light.svg" alt="361 tests pass; 144 of 144 routing prompts reach their skill and 88 of 88 near-misses don't; 7 of 7 checks in a live Claude Code bug-fix run; 34 of 34 skills pass the NVIDIA SkillEvaluator Tier 1 gate in CI." width="100%">
</picture>

| | Result | Command |
|---|---|---|
| Unit and integration tests | **361 pass** (ledger engine and its hooks, run mode, the workspace map scripts, the verification kit's checker, guard, installer, session miner, systemview scripts, the ambitious document checker) | `python3 -m unittest discover -s tests` |
| Routing evals | **144/144** prompts reach the right skill; **88/88** close-sounding prompts don't | `python3 evals/routing/run.py` |
| Behaviour eval | **7/7** checks when a real Claude Code session fixed a planted bug end to end | `evals/behaviour/run.sh claude` (manual; spends tokens) |
| CI | **4/4** jobs green: Ubuntu and macOS, Python 3.10 and 3.14 | [ci.yml](.github/workflows/ci.yml) |
| Structure and secrets | Every skill against the template, links, manifests, every hook command for both hosts, a secret scan | `python3 scripts/validate.py` |

### Evaluated with NVIDIA SkillEvaluator

We ran NVIDIA's open-source [SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator) 1.4.0 on istack and six well-known engineering packs (236 skills):

- **34 of 34 skills pass the Tier 1 gate in CI**, with reviewed baselines for known false positives. As first shipped, 25 of 30 passed outright, the second-highest rate of the seven packs.
- **Zero schema failures**, one of three packs with none.
- **Quality 88.2 / 100 (grade B)**, with every skill above the pass mark.
- **No exploitable security finding.** All 39 critical and high scanner hits were reviewed; most are warnings in the text that forbid the risky command.
- **Every skill loads in all 7 agent harnesses checked** (Claude Code, Codex, Copilot CLI, OpenCode, OpenClaw, Hermes, pi). None is dropped, though some harnesses ignore features such as user-only skills.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/tier1-packs-dark.svg">
  <img src="docs/assets/tier1-packs-light.svg" alt="Share of skills passing every blocking SkillEvaluator Tier 1 check, as each pack ships: Cursor Team Kit 100% (18 of 18), istack 83% (25 of 30), pstack 81% (48 of 59), superpowers 53% (8 of 15), addyosmani/agent-skills 50% (13 of 26), mattpocock/skills 26% (7 of 27), gstack 0% (0 of 61)." width="100%">
</picture>

Full results, the comparison table, the security triage and what changed after the first run: [docs/skillevaluator](docs/skillevaluator/README.md). This is a self-run evaluation with a public tool, not an NVIDIA certification. Live agent evaluation (Tier 3) has not run yet.

See [docs/evaluation.md](docs/evaluation.md) for how each layer works.

## How it's built, and how to grow it

Every rule here traces to something observed in real runs. The [evidence register](docs/evidence.md) links each observation (E1–E20) to the principle, skill, hook or engine check that encodes it. [docs/philosophy.md](docs/philosophy.md) explains the build rules: evidence first, one entry point, progressive disclosure, structure over prose, descriptions as routing code, a public method with a private profile.

To improve the pack from your own work, open this repository in Claude Code or Codex and hand it evidence:

```
/evolve-stack Mine my sessions in ~/work/api since 2026-12-01 and update the stack.
/evolve-stack Process everything in evolve/inbox.
/evolve-stack Here is an idea: <the problem, one example, what you'd like>.
```

The maintainer skill mines sessions with secrets and private terms redacted. It matches each lesson against the register, rates it, and puts it on the highest rung that can enforce it (hook, engine check, validator, principle, playbook, skill, reference). It then runs the full checks and stops before pushing. The workflow is in [docs/evolving.md](docs/evolving.md) and the maintainer contract in [AGENTS.md](AGENTS.md).

## Credits

Built on ideas from [pstack](https://github.com/cursor/plugins/tree/main/pstack) by Lauren Tan, [agent-skills](https://github.com/addyosmani/agent-skills) by Addy Osmani, the [Cursor team kit](https://github.com/cursor/plugins/tree/main/cursor-team-kit), [Matt Pocock's skills](https://github.com/mattpocock/skills), Cloudflare's [security-audit skill](https://github.com/cloudflare/security-audit-skill), AI Hero's [Home Repo pattern](https://www.aihero.dev/the-home-repo-pattern), the Interpretable Context Methodology ([icm-architect](https://github.com/RinDig/icm-architect)), OpenAI's [Harness engineering](https://openai.com/index/harness-engineering/) and Anthropic's [context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents) writing. All prose and code here is original; each skill credits its sources. More in [docs/research.md](docs/research.md).

The ledger engine began as [context-ledger](https://github.com/Ilexpwh/context-ledger).

## Privacy

istack collects nothing and sends nothing. Its hooks and scripts run locally on the Python standard library and make no network calls. The ledger and your private profile stay on your machine. Your agent's own provider terms still apply to what the agent sends.

## Contributing

Changes need an observed failure from a real run or a concrete gap. See [CONTRIBUTING.md](CONTRIBUTING.md) and [SCOPE.md](SCOPE.md).

## License

[MIT](LICENSE)
