# Threat model: <feature>

| Field | Value |
|---|---|
| Feature | <one sentence> |
| Inputs | <charter, design doc, issue links> |
| Source | <repository at commit> |
| Date | <date, time zone> |
| Challenge | <result of the fresh-agent pass, or "not run"> |

## Principals
| Principal | Authenticated by | May do by design | Must never |
|---|---|---|---|

## Protected resources
| Resource | Owner | Worst outcome if lost |
|---|---|---|

## Trust boundaries
| Boundary (from -> to) | New? | Strongest control | Where (`file:line`, "depends on deployment: <fact>", or "none yet") |
|---|---|---|---|

## Threat matrix
| Entry point | Boundary | Class | Principal -> result | Control today | Gap |
|---|---|---|---|---|---|

## Agent authority
<"No agent authority", or one row per tool:>

| Tool | Runs as | Allowed actions | Approval rule | Untrusted inputs that reach it |
|---|---|---|---|---|

## Mitigations by slice
| Gap | Mitigation (at which decision point) | Slice | Test that proves it | Owner |
|---|---|---|---|---|

## Accepted risks
| Risk | Why accepted | Accepted by (a person) | Revisit when |
|---|---|---|---|

## Open facts
| Fact needed | Who can answer | Blocks |
|---|---|---|
