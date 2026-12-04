# autonomy-by-stakes

Set autonomy from what is at stake, declared once in the charter, not from how confident you feel.

## Tiers
| Tier | Scope | The agent may | The agent asks before |
|---|---|---|---|
| T0 | Read and explore | Read, search, run tests, write scratch files and throwaway worktrees outside the product | Changing the product or anything shared |
| T1 | Personal project | Edit, test, commit locally, one review gate per wave | Pushing, opening PRs, anything shared |
| T2 | Team, non-production | Issue → PR → merge → deploy to staging → verify, without check-ins | Production, shared infrastructure, spending beyond the budget |
| T3 | Production, irreversible, shared infra | Prepare, dry-run, stage the change with a rollback | Executing it |

## Why
The same person wants full autonomy on a team staging service and a review gate on a personal app. One global setting is wrong for one of them.

## In practice
- The charter names the tier and lists "What I won't do without you".
- When a step crosses into a higher tier, stop that step only, record it in `blocked`, and continue the rest.
- Silence never widens authority. An unanswered question keeps the playbook or profile default, and the goal records where each grant came from: the user, the profile, the playbook default, or a recommendation nobody answered.
- A denied tool call is information about the tier, not an obstacle to route around (see `denied-means-stop`).
