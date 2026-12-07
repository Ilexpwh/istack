# Changelog

## 0.7.0 — 2026-12-08

A workspace map that knows when it is stale: an index, one cited connection card per repository, and a ledger that knows which repository each row is in.

- Skill: `workspace` now builds a map as well as the index. Each repository gets a connection card, `map/<name>.md`: what it depends on, one cited line per edge (`At path:line has token`), what was ruled out, what the owner said, and a generated Used by block, which ends by naming the listed repositories that have no card yet. A card holds no summary. The skill gains `refresh` and `check` arguments, and ends with a cold walk: a fresh agent answers five questions from the root plus two reads each.
- Script: `skills/workspace/scripts/workspace.py` with `inventory`, `edges`, `check`, `stale` and `stamp`. `inventory` tells linked worktrees and submodules from repositories, gives each repository's `AGENTS.md` the verdicts a script can, shows a remote without its login, and repeats no file's text. `edges` finds candidates in manifests and by a sibling's names in committed code: a name is matched by its letters, in any casing and however the code joins them (`orderhub` in `ORDER_HUB_URL`), every file is read as text whatever `.gitattributes` or your git configuration says, and what is left out is one list in `references/map.md`. It prints places and tokens, never the text of a line, and a token is the sibling's own name and nothing glued to it. `check` reports everything wrong with the index and the map, by line number where a line could not be read.
- Script: `stale` calls a card fresh, stale, broken, unstamped or unknown. Stale: a cited line changed, a candidate is not on the card, a file newly names a sibling the card rules out, or such a sibling goes by other names than at the stamp. Unknown, never fresh: the search could not run, git's answer was not in the form asked for, or a file whose name a card cannot cite names a sibling. `stamp` is the only command that writes. It refuses unless `check` would pass the card, every token is on its cited line at HEAD, no cited file has uncommitted edits, the search ran, and no candidate is undecided. It changes a card's `checked:` line and its Used by block and nothing else, leaves a card `check` refuses alone, and writes only inside the map folder that was there when it judged the index: a folder of the workspace's own, not a link, and not inside a repository below the root.
- Ledger: `track --repo NAME --branch NAME` says where a row's work is; the repository must be one git itself takes for a checkout. A checkpoint records the head of each open row's repository, and the handoff says when one has moved. `TRACKER.md` gains Repo and Branch columns.
- Ledger hooks: the hook tells the agent of a merge the tracker does not show. It does so when the session's command names a `git merge` of a branch that a row short of `merged` names, the newest entry of a branch's own reflog in that folder is that merge, made in the last quarter of an hour, the commit it brought in is the one the row's branch points at, and the checkout is the row's repository. It says what git recorded, with the command that records it, and lists it until the row says `merged`. It never holds a stop: it was built to, and three adversarial reviews each drew a false hold from it (`.out-of-scope/merge-finding-holds-a-stop.md`).
- **Changed, ledger hooks:** what may hold a stop rests on three things the hook can see, and its sentence says exactly those: a command of this session has the words `gh pr create` in it, a pull request's address stands alone on a line of its output, and no row of the task's tracker records that address. It reads "A command of this session has `gh pr create` in it, and its output has pull request <URL> alone on a line; no row of this task's tracker records it." Up to 0.6.0 the hook tried to tell the command from the same words in a message. Five adversarial reviews each found shell text that a reader took the wrong way, so that judgement no longer decides whether a stop is held (`.out-of-scope/reading-shell-text-to-hold-a-stop.md`): a command that only carries the words and prints an address the same way is held on too, and the reason says a pull request that is not part of the run needs nothing more. A row records a pull request by its address in any field, as `owner/repository#N`, or by its number in its pull request field. A finding that a session stored is repeated only in the shape a hook writes.
- Ledger hooks: in a workspace with a map, the first time a session works in a listed repository it gets one line: how the card stands, what the repository depends on and what uses it, how many listed repositories have no card yet, and its open rows. When a session starts, the handoff names the stale cards of repositories on open rows. Neither line holds a stop, and both are built from names the index lists and fixed phrases, never from a card's own words.
- Ledger hooks: to find where a merge ran, a command is read as a shell would read it, as far as it can be read with certainty: quotes and backslashes as a shell honours them, the body of a here-document as data up to its end word, a command given as a list of words word by word, and the script of `bash -lc "..."`, which is how Codex starts a shell, as shell text. The reader was run beside bash and zsh, with a `gh` that only records being started, on 12,104 generated commands and took none for `gh pr create` that neither shell started, apart from 8 texts both shells refuse to run; a fifth review still found a dozen shapes it takes the wrong way. It serves the merge note only, and nothing that holds a stop rests on it.
- Fix, ledger hooks: every git call from a hook passes `--no-optional-locks`, so a hook's `git status` no longer takes a repository's index lock while your own git command wants it, and variables such as `GIT_DIR` in the hook's environment no longer point it at another repository. A damaged `tracker.json`, a looping path or a deeply nested event gives one line on the error stream instead of a traceback. A pipe or a device where a ledger file should be no longer hangs the hook, and a session file's tool counter is a number whatever the file holds.
- Template: the home `AGENTS.md` template gains the map's routing line and the rule to read a repository's card before changing what it offers to others.
- Skills: `fan-out` names each worker's branch on its row, `plan-slices` names each slice's repository, and `pickup` runs `stale` for the goal's repositories.
- Upgrading from 0.6.0: nothing on disk has to change. An index written by 0.6.0 is read as it is. Codex users re-trust the hooks, because the ledger script changed. Tracker rows without `--repo` behave as before. The pull-request finding has a new sentence and no longer tries to tell `gh pr create` the command from the same words in a message; match on `istack sync`, not on its sentence.

