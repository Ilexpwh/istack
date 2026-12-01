## Current state
W1 (limiter middleware) is verified on staging. W2 (gateway config) is merged; its release waits on B1. W3 (docs) is in progress.

## Decisions
D1 token bucket per API key; D2 limits live in gateway config, not code.

## Verification
W1: burst probe on staging returned 429 from request 101 (run/evidence/w1-staging.md).

## Dead ends
A fixed window double-counted at the window boundary; replaced by the token bucket (D1).

## Next actions
After B1: release W2 to staging, then probe AC2 with two keys in parallel and AC3 on every 429.

## Open questions
None.
