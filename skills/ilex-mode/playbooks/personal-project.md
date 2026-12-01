# Playbook: personal-project

A personal app or prototype where the human wants to review each wave.
**Default tier:** T1. Local commits only; never push or open PRs unless asked.

1. **Charter** with the T1 tier and a wave plan (each wave is a reviewable batch).
2. **Build one wave** with `plan-slices`, `tdd` and `fan-out` if slices are independent. One local commit per slice.
3. **Review gate.** Stop at the end of the wave. Report with `report`: what changed, evidence, what's next.
4. **Continue** to the next wave only after the human's go-ahead.

**Exit:** the current wave is committed locally, verified, and reported.
