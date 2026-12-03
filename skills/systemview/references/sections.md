# Systemview sections

What each section of `assets/systemview.html` holds. Section ids are fixed; `check_report.py` checks them. Headings state a claim ("One API and two workers share a database"), not a topic ("Architecture").

| # | id | Holds | Built from |
|---|---|---|---|
| 1 | `overview` | What the system does and for whom; a facts grid of 6 to 8 counts; the rules the code enforces; a glossary | Inventory totals, docs, entry points |
| 2 | `map` | Context and container diagram (callers, our deployables, stores, external systems), then the layer stack with every component | Module cards, manifests, deploy files |
| 3 | `features` | What it does: Capability, Who uses it, Entry point with `path:line`, Modules, Status | Routes, commands, screens |
| 4 | `modules` | Module, Responsibility, Key files, Depends on, Used by, Lines, Tests | Inventory modules and imports, module cards |
| 5 | `flows` | 3 to 7 flows: a diagram, numbered steps (actor, action, `path:line`, tag) and a "when it fails" note | Traced code, test runs |
| 6 | `interfaces` (optional) | Boundary, Transport, Format and limits, Who may call, Code | Route handlers, schemas, auth middleware |
| 7 | `data` | Entity diagram of the core 5 to 15 entities, then Store, Holds, Written by, Read by, Schema; config and secrets by name | Schemas, migrations, models, env names |
| 8 | `operations` | Unit, Runs as, Built by, Deployed by, Config; CI gates, schedules, logs, metrics and alerts | Dockerfiles, workflows, IaC |
| 9 | `risks` | Finding, Evidence, Severity, Known as; then Unknowns | Test counts, churn, fan-in, reading |
| 10 | `change-guide` (optional) | To change, Start here, Also touch, Tests: 5 to 8 common changes | Module cards, flows |
| 11 | `sources` | Method (the inventory command, what was read and run, the commit), limits, files and docs read | Your notes |

Delete an optional section rather than leave it thin. Add a section the user asked for between `flows` and `risks`.

## Evidence tags
Tag claims that a reader might doubt, and every finding.

| Tag | Means | Must carry |
|---|---|---|
| `verified` | Read in code at a ref, or seen when run | The `path:line` or the command and its output |
| `inferred` | Reasoned from what was read | What it was inferred from |
| `unverified` | Docs, comments or a person say so; not checked | What would check it |

Write refs as `<code class="ref">path/from/repo/root.py:42</code>` (or `:42-60`, or a folder ending in `/`). The page links them to the pinned commit when the repository has a web address. Never write absolute paths from your machine.

## Diagrams
| Question | Use |
|---|---|
| What are the parts and what crosses between them? | `flowchart LR`, external systems as their own nodes |
| What happens, in order, for one request or job? | `sequenceDiagram`, at most 8 participants |
| What are the entities and how do they relate? | `erDiagram` with the state fields that drive behaviour |
| What states can it be in? | `stateDiagram-v2` |
| Everything that exists, by layer | The layer stack in HTML, not a diagram |

Rules from `../../show-the-work/references/diagrams.md` apply: name nodes as the code does, label every edge, at most 15 nodes, split into an overview plus a zoom. Add a caption that says the figure's type and scope and explains any edge that isn't obvious. Mark changed or proposed parts with `classDef new stroke-width:3px` rather than a fill, so the diagram reads in both themes.

## Colour
Pick one hue (`hue-1` to `hue-6`) per subsystem, deployable or repository, and keep it the same in the layer stack, chips and tables. Never use colour alone to carry meaning; the label says it too.

## Several repositories
Run the inventory once per repository. Add an "Owner repo" column to the modules table and give each repository its own hue. The context diagram shows repositories as subgraphs.

## Updating a map
Keep the section structure. Regenerate with the new commit, put a "Changed since <old sha>" callout at the top of `overview` (what moved, what was added or removed), and refresh every count from a new inventory.
