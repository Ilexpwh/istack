# Evidence: W1 — a burst over the limit gets 429

| Field | Value |
|---|---|
| Claim | 200 requests with one key in 10 s: requests 1–100 get 200, 101–200 get 429 |
| Target | staging api; the served image digest matches the merge commit of PR 31 |
| Baseline | Before release: 200 of 200 returned 200 |
| Treatment | After release: 100 returned 200, 100 returned 429; every 429 carried Retry-After |
| Verdict | VERIFIED |
| Checked at | 2026-12-01 02:40 UTC |
