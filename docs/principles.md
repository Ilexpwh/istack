# Principles

Twelve short rules. Each lives in its own file under [`skills/istack-mode/principles/`](../skills/istack-mode/principles/) so an agent can read one and cite it by name when it changes a decision.

| Group | Principle | The rule |
|---|---|---|
| Delegation | [`outcome-not-task`](../skills/istack-mode/principles/outcome-not-task.md) | Own the whole outcome: issue, change, review, merge, release, proof. |
| | [`no-homework`](../skills/istack-mode/principles/no-homework.md) | Do every step you can. Hand over only what needs a human, as one exact command. |
| | [`autonomy-by-stakes`](../skills/istack-mode/principles/autonomy-by-stakes.md) | Set autonomy from what is at stake (T0–T3), declared once in the charter. |
| Truth | [`ledger-is-truth`](../skills/istack-mode/principles/ledger-is-truth.md) | The ledger is the source of truth; chat and memory are not. Declare which source wins. |
| | [`evidence-not-diary`](../skills/istack-mode/principles/evidence-not-diary.md) | Record state, decisions, checks, dead ends and next actions. Don't narrate. |
| | [`seen-working`](../skills/istack-mode/principles/seen-working.md) | Done means seen working on the real target. Merged ≠ released ≠ verified ≠ accepted. |
| Execution | [`parallel-and-visible`](../skills/istack-mode/principles/parallel-and-visible.md) | Fan out independent work; keep every worker named, timeboxed and reported. Never downgrade silently. |
| | [`smallest-change`](../skills/istack-mode/principles/smallest-change.md) | Make the smallest change that meets the need. Subtract before you add. |
| | [`check-the-claim`](../skills/istack-mode/principles/check-the-claim.md) | A fresh reviewer checks claims by running them. Authors don't review their own change. |
| Safety | [`clean-shared-hosts`](../skills/istack-mode/principles/clean-shared-hosts.md) | Leave others' work alone; no reset, force-push or bare stash; remove what you created. |
| | [`secrets-stay-out`](../skills/istack-mode/principles/secrets-stay-out.md) | Secrets never go into prompts, commits, logs, ledgers or messages. |
| | [`denied-means-stop`](../skills/istack-mode/principles/denied-means-stop.md) | If a permission system denies an action, record it and tell the human. Don't work around it. |

The router asks the agent to name each principle that changed a decision, and to cite only principles it read in that session. That keeps the vocabulary honest: a citation means the file was read.
