# Research and design rationale

This page lists the sources behind ilex-stack. All prose and code here is original; the projects below were studied for ideas, not copied or bundled. Findings from papers are not measurements of this pack.

## Methodology sources (reviewed 2026-12-01)

| Source | What it contributed |
| --- | --- |
| [pstack](https://github.com/cursor/plugins/tree/main/pstack), Lauren Tan (MIT) | Router-to-playbook design, citable principles, worker contract, run-proven review, learning loop from transcripts. |
| [agent-skills](https://github.com/addyosmani/agent-skills), Addy Osmani (MIT) | Lifecycle phases, skill anatomy with rationalizations and verification, routing evals with positive and negative cases. |
| [Cursor team kit](https://github.com/cursor/plugins/tree/main/cursor-team-kit) (MIT) | CI babysitting rules, PR hygiene, three-verdict verification, CLI and UI harnesses, confidence-rated lessons. |
| [mattpocock/skills](https://github.com/mattpocock/skills) (MIT) | Grilling in rounds with recommended answers, glossary and gated decision records, invocation policy. |
| [Cloudflare security-audit](https://github.com/cloudflare/security-audit-skill) (MIT) and [Build your own vulnerability harness](https://blog.cloudflare.com/build-your-own-vulnerability-harness) | Five-part candidate gate, verdicts, demonstrated-impact severity, supply-chain classes. |
| [The Home Repo Pattern](https://www.aihero.dev/the-home-repo-pattern), AI Hero | One routing repository for many code repositories; pointer lines; per-area files at scale. |
| [Harness engineering](https://openai.com/index/harness-engineering/), OpenAI | AGENTS.md as a table of contents; the repository as the system of record; mechanical doc checks. |
| [How Claude Code works in large codebases](https://claude.com/blog/how-claude-code-works-in-large-codebases-best-practices-and-where-to-start), Anthropic | Pointer-only root instructions; plugins for shared setups; one owner for the configuration. |
| [Dynamic context discovery](https://cursor.com/blog/dynamic-context-discovery), Cursor | Fewer details up front; files as the unit agents pull context from. |

The working-style evidence (prompt shapes, frictions, verification habits) comes from the author's own Claude Code and Codex sessions. No transcript content is included in this repository.

## Ledger engine: evidence and related projects

Reviewed 2026-11-09 for the original context-ledger release.

| Source | Relevant observation | Design choice here |
| --- | --- | --- |
| [You don't need long context, §2–5 and Appendix A](https://arxiv.org/html/2611.05306v1) | Frequent compaction and selective input reading preserve much of the tested task performance. Useful compaction retains what enables continuation. | Small state, separate durable goal, selective document reads and checkpoint-before-compaction workflow. |
| [Compact-Bench](https://arxiv.org/abs/2610.31710) | Specific compaction boundaries can damage coding continuations; retaining details and preserving successful continuation are different evaluation targets. | Keep exact evidence pointers and dead ends; test recovery behavior and avoid claiming universal accuracy preservation. |
| [Anthropic: effective context engineering](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents) | Context must be actively curated; compaction and structured notes support extended tasks. | Bounded recovery packets with on-demand retrieval; no automatic loading of all memory. |
| [Anthropic: effective harnesses for long-running agents](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents) | Agents benefit from persistent progress artifacts and incremental work between sessions. | Explicit acceptance criteria, verification evidence and a concrete next action. |
| [planning-with-files](https://github.com/OthmanAdi/planning-with-files) | Local planning files, task selection and recovery are a practical agent interface. | Human-readable files, explicit chat bindings and narrow skills; compare this existing project before adding another memory system. |
| [claude-mem](https://github.com/thedotmack/claude-mem) | Automatic observation capture and later context retrieval address persistent agent memory. | A smaller local-only approach: no transcript ingestion, database or extra model call. This sacrifices automatic semantic capture. |

## What follows from the paper, and what does not

The paper's EoCC pattern motivates periodic checkpointing. Selective file reading motivates the Markdown index. SAC motivates keeping a state that could support a fresh invocation after a short stretch. This package does **not** force one action per context, train the proposed semantic state-space model, or reproduce the paper's evaluation. Character budgets and reminder intervals are implementation defaults, not experimentally established optimal thresholds.

Separate goal revisions, host/session bindings, optimistic checkpoint revisions and filesystem integrity checks are engineering choices made for this package. They address practical failure modes beyond the paper's core experiment: goal drift, selecting another chat's task, overwriting newer state and trusting stale files.

## Host source of truth

- [OpenAI plugin packaging](https://developers.openai.com/plugins/build/plugins): portable manifest, compatibility overlay and marketplace layout.
- [OpenAI hooks](https://learn.chatgpt.com/docs/hooks): event schemas, trust, PreCompact and compact-time SessionStart behavior.
- [Claude plugin manifests](https://code.claude.com/docs/en/plugins-reference): component discovery and plugin-relative paths.
- [Claude hooks](https://code.claude.com/docs/en/hooks): event input/output and Stop recursion handling.
- [Claude skills](https://code.claude.com/docs/en/skills): skill loading, command arguments and session/path substitutions.
- [Claude marketplaces](https://code.claude.com/docs/en/plugin-marketplaces): local marketplace registration and distribution.

The implementations intentionally keep host-specific output separate. Current Context7 material and the official pages were checked; where summaries differed, the fetched official host documentation determined the adapter behavior.

## Tradeoffs

Maintaining a checkpoint costs time and tokens. Tool-count reminders are cheap but cannot see the actual remaining context budget. A conservative dirty-tree warning can be noisy but avoids presenting a Git status signature as proof of unchanged code. No transcript capture reduces accidental retention of sensitive input, but unsaved facts can be lost. The agent should checkpoint at meaningful milestones while it still has the necessary context.
