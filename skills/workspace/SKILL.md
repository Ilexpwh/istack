---
name: workspace
description: Build, check or refresh the map of a multi-repository workspace, made of a route-only root AGENTS.md with one pointer line per repository (the home repo pattern), one connection card per repository that says which other repositories it depends on and which depend on it, every line cited to code, and an audit of each repository's own AGENTS.md. Use when the user says workspace index, workspace map, home repo, index my repos, map the workspace, list all my repositories, which repo holds X, which repositories depend on X, connection cards are stale, check the workspace index, agents get lost across many repos, the root AGENTS.md or CLAUDE.md is too long or out of date, or clone missing repos. Not for the modules and request paths inside one repository (systemview), changes inside one repository, or machine, account and hook checks (istack-setup).
disable-model-invocation: true
argument-hint: "[refresh | check] [workspace path]"
metadata:
  phase: workspace
---

# Workspace

Produce a workspace map an agent can find its way by: a route-only root index, one connection card per repository whose every line cites code, and an audit of each repository's `AGENTS.md`.

## When to use
- One folder holds many repositories or services, and agents search, guess, run git at the wrong root, or change one service without knowing what depends on it.
- The root `AGENTS.md` has grown into a manual, or repositories were added, moved or removed.
- `stale`, `pickup` or a ledger hook line says a connection card is stale or broken: run `/workspace refresh`.
- The `afk-run` playbook needs a workspace map and none exists.

**Not for:** the modules and request paths inside one repository (`../systemview/SKILL.md`), a change inside one repository (work in that repo), or profile, install and account checks (`../istack-setup/SKILL.md`).

## The script
`scripts/workspace.py` does the mechanical part (Claude Code: `${CLAUDE_SKILL_DIR}/scripts/workspace.py`). Run it with `python3 -I`. ROOT comes first; NAME is a repository as the index names it, and limits a command to that repository's own card and candidates. Only `stamp` writes, and only cards in the map folder. Formats, rules and exit codes are in `references/map.md`.

| Command | Gives |
|---|---|
| `inventory ROOT` | Every checkout on disk against the index: repository, worktree or submodule; remote without credentials; `AGENTS.md` bytes; `CLAUDE.md` state; an Audit column; listed, new or missing. |
| `edges ROOT [NAME...]` | Candidate edges, each `decided` or `undecided`: a package one repository's manifest takes from another, and the files where one names another. Works before an index exists. |
| `check ROOT` | Everything wrong with the index and the map, then what they hold in numbers. A repository's own files are the audit's business, not this command's. |
| `stale ROOT [NAME...]` | Each card as fresh, stale, broken, unstamped or unknown, with the reason. `--fast` reads cited lines only. |
| `stamp ROOT NAME...` | Dates a card. Refuses unless `check` would pass it, every token is on its cited line at HEAD, and no candidate is undecided. |

## Steps
1. **Confirm the root and the limits.** The root is the folder sessions start in; ask if unclear. One repository is not a workspace: use `../systemview/SKILL.md`. Until the human approves the plan in step 5, clone nothing and write nothing except a draft of the plan in `work/`. Never open `.env`, key, credential or other secret files. *Done when:* the root path is stated.
2. **Inventory by script.** Run `inventory ROOT` (`--depth N` for deeper trees). It runs git inside each checkout, never at the root, and lists only git checkouts: a plain folder stays out of the index. *Done when:* you hold its table, and every `new` and `missing` row has a proposed action: list it, leave it out, or drop its line.
3. **Audit each repository's `AGENTS.md`** against `../istack-mode/templates/agents-md.md`. The Audit column gives the verdicts a script can (`missing`, `too big`, `unlinked`, `case twin`). Read each file for the rest (`manual`, `repeats policy`, `thin`), and for the phrase its pointer line will carry. `references/map.md` defines them all. Where `CLAUDE.md` holds content, list what it says and who refers to it (`git -C <repo> grep -n CLAUDE.md`): the fix merges it into `AGENTS.md`, never overwrites it. *Done when:* each repository has its verdicts, or `ok`, and a one-line fix for each.
4. **Find the edges and judge each one.** Run `edges ROOT` and read every place an `undecided` line cites (`git -C <repo> show HEAD:<path>`). Then read on, because the search sees only manifests and names: in each repository read the example env file, the deploy values, the clients and the consumers, for a dependency reached through a variable, a topic, a queue or a shared table. Decide each: a dependency, with its kind and a phrase of at most 12 words, or ruled out, with the reason. A dev or test dependency is still a dependency. Note what the others really call each repository (its packages, its service name in deploy files): those become its `names:`. List what code can't show as questions for the owner. *Done when:* every candidate and every edge you found has a proposed line, and the questions are listed.
5. **Show the plan and wait.** Present the inventory, the audit, the proposed edges and the exact files you would write. Ask one numbered round. Give each decision a recommended answer: repositories to leave out, area grouping, which repository fixes to include. Ask the owner questions from step 4 plainly; one left unanswered stays open and goes under "Waiting on you". *Done when:* the human approved, edited or declined the plan.
6. **Write the index and the cards.** Fill `../istack-mode/templates/home-agents-md.md` with one pointer line per repository; past about 20, group by area as `references/map.md` shows. Copy `assets/map-readme.md` to `map/README.md`, and write one card per repository from `assets/card.md`. Leave the root `CLAUDE.md` as a one-line `@AGENTS.md`, after merging anything it held. Run `edges` again, because the new `names:` find more; judge any that are `undecided`, then `stamp` every card. *Done when:* `stamp` accepted every card, and each index file is at most 6,000 bytes.
7. **Apply the approved repository fixes.** For each, work inside that repository on a `docs/agents-md` branch in its own worktree: trim to the template, move detail to `docs/`, merge and then point `CLAUDE.md`. Find who refers to a file before you move it. Delete nothing; propose it. Commit, and leave pushing and PRs to the human. *Done when:* each fix is one commit on its branch, with its new byte count.
8. **Check.** Run `check ROOT` and `stale ROOT`. For a `missing` repository, run `git ls-remote <remote> HEAD` the way the user's profile says to reach remotes (`~/.istack/profile.md`, if there is one). *Done when:* `check` reports 0 findings and `stale` exits 0, or what remains is listed with its reason.
9. **Walk it cold.** Give a fresh agent (a subagent in Claude Code, a new agent in Codex) the walker's brief in `references/map.md` with the root path and five questions drawn from the inventory and the edges. Fix each miss in a file, not in the answer. *Done when:* all five were answered within the brief's limit, or each miss is listed with its fix.

