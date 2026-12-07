# Playbook: afk-run

The human hands over one or more outcomes and walks away. They come back to a verified ledger.
**Default tier:** T2. **Ledger:** run mode, required.

1. **Intake.** Normalise every input (request, links, pasted messages) into one brief with `intake`.
2. **Charter.** Run `charter`: outcome, Definition of Done on the real system, tier, "won't do without you", which source wins. Ask one numbered round of questions with recommended answers, then proceed on the recommendations if no answer arrives, never above the default tier.
3. **Index the workspace.** Map the repos the goal names from the root `AGENTS.md`. If there is no index, take the read-only inventory from `workspace` steps 1–2; writing the index waits for the human. Record paths and remotes in the next checkpoint.
4. **Plan slices.** Break the outcome into issue-sized slices with `plan-slices`. One issue per change; issue bodies as files. Every acceptance criterion names its check; checks that don't run yet are `W0` slices.
5. **Fan out.** Dispatch workers by wave with `fan-out`, `W0` checks first: brief, worktree, time limit, status board. Past the goal's inventory limit, land and verify before starting more.
6. **Land each change.** For every finished slice, run `review-change`, then `land` (PR, CI, merge queue, release).
7. **Prove it live.** Run `prove-it-live` per slice and once for the whole outcome. Record each verdict.
8. **Report.** Write the summary with `report`, including "Waiting on you" with exact commands.
9. **Clean up.** Run `cleanup` for merged worktrees, branches, processes and temporary config.

**Exit:** every Definition of Done item is `VERIFIED`, or blocked with one exact human step, and the summary is written.
