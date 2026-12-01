#!/usr/bin/env python3
"""Regenerate the example ledger in examples/afk-run/ledger/ with the real ledger engine.

The scenario is synthetic: an AFK run that adds rate limiting to a todo API.
    python3 -I examples/afk-run/generate.py
"""
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "skills/ledger/scripts"))
import ledger  # noqa: E402

GOAL = """# Rate limiting for the todo API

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
"""
STATE = """## Current state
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
"""
EVIDENCE = """# Evidence: W1 — a burst over the limit gets 429

| Field | Value |
|---|---|
| Claim | 200 requests with one key in 10 s: requests 1–100 get 200, 101–200 get 429 |
| Target | staging api; the served image digest matches the merge commit of PR 31 |
| Baseline | Before release: 200 of 200 returned 200 |
| Treatment | After release: 100 returned 200, 100 returned 429; every 429 carried Retry-After |
| Verdict | VERIFIED |
| Checked at | 2026-12-01 02:40 UTC |
"""

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    task = "rate-limit"
    ledger.initialize(root, task, GOAL)
    ledger.track(root, task, "W1", title="Token-bucket limiter middleware", owner="W1-api",
                 issue="https://example.com/acme/api/issues/12")
    ledger.track(root, task, "W1", state="pr-open", pr="https://example.com/acme/api/pull/31")
    for state in ("merged", "released"):
        ledger.track(root, task, "W1", state=state)
    evidence = root / ledger.STORE / "tasks" / task / "run/evidence/w1-staging.md"
    evidence.write_text(EVIDENCE)
    ledger.track(root, task, "W1", state="verified", evidence="evidence/w1-staging.md")
    ledger.track(root, task, "W2", title="Per-key limits in gateway config", owner="W2-gateway", state="pr-open",
                 pr="https://example.com/acme/gateway-config/pull/8")
    ledger.track(root, task, "W2", state="merged")
    ledger.track(root, task, "W3", title="Docs: rate limits and Retry-After", owner="W3-docs", state="doing")
    ledger.decide(root, task, "Use a token bucket per API key",
                  "Smooths bursts; a fixed window double-counted at the boundary", "run/evidence/w1-staging.md")
    ledger.decide(root, task, "Keep limits in gateway config, not code", "Operators can tune them without a release")
    ledger.block(root, task, "B1", "Sign in to the staging deploy CLI (interactive SSO)", "deployctl login --env staging",
                 "W2")
    ledger.term(root, task, "burst", "Requests above the steady rate that the bucket absorbs before returning 429")
    ledger.checkpoint(root, task, STATE, 0)
    ledger.render_run(root, task)
    source = root / ledger.STORE / "tasks" / task
    out = HERE / "ledger"
    shutil.rmtree(out, ignore_errors=True)
    (out / "evidence").mkdir(parents=True)
    shutil.copy(source / "GOAL.md", out / "GOAL.md")
    (out / "STATE.md").write_text(STATE)
    for name in ("SUMMARY", "TRACKER", "DECISIONS", "BLOCKED", "GLOSSARY"):
        shutil.copy(source / "run" / f"{name}.md", out / f"{name}.md")
    shutil.copy(evidence, out / "evidence/w1-staging.md")
print(f"Wrote {HERE / 'ledger'}")
