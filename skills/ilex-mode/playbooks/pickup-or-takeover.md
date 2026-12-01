# Playbook: pickup-or-takeover

Resume old work in a new session, or take over from a stuck or stopped agent.
**Default tier:** unchanged from the ledger.

1. **Find the ledger.** Run `pickup`. If no ledger exists, reconstruct one from git, PRs, issues and the user's description, and say it is reconstructed.
2. **Reconcile.** Compare the ledger with live state: branches, worktrees, open PRs, CI, deployed versions. Live state wins; correct the ledger.
3. **For a takeover:** stop the stuck worker if it is still running, read its last handback or transcript tail, and move its unfinished items to yourself with a note.
4. **Continue** the original playbook from the first open step.

**Exit:** the ledger matches live state and work is moving again.
