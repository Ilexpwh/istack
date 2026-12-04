# Playbook: steer

A short nudge on a run that is already going: "continue", "go ahead", "status?", "merged 1060, continue", "everything done?".
**Default tier:** unchanged from the ledger. **Ledger:** required; if none exists, switch to `pickup-or-takeover`.

1. **Read the ledger and the live state.** Load the goal, tracker, blocked list and worker board. Check what changed since the last summary (merges, deploys, CI, messages).
2. **Fold in the nudge.** If the user says continue and the goal is `paused` or `blocked`, set it `active` with their words as the reason. If the user reports an action ("merged 1060"), record it as evidence and advance the tracker. If they add scope, revise the goal with `charter` step 7, never silently.
3. **Answer if asked.** For a status question, answer with `report` before doing anything else.
4. **Resume the next open step** of the original playbook.

**Exit:** the ledger reflects the nudge and the next step is running, or the status answer is delivered.
