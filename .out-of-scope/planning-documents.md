# Long planning documents

**Decided:** 2026-12-01. **Reason:** In delegated runs the plan that matters is a one-page charter (outcome, Definition of Done, tier) plus slices with acceptance criteria. Multi-page specs are rarely read again and drift from the code. For fuzzy outcomes, `grill` settles decisions into the ledger instead.

**Narrowed:** 2026-12-03. A design proposal written for people to decide on is now `techreport` plan mode (evidence E26). What stays out of scope is the long document as the run's working plan: once a plan is approved, the work goes to `charter` and `plan-slices`, and the report is not kept current as a task list.

**Narrowed:** 2026-12-05. A build that starts from an idea has no code to be the spec, and the ledger is private to the run, so `ambitious` keeps a short document set in the project's `docs/`: a PRD that opens with the brief, research, architecture, a roadmap of milestones, and ADRs for hard-to-reverse choices (evidence E32). Each has a word budget and a script checks them. Still out of scope: a document that holds status, a slice list, or anything past twice its budget. The tracker tracks the work, slices are planned one milestone at a time, and the goal wins when a document disagrees with it.
