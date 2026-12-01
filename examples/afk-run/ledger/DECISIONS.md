# Decisions

2 recorded; newest first. Full log: decisions.jsonl.

- **D2** (2026-12-01T09:43:49+00:00): Keep limits in gateway config, not code. Why: Operators can tune them without a release.
- **D1** (2026-12-01T09:43:49+00:00): Use a token bucket per API key. Why: Smooths bursts; a fixed window double-counted at the boundary. Evidence: run/evidence/w1-staging.md.
