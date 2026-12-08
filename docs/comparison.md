# How it compares

istack stands on four well-known packs. They are good; use them alongside this one if you like. This page says honestly where istack differs and what it borrowed.

## At a glance

| | istack | [pstack](https://github.com/cursor/plugins/tree/main/pstack) (Lauren Tan) | [agent-skills](https://github.com/addyosmani/agent-skills) (Addy Osmani) | [Cursor team kit](https://github.com/cursor/plugins/tree/main/cursor-team-kit) | [mattpocock/skills](https://github.com/mattpocock/skills) |
|---|---|---|---|---|---|
| Core stance | Delegate the outcome, walk away, come back to evidence | Go deep first; one reliable agent, then scale; "the best spec is code" | Senior-engineer discipline at every lifecycle step | Concrete git, PR and CI procedures | The human stays in control; small composable skills |
| Shape | One router, 13 playbooks, 33 skills, ledger engine, hooks | One router, 22 playbooks, ~60 skills incl. 24 principles | ~26 lifecycle skills, 10 phase commands, 5 agents | 18 flat procedures, 2 agents | ~25 skills, user- and model-invoked |
| Where state lives | A local ledger: goal, tracker, decisions, blocked, evidence | Decision log (TSV), session pickup playbook | Spec and plan files | Nothing persistent | Issue tracker, glossary, ADRs |
| "Done" | Seen working on the target, per-claim verdict and evidence | "Prove it works", run-proven findings | Verification checklist per skill | `verify-this` three-verdict check | Red-before-green tests, "it's working if" |
| Planning | One-page charter, one question round, then slices; a short checked document set only for builds that start from an idea | Deliberately none | Spec-first | None | Grill, then spec, then tickets |
| Parallel work | Named waves, worktree per change, time limits, takeover | `swarm`, `arena`, fearless parallelism | Parallel review agents at ship time | CI watcher agent | Parallel implementers for a spec |
| Autonomy | Stake tiers T0–T3, set per outcome | "Just do it"; pause before irreversible | Human checkpoints per phase | Per-skill guardrails | User-driven |
| Hooks | Ledger save and restore, secret and destructive-git guard | None | Session start router, caches | None | One git-guardrails hook (optional) |
| Routing evals | TF-IDF routing in CI | Blind eval playbook | Three tiers incl. CI routing | None | Frontmatter check |

## What istack adds

- **A run ledger with a state machine.** Tracker items can't reach `verified` without an evidence record whose verdict is `VERIFIED`, and the goal can't be marked complete while items or blockers are open. Hooks restore it after compaction.
- **Stake tiers.** The same agent behaves differently on a personal app and a team staging service, and the charter says which.
- **Specs that arrive as meetings and messages.** `intake` turns minutes and chat threads in any language into a brief with decisions, owners and supersessions; `draft-message` closes the loop in the recipient's language.
- **A guard hook.** Secret-shaped prompts are stopped before they reach the model; destructive git on shared hosts is denied.
- **Takeover.** Stuck workers are a named, expected event with a procedure, not a surprise.

## What it borrowed, and from whom

| Idea | From |
|---|---|
| A router that copies a playbook into the todo list verbatim; principles the agent cites by name; a worker contract every subagent reads; "subtract before you add"; run-proven findings | pstack |
| Lifecycle phases; Red flags / rationalization tables; verification checklists; trigger-first descriptions; routing evals with positive and negative cases in CI | agent-skills |
| `gh pr checks` as the CI source of truth; one failure cause per fix; tree-hash check before rewriting PR history; three-verdict verification with baseline and treatment; harnesses for CLIs and UIs; confidence-rated lessons from chats | Cursor team kit |
| Grilling in rounds with recommended answers; glossary and gated decision records; separate policies for user- and model-invoked skills; a scope bar for contributions | Matt Pocock's skills |
| The five-part gate for security findings; demonstrated-impact severity; guidance mode by default; supply-chain classes | [Cloudflare security-audit](https://github.com/cloudflare/security-audit-skill) |
| One home repository that routes to many repositories | [The Home Repo Pattern](https://www.aihero.dev/the-home-repo-pattern), AI Hero |
| AGENTS.md as a table of contents; the repository as the system of record; documents kept true by a script, not by a reminder | [Harness engineering](https://openai.com/index/harness-engineering/), OpenAI |
| A route-only entry file tested by a cold walk; a card that counts as checked only with a date, a commit and citations; recording what a change does not reach; referrers found before content moves, and nothing deleted; the check for file names that differ only by case (`workspace`) | [icm-architect](https://github.com/RinDig/icm-architect) and the ICM paper ([arXiv:2603.16021](https://arxiv.org/abs/2603.16021)) |
| A document is stale when the code it describes has changed, and "can't tell" never counts as current (`workspace` connection cards, `verify-kit` journeys) | agent-skills `documentation-and-adrs` |
| A project's own verification recipe, written down once: interview the repository instead of the user; Launch, Doctor, Drive, Evidence, Cleanup and Helpers; a map of user journeys with four fixed sections; prove it once before handing it over; an upkeep pass with read-only source readers, one live pass and a triage that never papers over a regression (`verify-kit`) | pstack's [`create-verification-skill`](https://github.com/cursor/plugins/blob/main/pstack/skills/create-verification-skill/SKILL.md) and [`maintain-verification-skill`](https://github.com/cursor/plugins/blob/main/pstack/skills/maintain-verification-skill/SKILL.md) |
| Context as a curated, finite resource; notes outside the context window | [Effective context engineering](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents), Anthropic |
| One document, one mode; headings that carry the point; counts true at the commit (`techreport`) | pstack's [`technical-writing`](https://github.com/cursor/plugins/blob/main/pstack/skills/technical-writing/SKILL.md) |
| Bird's-eye view, codemap, invariants stated as absences (`systemview`) | [ARCHITECTURE.md](https://matklad.github.io/2021/02/06/ARCHITECTURE.md.html), matklad |
| Zoom levels and labelled one-way arrows; risks, debt and glossary sections (`systemview`) | [C4 model](https://c4model.com/), [arc42](https://arc42.org/overview) (section names only) |
| Modules ranked by how many others import them; `path:line` on every claim; references checked against code (`systemview`) | Hermes Agent [`code-wiki`](https://github.com/NousResearch/hermes-agent/blob/main/optional-skills/software-development/code-wiki/SKILL.md), [PocketFlow Tutorial-Codebase-Knowledge](https://github.com/The-Pocket/PocketFlow-Tutorial-Codebase-Knowledge), [deepwiki-open](https://github.com/AsyncFuncAI/deepwiki-open), [Swimm](https://docs.swimm.io/new-to-swimm/benefits-of-code-coupled-documentation) |
| Goals and non-goals, alternatives, mini docs; prior art, rollout and rollback (`techreport` plan mode) | [Design Docs at Google](https://www.industrialempathy.com/posts/design-docs-at-google/), [Rust RFC template](https://github.com/rust-lang/rfcs/blob/master/0000-template.md), [Kubernetes KEP template](https://github.com/kubernetes/enhancements/tree/master/keps/NNNN-kep-template) |
| Checks before code; work sorted by risk and by how easy it is to verify; finished-but-unverified work as inventory with a limit; revert rate, decision time and on-time kills as signals; keep-or-kill dates with kill as the default; IMPOSSIBLE.md; dividing an estimate by 30 (`plan-slices`, `ledger`, `explore`, `techreport`) | Addy Osmani, [Your Ambition is your Agent's Bottleneck](https://x.com/addyosmani/article/2128026328871952420) |
| A falsifiable finish line, the harness and baseline before the feature, a judge beside every delegate, never relaxing the finish line (`ambitious`) | pstack's [`figure-it-out`](https://github.com/cursor/plugins/blob/eae858f3b0c8f6feb1cc2b37095d13133261fc58/pstack/skills/figure-it-out/SKILL.md) and [`autonomous-run`](https://github.com/cursor/plugins/blob/eae858f3b0c8f6feb1cc2b37095d13133261fc58/pstack/skills/poteto-mode/playbooks/autonomous-run.md); Lauren Tan's "a little delusional" post |
| Checks that all fail before work starts, a smoke test at the start of each session, a sceptical evaluator in a fresh context; a lead that never implements and "no TODOs" as a constraint; frozen intent beside a living plan (`ambitious`, `verifier`) | Anthropic, [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) and [Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps); Cursor, [Scaling long-running autonomous coding](https://cursor.com/blog/scaling-agents); OpenAI's ExecPlans |
| A stop hook with its own counter, a cap and a no-progress exit (the ledger's keep-going guard) | Anthropic's [`ralph-loop`](https://github.com/anthropics/claude-plugins-official/tree/main/plugins/ralph-loop) plugin and Claude Code's [`/goal`](https://code.claude.com/docs/en/goal); Addy Osmani's "Loop engineering" |
| Requirement ids traced to milestones and exit checks, a verifier that works back from the goal (exists, real, wired), word budgets against document sprawl (`ambitious`) | [spec-kit](https://github.com/github/spec-kit), [Kiro specs](https://kiro.dev/docs/specs), [GSD](https://github.com/open-gsd/gsd-core), [superpowers](https://github.com/obra/superpowers); Birgitta Böckeler's [critique of spec-driven tools](https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html) |
| Kinds of ambition, and validation the agent can run itself; the walking skeleton; appetite and cut-first (`ambitious`) | Felix Rieseberg, "How to be more ambitious"; Alistair Cockburn; [Shape Up](https://basecamp.com/shapeup) |
| Adopt, trial, assess and caution rings; "where we got lucky"; a reader test before handback (`techreport`) | [Technology Radar](https://www.thoughtworks.com/radar/faq), [Google SRE postmortem](https://sre.google/sre-book/example-postmortem/), Anthropic's [`doc-coauthoring`](https://github.com/anthropics/skills/blob/main/skills/doc-coauthoring/SKILL.md) |

All prose in this repository is original. Where a skill uses an idea from these sources, its `## Credits` section says so.

## Lineage

The ledger engine was first published as [context-ledger](https://github.com/Ilexpwh/context-ledger) by the same author: task goals, bounded checkpoints and recovery hooks for Claude Code and Codex. istack merges it, adds run mode, and builds the method around it.
