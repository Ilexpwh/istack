# Issue body template

One file per slice, saved as `run/issues/<ID>.md` and passed with `--body-file`. Delete lines that don't apply. Keep it to one screen.

```markdown
## Outcome
<One line from the ledger goal this slice serves, with the AC ids it covers: AC1, AC3.>

## What to build
<The behaviour this slice makes work, end to end, from the user's side. Not a list of layers.>

## Acceptance criteria
- [ ] <Checkable condition, in glossary words>
- [ ] <Checkable condition>
- [ ] Seen working on <target, e.g. staging.example.com>: <check>, threshold <value>

## Verify
- Tests: `<focused test command>`
- Live: `<command or URL>` → <expected result>
- Class: <auto | evidence | human>. Check built by: <W0 slice ID, or "exists">

## Blocked by
- <ID and issue link of each slice that must land first>, or "None, can start now"

## Out of scope
- <What this slice deliberately leaves to another slice or a later change>

## Contract
<Only if the design note fixed one: the type or signature this slice must honour, trimmed to the decision.>
```

## Rules
- Title: `<ID>: <verb-first title>`, e.g. `W1-api: add per-key rate limit to the public API`.
- At most three acceptance criteria plus the live check. More means the slice should split.
- No file paths or code beyond the Contract section; they go stale before the slice starts.
- No secret values. Name a secret by its variable (`$API_TOKEN`) or vault path.
