# Adopting ICM's folder architecture whole

**Decided:** 2026-12-07. **Reason:** The Interpretable Context Methodology (the `icm-architect` skill and arXiv:2603.16021) shapes any folder so an agent can find its way: a process, a knowledge base or a codebase. The `workspace` skill took the parts a script can check: a route-only entry file, a cold walk as the test, a card that counts as checked only with a date, a commit and citations, a place to record what a change does not reach, referrers found before content moves, and nothing deleted. Four parts were left out:

| Idea | Why not |
|---|---|
| Classify every file into one of five roles (catalog, contract, factory, product, dead) | The audit already gives each repository's `AGENTS.md` a verdict that maps to one fix: too big, manual, repeats policy, missing, unlinked. A second vocabulary would say the same thing twice. |
| A contract file in every working folder | It plants the pack's files throughout other people's repositories. The pack asks for one small `AGENTS.md` per repository, with detail in `docs/` behind a pointer. |
| A generated index file per folder | `map/` holds one card per repository, named after it, so listing the folder is the index. A generated copy is one more file that can go stale. |
| ICM's invariants as a pack principle | The paper reports practice, not a controlled comparison. A principle here needs a row in `docs/evidence.md` from real runs. |

**What ships instead.** `workspace` builds the index and one connection card per repository, and `scripts/workspace.py` checks both (evidence E37). Inside one repository, `systemview` maps the code at a pinned commit.

**What would reopen this.** Runs in which agents lose their way inside a repository in a way a small `AGENTS.md` and `systemview` do not fix, or a controlled comparison that shows the method helps.
