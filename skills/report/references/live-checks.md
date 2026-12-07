# Live checks by tracker state

Run these read-only, in parallel where you can. Record what you saw and when. If a check can't run (no access, tool missing), say so in the Answer column and mark it `INCONCLUSIVE`; don't fill the gap from memory.

| Ledger state | Check | Fix the ledger when |
|---|---|---|
| `todo`, `doing` | The worker's last progress note or commit time; `git -C <worktree> log -1 --format='%cr %s'`. For a row that names its repository and branch, `git -C <repo> log -1 --format='%cr %s' <branch>` | Work finished, a PR exists, or the worker died. |
| `pr-open` | `gh pr view <pr> --json state,mergedAt,reviewDecision,mergeStateStatus,headRefOid` and `gh pr checks <pr> --json name,bucket,state` | It merged or closed, or checks went red. |
| `merged` | `gh run list --commit <merge sha> --json workflowName,status,conclusion`, then what the target serves | The release finished and the target serves the merge. |
| `released` | What the target serves (version endpoint, image digest, release tag) | The target serves something else, or a verdict now exists. |
| `verified` | The evidence path exists. For "is it live?", confirm the target still serves that version. | A later release replaced it, or the evidence is missing. |
| `blocked` | Whether the human already did it: `gh auth status`, a cloud CLI identity check, the PR now approved, the deploy now applied | The need is met: `ledger unblock`. |

## What the target serves
Use whichever the service exposes:
```sh
curl -fsS https://staging.example.com/version
kubectl get deploy <name> -n <ns> -o jsonpath='{.spec.template.spec.containers[*].image}'
gh release view <tag> --json tagName,targetCommitish
```

## Answering "everything deployed?"
- "Deployed" in the answer means the ledger state `released` or `verified` on the named target, confirmed by this turn's check.
- Say which target. Staging and production are different answers.
- If anything is merged but not released, the answer starts with "No".

## Worker board sources
- The fan-out board, if the run keeps one (`../../fan-out/SKILL.md`).
- The host's background tasks or subagents and their last output time.
- Tracker items in `doing`, with their owner and `updated` time.

A worker past half its time limit with no progress is stuck. Say so in the board; after the reply, nudge, restart or take over with `../../fan-out/SKILL.md` step 7.
