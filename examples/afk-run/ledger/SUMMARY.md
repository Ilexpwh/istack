# Summary: rate-limit

Generated 2026-12-01T09:43:49+00:00. Goal status: active, revision 1.

## Answer first

| Question | Answer | Evidence |
|---|---|---|
| Is the outcome done? | 1 of 3 verified; 1 doing, 1 merged | TRACKER.md |
| What needs me? | 1 item(s): B1 | BLOCKED.md |
| What was decided? | 2 decision(s); latest D2: Keep limits in gateway config, not code | DECISIONS.md |

## Waiting on you

1. **B1**: Sign in to the staging deploy CLI (interactive SSO). Run: `deployctl login --env staging` (unblocks W2)

## Tracker

| ID | Title | State | Evidence |
|---|---|---|---|
| W3 | Docs: rate limits and Retry-After | doing | - |
| W2 | Per-key limits in gateway config | merged | - |
| W1 | Token-bucket limiter middleware | verified | evidence/w1-staging.md |

## Recent decisions

- **D2**: Keep limits in gateway config, not code. Why: Operators can tune them without a release.
- **D1**: Use a token bucket per API key. Why: Smooths bursts; a fixed window double-counted at the boundary.

## Next actions

After B1: release W2 to staging, then probe AC2 with two keys in parallel and AC3 on every 429.