## 0.6.0 — 2026-12-07

A ledger that stays true: hooks that work in every repository, status answers that read the ledger, and an evidence gate that reads the record.

- **Breaking, ledger:** the evidence gate reads the record. `verified`, and completion in run mode, need a filled Claim, Target, Treatment and Checked at for each verdict, a fenced block with the commands that were run, and every linked local file present. A record holding only a verdict is refused. Upgrading: rewrite thin records from `templates/evidence.md` before reusing them; this includes records a goal's completion names.
- Fix, ledger hooks: the hook went silent once the agent changed into a nested repository or a worktree, because it looked for its store from the working directory and stopped at the first `.git`. It now uses the store the session is bound to. A restore longer than the host's cap arrived as a short preview; it is now fitted into 9,000 characters and says what it left out. Hooks wait half a second for the lock instead of dropping the event, and git calls from a hook share a four-second budget.
- Ledger hooks: a prompt that asks where things stand gets the tracker rows as stored, the age of the records and what is not yet recorded. After a compaction the restore says the summary's state claims are unverified. On Stop, the hook holds the stop once for something it saw happen itself: a pull request this session's `gh pr create` printed that no tracker row records. One hold per finding and per human prompt, 20 per session, off in plan mode. It does not read the agent's reply: comparing the reply with the tracker by patterns was built three ways and cut after three adversarial reviews, each of which found it holding truthful replies (`.out-of-scope/reply-check-by-pattern.md`). `"sync_guard"` in `config.json` or `ISTACK_SYNC_GUARD` sets `block` (default), `warn` or `off`. Codex users re-trust the hook script.
- Ledger: `doctor` lists `out_of_step`, and `HANDOFF.md` gains "Unrecorded activity" and says `Dirty: unknown` when git does not answer. A bold `**Verdict:**` label is read as a verdict line; a verdict inside a code block is not. `bind` on an already-bound session keeps the guards' counters. The checkpoint reminder (`stop_guard`) is tagged `istack checkpoint`.
- Validator: runs the wired ledger hook from inside a nested repository for both hosts.
- **Breaking, skill:** `home-repo` is now `workspace` (`/workspace` in Claude Code, `$workspace` in Codex). Its steps are unchanged, and it writes the same root `AGENTS.md`, so nothing on disk needs to move. Upgrading: type the new name.

## 0.5.0 — 2026-12-05

`/ambitious`: a big goal from idea to a verified, running system, with engine gates that hold the order of work.

