# Playbooks

[`/ilex-mode`](../skills/ilex-mode/SKILL.md) matches a request to one playbook and copies its steps into the agent's todo list verbatim. Each step names the skill that does it.

| Playbook | Use it for | Default tier |
|---|---|---|
| [`afk-run`](../skills/ilex-mode/playbooks/afk-run.md) | Hand over one or more outcomes and walk away | T2 |
| [`meeting-to-shipped`](../skills/ilex-mode/playbooks/meeting-to-shipped.md) | Minutes, a recording or a colleague's messages become shipped work | T2 |
| [`steer`](../skills/ilex-mode/playbooks/steer.md) | "continue", "status?", "merged 1060, continue" on a running outcome | ledger's |
| [`pickup-or-takeover`](../skills/ilex-mode/playbooks/pickup-or-takeover.md) | Resume old work, or take over a stuck agent | ledger's |
| [`bug-fix`](../skills/ilex-mode/playbooks/bug-fix.md) | A symptom becomes a verified fix with a regression test | T2 / T1 |
| [`feature`](../skills/ilex-mode/playbooks/feature.md) | A new capability with acceptance criteria | T2 / T1 |
| [`review-a-pr`](../skills/ilex-mode/playbooks/review-a-pr.md) | Explain and review someone else's change; draft the review and reply | T0, posting T2 |
| [`research`](../skills/ilex-mode/playbooks/research.md) | A cited answer from authoritative sources | T0 |
| [`personal-project`](../skills/ilex-mode/playbooks/personal-project.md) | Local commits only, a review gate after each wave | T1 |
| [`infra-change`](../skills/ilex-mode/playbooks/infra-change.md) | Deploy config, GitOps, cloud resources, with a rollback | T3 / T2 |
| [`pause-safely`](../skills/ilex-mode/playbooks/pause-safely.md) | Going offline or near a usage limit | — |
| [`retro`](../skills/ilex-mode/playbooks/retro.md) | Turn repeated corrections into structure, lint, tests or docs | T0 |

## The mission prompt

Most runs start with the [mission template](../skills/ilex-mode/templates/mission.md):

```
/ilex-mode I'll be away until 09:00. Take over and finish this outcome end to end:

Outcome: requests over the limit get HTTP 429 on staging
Inputs: https://example.com/issues/12, the notes in docs/rate-limit.md
Repos: api, gateway-config
Done means: merged, released to staging, and seen working: a burst of 200 requests gets 429s after 100
Tier: T2 (team non-production). Don't touch production.
Ledger: keep it in the workspace root. Put what needs me in "Waiting on you" with exact commands.
Fan out independent work to parallel workers; report stuck workers and take over their jobs.
```
