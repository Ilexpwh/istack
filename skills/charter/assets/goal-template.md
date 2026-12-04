# Goal: <task>

## Objective
<The outcome in the user's own words: what is true when they come back.>
Source: <brief path, minutes link or issue link>

## Constraints
- Tier: T2 (team, non-production). Authority: <(you) | (profile) | (playbook default) | (recommended, no reply)>.
- Playbook: <afk-run | feature | bug-fix | explore | personal-project | infra-change | meeting-to-shipped | ambitious>.
- Won't do without you: deploy to production; change shared infrastructure; spend beyond <budget>; message anyone outside <team>; delete data; rewrite a shared branch's history. Authority: <source>.
- Inventory limit: 6 (finished but unverified items before new work starts).
- Source of truth, in order: live system, default branch, this ledger, docs, chat.
- Scope: <repos, services, paths>. Out of scope: <items>.
- Invariants: <public APIs, budgets, versions that must not change>.
- Model policy: <models allowed>. On a rate limit, wait or ask; never switch to a weaker model silently.
- Taken on recommendation (no reply): <question numbers, or "none">.

## Acceptance criteria
- AC1: <condition> on <target, e.g. staging.example.com>, checked by <command or URL>, threshold <value>; verdict recorded in an evidence file.
- AC2: <condition> on <target>, checked by <command or URL>, threshold <value>.
- AC3: (experiments only) keep if <metric> ≥ <threshold> for <who> by <YYYY-MM-DD>; otherwise kill (the default). Decides: <name>. Maintains a keeper: <name>.