- Skill: `ambitious` (user-invoked) raises a short goal to the hardest version that can be checked, runs one charter round, researches prior art, writes a small document set in the project's `docs/` (a PRD that opens with the brief, research, architecture, ADRs, a roadmap), builds the checks and a walking skeleton first, then builds each milestone with the `feature` playbook and closes it with a fresh verifier. `scripts/check_docs.py` checks the documents in three stages (`brief`, `plan`, `done`). 33 skills.
- Subagent: `verifier`, a fresh-context judge that reads the contract and the running target, never the builder's account. 5 subagents.
- **Breaking, ledger:** `--blocked-by` edges are enforced. `todo → doing` and `blocked → doing` refuse while a blocker has not landed (`merged`, `released`, `verified` or `dropped`). Upgrading: land the blocker first, or clear a wrong edge with `--blocked-by ''`. With local commits only, record the merge into your integration branch as `merged`.
- Ledger: an id with a dot (`M2.W1-api`) is a child of `M2`; a parent cannot be `verified` while a child is open, and a child inherits its parents' edges. `- Keep going: N` in a goal's constraints lets the Stop hook keep the agent on open tracker rows, within N forced continuations between human prompts and only while the ledger keeps changing. A lock older than two minutes is treated as stale.
- Fix, ledger: the hooks no longer switch off for a whole session started with an agent flag.
- Goal format: `- Playbook: <name>` in the goal's constraints; `pickup` reads it to resume, and the router and `charter` write it.
- Skills: `research` subagents write notes to a file and reply in at most 15 cited lines. `prove-it-live` hands a milestone or whole-outcome verdict to an agent that did not build it. `plan-slices` prefixes slice ids with the milestone. `pause-safely` and `steer` set the goal's status.

## 0.4.0 — 2026-12-04

Validated ambition: more work per run only as fast as the checks keep up, after Addy Osmani's "Your Ambition is your Agent's Bottleneck" and an outside review.

- **Breaking, ledger:** `verified` and goal completion in run mode need an evidence record (`templates/evidence.md`) whose every Verdict is `VERIFIED`, with no `<...>` placeholders left. A URL alone, an empty file and a `NOT VERIFIED` or `INCONCLUSIVE` file are refused. Outside run mode, completion refuses evidence that names a file that doesn't exist. Upgrading a running ledger: write the record for each item before moving it to `verified`, and link URLs from inside it.
- Ledger: `- Inventory limit: N` in a goal's constraints makes `todo → doing` refuse while N items are finished but unverified. `track --due YYYY-MM-DD` sets a keep-or-kill date; overdue items appear in `SUMMARY.md`. `metrics` reports inventory, rework, revert commits, how long human-only steps waited, and dated items decided on time. `impossible` writes `IMPOSSIBLE.md` from items dropped with an `impossible (<model>): <why>` note. New goals record when they were created.
- Playbooks: `explore` builds several variants in parallel, cuts most with one shared check, and keeps or kills the rest by a dated threshold. `feature` and `afk-run` build missing checks first as `W0` slices. 13 playbooks.
- Skills: `plan-slices` names a check and a verify class (`auto`, `evidence`, `human`) for every criterion, adds `W0` check slices and a red flag for human-speed estimates. `charter` writes keep-or-kill criteria and an inventory limit, tags where each grant of authority came from, and never lets silence raise the tier or shorten the won't-do list. `report` reads `metrics`, adds a Signals line, and rechecks verified items when asked what is live. `fan-out` holds new waves at the inventory limit. `retro` reads `metrics` and keeps model limits in the impossible list. `techreport` plan mode gains the divide-by-30 ambition pass.

## 0.3.0 — 2026-12-03

Two new skills for technical documentation, and an independent evaluator gating every skill in CI.

