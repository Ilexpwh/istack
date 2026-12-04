# Playbook: pause-safely

The human is going offline, a usage limit is near, or the session must end.

1. **Checkpoint** the ledger with `handoff`: state, decisions, verification, dead ends, exact next actions. Set the goal `paused` with the reason (`goal-status --status paused --reason`), so nothing, the keep-going guard included, resumes it by itself.
2. **Park workers.** Let short jobs finish; stop the rest and record where each stopped.
3. **Leave nothing dangling.** No uncommitted work without a note, no running processes you don't need.
4. **Report** the pause point with `report`.

**Exit:** a fresh session can continue from `HANDOFF.md` alone.
