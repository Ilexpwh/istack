# seen-working

Done means seen working on the real target. Merged, released, verified and accepted are four different facts.

## Why
"Tests pass" and "PR merged" are claims about the code. The outcome is a behaviour on a running system, and the gap between the two is where delegated runs fail quietly.

## In practice
- Restate each claim as a check: condition, metric, threshold.
- Confirm the target actually serves the change (version, commit or digest) before testing behaviour.
- Give one verdict per claim: `VERIFIED`, `NOT VERIFIED` or `INCONCLUSIVE`, with an evidence file.
- A clear `NOT VERIFIED` is a useful result. An unverified "should work" is not.