**Refresh** (`/workspace refresh`): run steps 2 and 8. For each card that `stale` doesn't call fresh, read the lines it names, redo steps 4 and 6 for that card only, then `stamp` it. A new repository takes steps 3 to 6. **Check** (`/workspace check`): run step 8 and report.

## With the ledger
- Name the repository and branch on each tracker row: `track --id W1 --repo <index name> --branch <branch>`. A checkpoint then records each repository's head, and the handoff says when one has moved.
- The ledger hook says in one line how a repository's card stands, what it depends on and what uses it, the first time a session works in that repository. When a session starts it lists the stale cards of repositories on open rows.
- `pickup` runs `stale` for the goal's repositories before it trusts what a checkpoint says about them.

## Red flags
| If you're thinking | Do this instead |
|---|---|
| "I'll copy each repo's commands into the root so agents find them faster." | The root routes. Facts live in the owning repository. |
| "A sentence on what each service does would help." | A card holds cited edges only. A summary goes stale without anyone noticing. |
| "I'll run `git status` at the root." | The root is not the repository. Use `git -C <path>`. |
| "This `.env` would tell me what the service calls." | Never open secret files. Read the example file, the manifest and the deploy values. |
| "`edges` shows nothing more, so the card is whole." | It sees manifests and names. Read the configuration, the clients and the consumers too. |
| "The name matched, so it is an edge." | A candidate is a place to read. Rule it out when it is a label, a comment or a word that only looks like the name. |
| "It is only a test helper, so I'll rule it out." | If the other repository changing it would break this one, it is a dependency. Say "dev dependency" in the phrase. |
| "Small diff, restamp." | Read each line `stale` names first. A stamp says you did. |
| "No card, so nothing depends on it." | No card means not examined. |
| "I'll clone the missing repositories now." | Clone on demand, when a task needs one. |
| "That AGENTS.md is long but useful." | Over 6,000 bytes is a finding. Move detail to `docs/` and point to it. |
| "I'll push the AGENTS.md fixes." | Commit on a branch. The human pushes. |
| "The plan is obvious; I'll write while I ask." | Nothing is written before approval. |

## Verify
- [ ] Nothing but a draft of the plan was written before the human approved it.
- [ ] The root `AGENTS.md` has one pointer line per approved repository, no worktrees, and no repository facts beyond the phrase.
- [ ] `check` reports 0 findings, and its output is in the reply.
- [ ] `stale` calls every card fresh, or each exception is listed with its reason.
- [ ] Every card line was read at its cited line. No card holds a summary, a host, an address or a secret.
- [ ] The cold walk ran, and each miss was fixed in a file.
- [ ] No secret file was opened and nothing was pushed.

## Reply
```
Workspace <root>: <n> repositories listed (<a> added in this run, <m> missing on disk, <w> worktrees not listed); <k> areas or "no areas".
Index: <path> (<bytes> bytes). Map: <the "Map:" line that check prints>.
check: <n> findings. stale: <fresh>/<cards> fresh; <each other card and its reason>.
Walk: <n>/5 answered within the limit; <each miss and its fix>.
| Repository | AGENTS.md bytes | Verdict | Fix | Status |
Waiting on you: <numbered push commands per fixed branch, and owner questions still open; omit if none>.
```

## Credits
The home repo idea (one folder holding shared skills and a pointer line per repository, sessions starting there, one worktree per feature) is "The Home Repo Pattern" from AI Hero (aihero.dev). Treating `AGENTS.md` as a table of contents rather than a manual, and checking documents by script, follow OpenAI's "Harness engineering". The route-only entry file tested by a cold walk, a card that counts as checked only with a date, a commit and citations, recording what a change does not reach, finding referrers before moving content, and never deleting come from the Interpretable Context Methodology (the `icm-architect` skill and arXiv:2603.16021). Calling a document stale when the code it describes has changed follows the `documentation-and-adrs` skill in Addy Osmani's agent-skills.
