# Playbook: retro

Learn from a finished or painful run.
**Default tier:** T0 for analysis; edits to instructions or skills need the human's approval.

1. **Mine the evidence** with `retro`: the ledger, transcripts, repeated corrections from the human.
2. **Rate each lesson** strong, medium, weak or contradicted.
3. **Choose where each lesson lives:** structure (a script, a hook), then lint or types, then tests, then docs or profile, then nowhere.
4. **Propose the edits** as a diff for the human to accept or reject; record both.
5. **Refresh the impossible list.** Run `ledger impossible`. On a new model, propose rerunning each entry tried on an older one: reopen it with `track --state todo --note 'rerun on <model>'` and a better brief or check. Committing `IMPOSSIBLE.md` to a repository needs the human's approval.

**Exit:** accepted lessons are applied; rejected ones are logged so they aren't proposed again.
