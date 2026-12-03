---
name: systemview
description: Study a codebase or project and write a detailed system map as one HTML page covering purpose, architecture, features, modules, key request and job paths, storage, build and deploy, risks, and where to change what, with every claim tied to path:line at a pinned commit. Use when the user types /systemview or asks to map the codebase, document the architecture, onboard me to this repo, how is this project structured, give me a system map, an architecture report or a module map. Not for explaining one PR or change (show-the-work) or an analysis, research or design report (techreport).
disable-model-invocation: true
argument-hint: "[repo path or area] [reader]"
metadata:
  phase: report
---

# Systemview

One self-contained HTML page that maps a codebase at a pinned commit (what it does, how it is built, how work flows through it, where it can break and where to change it), with every claim pointing at the code.

## When to use
- Someone new needs to understand a repository, monorepo or set of repositories before working in it.
- The user asks for an architecture, system or module map, or a system overview they can share.
- An earlier map is out of date and the code has moved on.

**Not for:** explaining one PR, branch or run (`../show-the-work/SKILL.md`), a report that analyses, researches or proposes a change (`../techreport/SKILL.md`), or project status (`../report/SKILL.md`).

## Steps
Scripts are in this folder (Claude Code: `${CLAUDE_SKILL_DIR}/scripts/`). Drafts go in `work/` at the workspace root, or the ledger task's `run/evidence/` when one is active.

1. **Scope it.** Name the subject (repository, area or several repositories), the commit, and the reader (default: an engineer new to the code). If the user names sections, keep them. If an earlier map or `ARCHITECTURE.md` exists, read it, and plan an update with a "changed since <old sha>" note instead of a rewrite. *Done when:* you can write "Mapping <subject> at <sha> for <reader>".
2. **Take the inventory.** Run `python3 -I scripts/inventory.py <repo> --json work/systemview-<slug>/inventory.json` once per repository. Read its summary: modules ranked by how many others import them, languages, manifests, integrations, entry points, routes, environment variable names, deploy and CI files, schema hints and churn. *Done when:* you hold the counts and have noted the script's limits.
3. **Read in order.** Read the docs (`README`, `AGENTS.md`, `ARCHITECTURE.md`, ADRs), then manifests, entry points, routing, the core modules, the data layer, jobs and queues, and deploy and CI. Core means the 5 to 10 modules others depend on most, then the largest. Skip vendored, generated and test code except to learn behaviour. Write a card per module: responsibility, key files as `path:line`, public interface, depends on, used by, data owned. For a large codebase, give module groups to parallel subagents with the inventory and a narrow brief, and keep only their cards (`parallel-and-visible`). *Done when:* every module in the table has a card, and each card cites at least one `path:line`.
4. **Trace the key flows.** Pick 3 to 7: the main user journeys, the busiest route, one background job and one failure path. Follow each from trigger to storage or an external system. Each step names the actor, the action and the `path:line`. If a test or a local command exercises the flow cheaply, run it and cite the output. *Done when:* every flow is a list of cited steps with a "when it fails" note.
5. **Map data, interfaces and operations.** Entities and relations come from schemas, migrations and models; record which module writes and reads each store. For each boundary give its transport, format, limits and who may call. Cover deploy units, CI gates, schedules and observability. Configuration and secrets appear as names and where they are read, never values; never open `.env` files. *Done when:* each table is filled from files you read, not from what such systems usually have.
6. **Assess.** Use the inventory's test counts, churn and fan-in plus what you read. Find untested critical paths, single points of failure, hot files and debt. State the invariants the code enforces, including absences ("nothing but the worker writes to `jobs`"). List the unknowns instead of guessing. Add "where to change what" for 5 to 8 common changes. *Done when:* every finding has evidence and a tag, and the unknowns are listed.
7. **Write the page.** Run `python3 -I scripts/new_report.py --kind systemview --sections assets/systemview.html --title "<Subject> system map" --out work/systemview-<slug>.html --repo <repo>`. Fill it following `references/sections.md`. Headings state claims. The layer stack holds every component, and each subsystem keeps one hue throughout. Diagrams follow `../show-the-work/references/diagrams.md`. *Done when:* no placeholder is left.
8. **Check it and test it on a reader.** Run `python3 -I scripts/check_report.py <page> --repo <repo>` until it passes. Then open the page in a browser if you have one, and confirm the diagrams render in light and dark (`seen-working`). Write five questions the reader would ask, have a fresh subagent answer them from the page alone, and fill the gaps it hits. *Done when:* the check passes, the diagrams render, and the page answers all five questions.
9. **Deliver.** If the host can publish a private page (for example Claude Code's Artifact tool), publish it there. Follow the host's design rules for look, and keep these sections. Commit the page into the repository only if asked. *Done when:* the reply carries the path or link.

## Red flags
| If you're thinking | Do this instead |
|---|---|
| "I know this framework, so the structure is obvious." | Read the entry points and the inventory. Describe what this code does, not what such projects usually do. |
| "One big diagram shows everything." | Use the layer stack for the full inventory. Keep each diagram to 15 nodes, as an overview plus zoomed views. |
| "An arrow labelled 'uses' is enough." | Label each arrow with what crosses it: the call, event, table or protocol. |
| "It's probably handled in middleware." | Find it and cite it, or tag it `inferred` and list it under Unknowns. |
| "The README says so." | READMEs drift. Confirm in code, and note where docs and code disagree. |
| "The config has the real hosts and keys; I'll show them." | Give names and where they are read. Never copy values, hosts or accounts. |
| "I'll add the roadmap and current status too." | A map describes the code at a commit. Status belongs in `report` and plans in `techreport`; mixed in, they make the map stale in a week. |
| "Listing every file looks thorough." | Core modules get cards. Generated, vendored and mechanical code gets one line. |

## Verify
- [ ] `check_report.py --repo` passes, and the masthead commit is the one you read.
- [ ] Every module, flow step and finding cites `path:line`, or is tagged `inferred` or `unverified`.
- [ ] Every diagram has 15 nodes or fewer, labelled arrows and a caption, and renders in a browser.
- [ ] Counts come from the inventory or from a command named in the Method section.
- [ ] No secret, config value, hostname, account or absolute local path appears.
- [ ] The reader test ran, and the gaps it found are fixed.

## Reply
```
**Map:** <path or link>: <subject> at <sha>, for <reader>
**Shape:** <one sentence: the system in brief>
**Top risks:** <up to three, each with a path:line>
**Unknowns:** <count>, first: <one line>
**Check:** check_report PASS, <refs> code refs, <n> diagrams; reader test <n>/5
```

## Credits
The bird's-eye view, codemap and invariants stated as absences follow matklad's "ARCHITECTURE.md". Zoom levels and labelled one-way arrows follow the C4 model by Simon Brown. The risks, debt and glossary sections follow arc42's section names. Ranking modules by how many others import them follows the Hermes Agent `code-wiki` skill (Nous Research) and PocketFlow's Tutorial-Codebase-Knowledge. Citing each claim as `path:line` follows deepwiki-open. Checking references against the code follows Swimm. The reader test follows Anthropic's `doc-coauthoring` skill.
