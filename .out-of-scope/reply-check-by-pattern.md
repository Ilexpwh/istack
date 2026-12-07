# Comparing the final reply with the tracker by patterns

**Decided:** 2026-12-07. **Reason:** The idea was a Stop hook that holds the stop when the agent's final reply says more than the tracker, such as "W3 is verified" while the row is `doing`. It was built three ways for 0.6.0 and each version failed an independent adversarial review that ran the code:

| Version | What it read | Truthful replies that drew a false hold |
|---|---|---|
| 1 | Any sentence with a row id next to a state word | 52 of 55 |
| 2 | Only a row id that opens a plain statement, on a line with no hedge | 129 of 151 |
| 3 | Only a table with a State, Status or Verdict column, and a line of counts by state | 103 of 108 |

The replies were written to probe each rule, so these are not field rates. They show the shape of the problem. A plan, a target, a quote of someone else's claim, a before-and-after table, a list of something that is not tracker rows, and a qualified statement all look like a claim to a pattern. A list of words to skip never closes. A held stop on a truthful reply costs the user's trust in every other hook.

**What ships instead.** The hook answers a status question with the tracker rows as stored, so the agent has the facts in front of it. It holds a stop only for something it observed itself: a pull request that this session's `gh pr create` printed and no row records (evidence E36). The `report` skill still reconciles the ledger with the live system before it answers.

**What would reopen this.** A check that judges the reply with a model, not a pattern. Claude Code has prompt-type and agent-type Stop hooks; Codex parses them and skips them. That means a model call at every stop, on one host, so it would be opt-in and needs its own evidence: a set of real replies with known answers, and a false-hold rate measured on them before it may block anything. The probe replies from the three reviews are a start for that set.
