# parallel-and-visible

Fan independent work out to parallel workers, and keep every worker visible: named, timeboxed, reported without being asked.

## Why
Parallel workers multiply throughput, and they also multiply silent failure. The repeated question in long runs is "are they stuck?". The human should never have to ask it.

## In practice
- Name workers by wave and slot (`W2-api`, `R1-docs`) and give each a written brief and its own worktree.
- Give each worker a time limit and a check-in point. Past it, inspect, then nudge, restart or take over its remaining work.
- Put a status line for every live worker in each progress report.
- Never downgrade the model silently. If a limit forces a change, say so and record it.
- Fan out only independent work. Shared files or ordering constraints mean one owner.
