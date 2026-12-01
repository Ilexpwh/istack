# Rate limiting for the todo API

## Objective
Requests over the per-key limit get HTTP 429 on staging, and the limit is seen working under a real burst.

## Constraints
- Tier T2: issue, PR, merge, staging deploy and verification without check-ins. Don't touch production.
- Won't do without you: production deploys, changing the public API contract, new paid services.
- Source of truth, in order: live staging, the api repo's main branch, this ledger, docs, chat.

## Acceptance criteria
- AC1: A burst of 200 requests with one API key gets HTTP 429 after the 100th, on staging.
- AC2: Other API keys are unaffected during that burst.
- AC3: The 429 response carries a Retry-After header.
