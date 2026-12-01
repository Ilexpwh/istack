---
name: grill
description: Interview the user in rounds about a fuzzy idea, plan or design until every branch of its decision tree is settled, asking all open questions each round with a recommended answer, and recording agreed terms in the glossary and hard-to-reverse choices as decisions. Use when the user says "grill me", "stress-test this", "poke holes", "interview me", "challenge my thinking", "are we sure" or "what am I missing", or when terms and scope are still vague. Not for a quick goal and Definition of Done (charter) or code types and interfaces (architect).
disable-model-invocation: true
metadata:
  phase: charter
---

# Grill

A shared understanding of a fuzzy outcome, reached by walking its decision tree with the user round by round until nothing is silently assumed.

## When to use
- The outcome is fuzzy: who it serves, what success looks like, or where scope ends is unclear.
- Domain words are used loosely, or two words name the same thing.
- The user asks to be grilled, or wants a plan stress-tested before a run starts.

**Not for:** an outcome whose goal can be written now (`charter`), or the code-level shape (`architect`).

## Steps
1. **Seed the tree.** Read the request or brief, the repo's docs and ADRs, and the ledger's `GLOSSARY.md` and `DECISIONS.md` if a task exists. Write a tree file, `work/grill-<YYYY-MM-DD>-<slug>.md`: the root outcome, then its branches (who it serves, success, scope edges, data, failure modes, rollout), each node marked `open` or `settled`, plus empty Terms and Decisions sections. *Done when:* the file exists and every node carries a mark.
2. **Find the frontier.** The frontier is every open node whose parent is settled. Split it into facts (what the code, systems or docs say) and decisions (what the user wants). Send each fact to a fresh subagent with a narrow brief and a time limit, or look it up yourself if it is one command. *Done when:* the frontier is written as decisions to ask and facts in flight.
3. **Ask the round.** Ask every frontier decision at once, numbered, each with your recommended answer and a one-clause reason, worded so "yes" accepts it. Leave out any question whose answer hangs on another question in this round or on a fact still in flight. Then wait for the reply. *Done when:* the round is sent in the shape under Reply.
4. **Fold in the answers.** Mark nodes settled and add the branches they open. A vague answer ("whatever you think") comes back next round as two concrete options. When a term settles, pick one word, note the words to avoid, and record it with `term`. Record a choice with `decide` only if it passes all three gates: hard to reverse, surprising without context, and the result of a real trade-off. Everything else stays in the tree file. *Done when:* every answer is placed and every gated item is recorded.
5. **Repeat until the frontier is empty.** Recompute after each reply and each fact that comes back. Check each subagent at its time limit; restart it or find the fact yourself if it is stuck (`parallel-and-visible`). After five rounds with no sign of closing, say so and propose cutting scope. *Done when:* no node is open and no fact is in flight.
6. **Restate and confirm.** Write five to eight lines: outcome, who it serves, success, binding constraint, out of scope, key decisions. Ask for an explicit yes; meet "sounds good" with one follow-up, "anything to change?". Act on nothing before that yes. *Done when:* the user confirms and the tree path is handed to `charter`.

**Ledger.** `$LEDGER` is `../ledger/scripts/ledger.py` from this folder (Claude Code: `${CLAUDE_SKILL_DIR}/../ledger/scripts/ledger.py`). Run `python3 -I "$LEDGER" --root <workspace> term --task <task> --term '<word>' --definition '<one sentence>'` and `decide --task <task> --decision '<choice>' --why '<trade-off>' --evidence <tree path>`. Both need a task. Before `charter` has run `init`, keep terms and decisions in the tree file and record them right after.

## Red flags
| If you're thinking | Do this instead |
|---|---|
| "One question at a time is gentler." | Ask the whole frontier. Same depth, a fraction of the round trips. |
| "I'll ask the user where the config lives." | That's a fact. Look it up or send a subagent. |
| "I'll hold the round until the subagent reports." | Ask everything that doesn't depend on it now. |
| "The subagent has been quiet a while; it's probably fine." | Check it at its time limit. Restart it or get the fact yourself. |
| "A neutral question avoids leading them." | Give a recommendation. The user usually accepts it, so make it the one you'd defend. |
| "Every answer deserves a decision record." | Only the ones that pass all three gates. The rest live in the tree. |
| "Both words mean the same; either is fine." | Pick one, list the other under avoid, record the term. |
| "They said 'sounds good'; let's build." | Restate and get an explicit yes first. |
| "The rest of the tree is obvious." | Obvious to you is an assumption. Ask it. |

## Verify
- [ ] The tree file has no `open` node and no fact in flight.
- [ ] Every round numbered its questions and gave a recommended answer for each.
- [ ] No question asked the user for a fact.
- [ ] Settled terms and gated decisions are recorded in the ledger, or in the tree file awaiting `init`.
- [ ] The user confirmed the restatement with an explicit yes.

## Reply
Each round:
```
Round <n>: <k> questions. Checking facts: <list, or "none">.

**Q1. <title>.** <question, with options if any>
Recommended: <answer>, because <reason>.

Reply "yes" to accept all, or answer by number.
```
When the frontier is empty:
```
**Shared understanding** (reply "yes" to confirm):
- Outcome: <line>   - Serves: <line>   - Success: <line>
- Constraint: <line>   - Out of scope: <line>
**Terms:** <n> (<words>). **Decisions:** <n> (<titles>).
**Tree:** <path>. **Next:** charter.
```

## Credits
The design tree, frontier rounds, one recommended answer per question, facts found by a fresh subagent, the glossary and the three gates for recording a decision adapt ideas from Matt Pocock's `grilling` and `grill-with-docs` skills (mattpocock/skills). Treating vague assent as "not yet" and restating with an explicit out-of-scope line come from `interview-me` in addyosmani/agent-skills.
