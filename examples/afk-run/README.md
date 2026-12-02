# Example: an AFK run

A synthetic outcome, "rate limiting for the todo API", part-way through an overnight run. The files in [`ledger/`](ledger/) are real output of the ledger engine; [`generate.py`](generate.py) rebuilds them.

## The prompt that started it

```
/istack-mode I'll be away until 09:00. Take over and finish this outcome end to end:

Outcome: requests over the per-key limit get HTTP 429 on staging
Inputs: https://example.com/acme/api/issues/12
Repos: api, gateway-config
Done means: merged, released to staging, and seen working: a burst of 200 requests gets 429s after 100
Tier: T2. Don't touch production.
Fan out independent work to parallel workers; report stuck workers and take over their jobs.
```

## What you come back to

1. [`SUMMARY.md`](ledger/SUMMARY.md): the answer first, then one exact command for the only thing that needs you.
2. [`GOAL.md`](ledger/GOAL.md): the charter the agent wrote, including what it won't do without you.
3. [`TRACKER.md`](ledger/TRACKER.md): every change and its state; `verified` rows link evidence.
4. [`evidence/w1-staging.md`](ledger/evidence/w1-staging.md): a before-and-after check on the real target, with a verdict.
5. [`DECISIONS.md`](ledger/DECISIONS.md), [`BLOCKED.md`](ledger/BLOCKED.md), [`GLOSSARY.md`](ledger/GLOSSARY.md), and the checkpoint in [`STATE.md`](ledger/STATE.md).

You run `deployctl login --env staging`, type `continue`, and the run releases W2 and probes the remaining criteria.
