# Playbook: bug-fix

**Default tier:** T2 for team services, T1 for personal projects.

1. **Charter (light).** Write the outcome and the observable symptom as the Definition of Done. No question round unless the symptom is ambiguous.
2. **Diagnose.** Run `diagnose`: reproduce, localise, reduce, find the root cause, and write a failing test.
3. **Fix test-first** with `tdd`, starting from the failing test `diagnose` wrote. Keep the change minimal (`smallest-change`).
4. **Review and land.** `review-change`, then `land`.
5. **Prove it live.** `prove-it-live` against the original symptom on the real target.
6. **Report and clean up.** `report`, then `cleanup`.

**Exit:** the reproduction test passes, the symptom is `VERIFIED` gone on the target, and the root cause is recorded in the ledger.
