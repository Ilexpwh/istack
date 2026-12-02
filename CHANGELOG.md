# Changelog

## 0.1.0 — 2026-12-01

First release of ilex-stack.

- `/ilex-mode` router with 12 playbooks, 12 principles, a worker contract and templates (mission, brief, meeting brief, PR body, evidence, AGENTS.md, home AGENTS.md).
- 30 skills across the lifecycle: intake, charter, design, plan, build, verify, review, ship, report, ledger, learn, workspace.
- Ledger engine merged from context-ledger 0.1.0, with a new run mode: tracker state machine (`todo → doing → pr-open → merged → released → verified`, plus `blocked` and `dropped`), decisions, blocked items with exact commands, glossary, evidence, and a generated `SUMMARY.md`. Completion refuses while run items or blockers are open.
- Guard hook: stops prompts that contain secrets; denies destructive git on shared hosts and literal secrets in commands.
- Claude Code subagents: worker, reviewer, security-auditor, ci-watcher.
- Packaging for Claude Code and Codex generated from one source, with a drift check; standalone project installer.
- Validation (template, links, hooks, secret scan, private terms) and TF-IDF routing evals in CI.
- Maintainer workflow: `docs/philosophy.md` (how the pack is built), `docs/evidence.md` (register E1–E20), `docs/evolving.md`, the `evolve-stack` maintainer skill with a redacting session miner for Claude Code and Codex transcripts, `evolve/` inbox and log.
