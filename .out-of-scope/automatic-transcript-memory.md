# Automatic memory from transcripts

**Decided:** 2026-12-01. **Reason:** Capturing transcripts automatically stores secrets and private content and adds a service or model call. The ledger keeps only what the agent deliberately writes; `retro` reads transcripts locally, on request, and proposes edits for approval.

**Narrowed:** 2026-12-07. The ledger hook now reads one thing it is handed: the output of this session's own `gh pr create` (evidence E36). It keeps the pull request URL and the key of the finding. It never stores command or output text, never reads the agent's reply, never writes the tracker, and makes no model call. Still out of scope: saving transcript or prompt text, and any record the agent did not write except that one parsed field.