- Skills: `systemview` maps a codebase as one cited HTML page (overview, system map, features, modules, flows, data, operations, risks, where to change what). `techreport` writes an analysis, research or plan report that opens with the verdict and the decisions needed. Both are user-invoked. Shared scripts: `inventory.py` (stdlib codebase inventory), `new_report.py` (scaffold) and `check_report.py` (required sections, code references resolved at the commit, diagram size, secrets, local paths, outside resources). `show-the-work`, `research` and the research playbook hand over to them. 32 skills; routing 130/130 and 78/78.
- Skills: model-invoked descriptions trimmed to fit Claude Code's skill-list budget (10,127 to 7,092 characters; routing unchanged at 120/120); `validate.py` enforces the budget. User-invoked skills opt out of implicit invocation in Codex. `istack-mode` and `ledger` gain Examples and Scripts sections.
- CI: NVIDIA SkillEvaluator Tier 1 on every skill, with reviewed per-skill baselines in `evals/skillevaluator/`.
- Hygiene: `.claude/CLAUDE.md` imports `AGENTS.md`, replacing the root `CLAUDE.md` symlink; `.claude/skills` is a generated pointer; the guard test builds its credential URL at runtime; the sample profile uses example addresses.
- Codex manifest: long description, developer, category, capabilities, links and starter prompts. README: Privacy section.
- README: images for the pitch, the six gaps, a run, the summary you come back to, the ledger's states and gates, the checks and the pack comparison, in light and dark variants drawn by `scripts/readme_images.py`. Always-on context in Claude Code is now about 3.6k tokens (was 5.7k).
- Docs: NVIDIA SkillEvaluator results for istack and six other engineering packs, with the comparison, security triage and planned fixes ([docs/skillevaluator](docs/skillevaluator/README.md)).
- README: "Your part" walkthrough, an example run summary, the ledger's evidence gates, a fuller comparison table and a "Checked, not claimed" section.
- Project page: `docs/index.html`, ready for GitHub Pages.

## 0.2.0 — 2026-12-02

**Breaking:** the pack is renamed from ilex-stack to istack. Behaviour is unchanged.

- Repository: `Ilexpwh/istack` (GitHub redirects the old URL). Plugin and marketplace: `istack@istack`.
- Skills: `/ilex-mode` is now `/istack-mode`, `/ilex-setup` is now `/istack-setup`.
- Profile and private terms: `~/.istack/` instead of `~/.ilex/`. `/istack-setup` moves an existing `~/.ilex/` folder.
- Environment switches: `ISTACK_GUARD`, `ISTACK_GUARD_SECRETS`, `ISTACK_PROFILE`, `ISTACK_PRIVATE_TERMS`.
- Standalone installs write `istack-install.json`.

**Upgrading from 0.1.0.**
1. Uninstall the old plugin: `claude plugin uninstall ilex-stack@ilex-stack` and `claude plugin marketplace remove ilex-stack`.
2. Install the new one: `claude plugin marketplace add Ilexpwh/istack`, then `claude plugin install istack@istack`.
3. Run `/istack-setup` once.
4. If you used the standalone installer, rerun `scripts/install.py`.

## 0.1.0 — 2026-12-01

First release of ilex-stack.

- `/ilex-mode` router with 12 playbooks, 12 principles, a worker contract and templates (mission, brief, meeting brief, PR body, evidence, AGENTS.md, home AGENTS.md).
- 30 skills across the lifecycle: intake, charter, design, plan, build, verify, review, ship, report, ledger, learn, workspace.
- Ledger engine merged from context-ledger 0.1.0, with a new run mode: tracker state machine (`todo → doing → pr-open → merged → released → verified`, plus `blocked` and `dropped`), decisions, blocked items with exact commands, glossary, evidence, and a generated `SUMMARY.md`. Completion refuses while run items or blockers are open.
- Guard hook: stops prompts that contain secrets; denies destructive git on shared hosts and literal secrets in commands.
- Claude Code subagents: worker, reviewer, security-auditor, ci-watcher.
- Packaging for Claude Code and Codex generated from one source, with a drift check; standalone project installer.
- Validation (template, links, hooks, secret scan, private terms) and TF-IDF routing evals in CI.
- Maintainer workflow: `docs/philosophy.md` (how the pack is built), `docs/evidence.md` (register E1–E20), `docs/evolving.md`, the `evolve-stack` maintainer skill with a redacting session miner for Claude Code and Codex transcripts, `evolve/` inbox and log.
