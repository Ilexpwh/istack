# Playbook: feature

**Default tier:** T2 for team services, T1 for personal projects.

1. **Charter.** Run `charter`. Use `grill` instead when the outcome is fuzzy or the domain terms are unsettled.
2. **Design.** `architect` for types, interfaces and data flow. Add `frontend-ui` for UI work and `threat-model` when the feature touches auth, data access or agent authority.
3. **Plan slices** with `plan-slices`. Every acceptance criterion names its check; a check that doesn't run yet becomes a `W0` slice built with `build-harness`.
4. **Build.** `fan-out` the `W0` checks, then the independent slices; each worker uses `tdd`.
5. **Review.** `review-change` per slice; `security-check` when the threat model flagged risk; `performance` when the charter sets a budget.
6. **Land and prove.** `land`, then `prove-it-live` per slice and for the whole feature.
7. **Report and clean up.** `report`, then `cleanup`.

**Exit:** every acceptance criterion is `VERIFIED` on the target.
