# The document set

Five kinds of file, each short, each with one job. Workers read them instead of asking you. `scripts/check_docs.py` checks the structure; it cannot check the thinking.

## The set

| File | Sections | Budget | Read by |
|---|---|---|---|
| `PRD.md` | Brief (see `brief.md`), Problem and users, Glossary, Requirements, Later, Open questions, Changes | 1,200 words, the Brief at most 600 of them | Slice planning, reviewers, the verifier |
| `RESEARCH.md` | Questions, Findings, Reuse, Not taking, Sources | 1,200 | You, while writing the PRD and the architecture. Workers never need it |
| `ARCHITECTURE.md` | Context, Components, Contracts, Key flows, Test strategy, Risks | 1,200 | Every worker (the sections its slice names), reviewers |
| `adr/NNNN-short-title.md` | A `Status:` line, then Context, Decision, Consequences | 300 each | Workers touching what the decision constrains |
| `ROADMAP.md` | Order and why, then one section per milestone | 700 | You, the verifier, the user |

Over budget is a warning. Over twice the budget fails the check: cut or split.

**PRD requirements.** One heading per requirement, `### R-001: <name> (Must)` or `(Should)`. Below it, one sentence in a fixed shape:

- always true: "The <system> shall <response>."
- on an event: "When <trigger>, the <system> shall <response>."
- in a state: "While <state>, the <system> shall <response>."
- on a fault: "If <fault>, then the <system> shall <response>."
- for an optional part: "Where <feature> is present, the <system> shall <response>."

Then at least one acceptance line, `- R-001.1: <observable result>. Verify: <command> gives <expected>`, and a `Serves: AC<n>` line. A good acceptance line passes this test: someone who never saw the code could tell whether it held. Qualities (speed, recovery, cost) are requirements too, with numbers.

**Research.** Follow `../../research/SKILL.md` for sources and status tags. Reuse is a table: need, candidate, link, licence, how alive it is, and a ring (`../../techreport/references/modes.md`, Rings). For an existing codebase, add what is already in the repository that the build must reuse. Decisions do not live here: a pick becomes a `ledger decide` entry, and a hard-to-reverse one becomes an ADR.

**Architecture.** Write it with `../../architect/SKILL.md`. Contracts get ids (`### C-1: <name>`) and exact signatures, because a worker sees only its own slice and builds against the contract, not against another worker. Components name the paths each one owns and which component owns each piece of state. Test strategy says, for each kind of requirement, which check proves it and the command that runs it. Keep commands and conventions every session needs in the repository's `AGENTS.md`, not here.

**ADRs.** Only for a choice that passes all three gates in `../../architect/SKILL.md` step 5: hard to reverse, surprising without context, and the result of a real trade-off. A fourth test helps: could two workers, building apart, choose incompatibly? Number them, never reuse a number, and supersede instead of deleting. Follow the repository's own ADR folder and format when it has one.

**Roadmap.** `## M<n>: <outcome>` per milestone, then five labelled lines: `Outcome:`, `Covers:` (requirement ids), `Exit checks:` (a list of `- X-<n>.<k>:` lines, each a command or a named demo with a threshold), `Appetite:` with `Due: YYYY-MM-DD`, and `Cut first:`. Shapes and sizes are in `milestones.md`.

## Where they live

- A new project: `docs/`. An existing repository that already keeps documents: `docs/<slug>/`, and extend its own architecture file and ADR folder instead of adding parallel ones.
- Before the charter sets a tier, the PRD is drafted in `work/<slug>/`. Nothing enters the repository earlier.
- Raw notes, transcripts and fetched pages stay in `work/`. Paraphrase them. Name secrets by variable, and keep hosts, accounts and personal details out.

## Ids and traceability

| Id | Defined in | Points to |
|---|---|---|
| `AC1` | The ledger goal; quoted in the Brief | Checked at the end, one evidence record each |
| `R-001`, `R-001.1` | `PRD.md` | `Serves:` an `AC`; covered by exactly one milestone, or listed under Later with a decision id |
| `C-1` | `ARCHITECTURE.md` | Named in the slices that build or consume it |
| `M2`, `X-2.1` | `ROADMAP.md` | The tracker row `M2`; slices `M2.W1-<slot>`; the evidence record `run/evidence/M2.md` |
| `D7` | The ledger's decisions | Cited where a requirement is deferred, a check changes or an ADR is written |

An evidence record names the requirement ids it proves. The `done` stage of the checker fails while a requirement that is not under Later appears in no `VERIFIED` record.

## What never goes in

- Status: checkboxes, "done", owners, dates finished. The tracker holds status (`ledger-is-truth`).
- Slice lists, files to create, class names. Slices are planned one milestone at a time, in the ledger.
- A narrative of progress. That is the checkpoint and the summary (`evidence-not-diary`).
- Secrets, hosts, accounts.

## Frozen and living

- The Brief changes only by goal revision (`../../charter/SKILL.md` step 7), in the user's words. The ledger goal wins when the two differ.
- Requirements and the roadmap change by `ledger decide`, with a dated line under Changes, in the same change as the code or plan they affect.
- A contract changes in the same change as the code that implements it.
- Research is written once. New findings become decisions.
- When a document is wrong, fix the document first and then the code. A patch that contradicts the PRD leaves two truths.

## The plan page

One HTML page for the user, written with `../../techreport/SKILL.md` in plan mode, mini size. It is a snapshot for deciding, never updated afterwards.

| Page section | Filled from |
|---|---|
| Verdict | The Brief's Outcome and Done lines, the first milestone and its date, and each decision you need |
| Context | Problem and users, non-goals |
| Ambition | The Brief's piles |
| Options | The Reuse table, plus doing nothing |
| Design | `ARCHITECTURE.md`: the context diagram and the contracts |
| Rollout | `ROADMAP.md`: milestones with exit checks |
| Risks, Decisions, Sources | Architecture risks, open `block` items with your recommendation, research sources |

Link to the documents; do not restate their lists.
