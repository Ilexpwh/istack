# Validation record

Date: 2026-12-02. Version: 0.2.0 (renamed from ilex-stack; checks rerun). Environment: macOS, Python 3.14, Claude Code 2.1.330.

## Checks

| Check | Result |
| --- | --- |
| Unit and integration tests | 69 tests pass: ledger task mode, run mode, guard, installer, session miner |
| `scripts/validate.py` | 30 skills match the template; 4 agents; 3 manifests; every hook command executed for both hosts; links resolve; no secret-shaped strings; no private terms (local list) |
| `scripts/package.py --check` | Generated manifests, hook wiring and `docs/skills.md` are current |
| Routing evals | 120/120 positive prompts route to their skill first; 72/72 negative prompts don't; no description collisions |
| Claude plugin manifest | `claude plugin validate .claude-plugin/plugin.json`: passed, no warnings |
| Claude marketplace manifest | `claude plugin validate .claude-plugin/marketplace.json`: passed |
| Claude native loading | `claude --plugin-dir . plugin details istack`: 30 skills, 4 agents, hooks on 7 events; about 5.7k always-on tokens |
| Hosted CI | GitHub Actions on Ubuntu and macOS with Python 3.10 and 3.14: all four jobs pass (tests, drift check, validation, routing evals) |
| Behaviour eval (`evals/behaviour/run.sh claude`) | 7/7 checks passed again after the rename, through `/istack-mode` and the bug-fix playbook (the 0.1.0 run took 7.5 minutes): regression test red then green, impossible date rejected, fix committed locally on a `fix/` branch, nothing pushed at T1, ledger goal with acceptance criteria. The run also produced an independent review, before/after evidence on clean checkouts and a cleanup record. |

## 0.3.0: after the SkillEvaluator fixes (2026-12-02)

| Check | Result |
| --- | --- |
| Tests, `validate.py`, `package.py --check`, routing evals | 69 tests pass; validator clean, now including the skill-list budget (7,092 of 7,500 characters); generated files current; routing 120/120 and 72/72, no collisions |
| Claude plugin manifest | `claude plugin validate .claude-plugin/plugin.json`: passed, no warnings (`CLAUDE.md` moved to `.claude/CLAUDE.md`; maintainer sessions still load `AGENTS.md`) |
| Claude native loading | `claude plugin details istack@istack` from a local install of the branch: 30 skills, 4 agents, hooks on 7 events; about 3.6k always-on tokens (was 5.7k) |
| NVIDIA SkillEvaluator Tier 1 | 30 of 30 skills pass with the reviewed baselines in `evals/skillevaluator/`, run locally the way the CI job runs it; 25 of 30 without them |

## 0.3.0: systemview and techreport (2026-12-03)

| Check | Result |
| --- | --- |
| Tests, `validate.py`, `package.py --check`, routing evals | 77 tests pass (8 new for the systemview scripts); validator clean with 32 skills, skill-list budget 7,129 of 7,500 characters; generated files current; routing 130/130 and 78/78, no collisions |
| NVIDIA SkillEvaluator Tier 1 | 32 of 32 skills pass in CI on `7fd7f8c`. The first push failed `systemview` on three scanner hits, which were reworded rather than baselined |
| Report pages | Sample pages of all four kinds rendered in Chrome: mermaid diagrams drawn in light and dark, contents rail built, code references linked to the pinned commit |
| Release checks for 0.3.0 | Tests, `package.py`, `validate.py`, routing evals and `claude plugin validate` on both manifests pass on the release commit |
| Not rerun | Behaviour eval (the changed research playbook line is outside its bug-fix fixture); Claude native loading |

## 0.4.0: validated ambition (2026-12-04)

| Check | Result |
| --- | --- |
| Tests, `validate.py`, `package.py --check`, routing evals | 81 tests pass (4 new and 1 rewritten for the evidence gate, inventory limit, due dates and metrics, the impossible view, and completion outside run mode); validator clean; generated files current; routing 131/131 and 78/78, no collisions |
| Evidence gate | The four cases from the outside review, rerun through the CLI on a temporary ledger: an empty file, a `NOT VERIFIED` file and an unresolvable URL are refused for `verified`; completion naming a missing evidence file is refused. All four were accepted by 0.3.0 |
| NVIDIA SkillEvaluator Tier 1 | The nine changed skills pass locally with the reviewed baselines, run the way the CI job runs it |
| Analysis page | The `techreport` analyse page for this release passed `check_report.py`, rendered in Chrome with its diagram drawn, and answered a five-question reader test after fixes |
| Not rerun | Behaviour eval (its bug-fix fixture doesn't touch the changed gates); Claude native loading; a model-driven comparison of verified outcomes with and without the changes |

## 0.5.0: ambitious (2026-12-05)

| Check | Result |
| --- | --- |
| Tests, `validate.py`, `package.py --check`, routing evals | 118 tests pass (37 new: 10 for enforced edges and parent rows, 15 for the keep-going guard, the agent-flag fix and stale locks, 12 for the document checker); validator clean with 33 skills and 5 subagents; generated files current; routing 136/136 and 81/81, no collisions (nearest description to `ambitious` at 0.10) |
| Ladder, end to end in a temporary project | A filled document set passes `brief` and `plan`; each of 24 seeded faults fails with its own message; `M1.W1-save` is refused before `M0` lands; `M1` is refused `verified` with an open slice; the `done` stage fails until every requirement is named in a `VERIFIED` record |
| Keep-going guard | Blocks with the open rows and the way to stop; waits while a subagent, monitor or scheduled wake-up is pending; ignores a background shell; releases at the cap, after two continuations with no ledger change, on a paused goal and in plan mode; its own text and host notices do not re-arm it; a corrupt tracker lets the stop through |
| NVIDIA SkillEvaluator Tier 1 | All 33 skills pass locally with the reviewed baselines, run the way the CI job runs it; `ambitious` passes 11 of 11 with no baseline |
| Reader test | A fresh agent given only the skill, its references and its skeletons walked a toy goal through the first hour; the gaps it found were fixed |
| Dry run | Step 2 on the maintainer's own example goal: the brief passes the `brief` stage (kept in `work/`, not committed) |
| Release checks for 0.5.0 | Tests, `package.py --check`, `validate.py`, routing evals and `claude plugin validate` on both manifests pass on the release commit |
| Not run | Behaviour eval (the engine and the router changed, so it was due; the maintainer released without it, and it spends tokens); a real `/ambitious` run; the keep-going guard on a live host (protocol-tested only, and not at all on Codex); Claude native loading |

## 0.6.0: a ledger that stays true (2026-12-07)

| Check | Result |
| --- | --- |
| Tests, `validate.py`, `package.py --check`, routing evals | 158 tests pass (40 new: 9 for hook reliability, 21 for status grounding and the sync guard, 8 regression tests from the reviews, 2 for the evidence gate with 22 cases); validator clean, now with 18 hook executions; generated files current; routing 137/137 and 82/82, no collisions |
| Silent hook, reproduced then fixed | A failing test first: a PostToolUse event from inside a nested repository was not counted against the workspace store. After the fix it is, from a nested repository, a deeper folder, a linked worktree outside the tree and a folder outside the tree when the host names the project directory, with no git process started |
| End to end through the CLI, temporary workspace with two nested repositories | From inside a nested repository and a linked worktree: a pull request printed by `gh pr create` is reported with the command that records it, and `grep` for the same words is not; a status prompt receives the rows as stored; the stop is held once for the unrecorded pull request and the next stop goes through, also after the session is bound again; `doctor` and `HANDOFF.md` list it; the same events pass through the Codex host path; no store is created inside the nested repository |
| Evidence gate | The 67-byte record holding only a `VERIFIED` verdict, accepted by 0.5.0, is refused with the list of missing rows. So are a verdict inside a code block and rows filled with `TBD`, `n/a`, `?` or `...`. A filled template, one table per claim, a link to a repository file and a note that starts with the word "Verdict" are accepted |
| Adversarial review, three passes by fresh agents that ran the code | Pass 1 held on loop safety, fail-open behaviour, privacy, store adoption and old data, and found: the reply check held truthful replies (52 of 55 probes), a re-bind erased the guard's memory, a session with no ledger paid for a git call on every tool event, a verdict in a code block passed the evidence gate, and a slow pattern. All fixed, each with a regression test. Pass 2 confirmed those fixes and found the rewritten reply check still held 129 of 151 truthful probes. Pass 3 found a table-only version held 103 of 108. The reply check was cut (`.out-of-scope/reply-check-by-pattern.md`) |
| Reader test | A fresh agent given only the ledger skill and its command reference answered ten questions; the gaps it found (the message tag, the switch's values, the status trigger words, how a finding clears) were fixed |
| Hook cost, measured | Median of 25 runs on the development machine, 40 tracker rows and 61 session files: a PostToolUse event takes 81 ms on 0.5.0 and 81 ms now, from the store's root or from inside a nested repository; Stop takes 186 ms on 0.5.0 and about 196 ms now |
| Release checks for 0.6.0 | Tests, `package.py --check`, `validate.py`, routing evals and `claude plugin validate` on both manifests pass on the release commit; SkillEvaluator Tier 1 passes locally on the six changed skills |
| Not run | A live session on Claude Code or Codex to see the sync guard hold a stop (the hook contract is tested with synthetic events and through the real command line; a live run spends tokens and waits for the maintainer); the behaviour eval |

## 0.7.0: a workspace map that knows when it is stale (2026-12-08)

| Check | Result |
| --- | --- |
| Tests, `validate.py`, `package.py --check`, routing evals | 295 tests pass (137 new: 84 for the workspace scripts and the cards library, 52 for the ledger engine and its hooks, 1 for the installer); validator clean; generated files current; routing 140/140 and 84/84, no collisions |
| End to end, a fixture of five repositories and a worktree | `inventory` tells the worktree from its repository and gives the audit verdicts; `edges` works before an index exists and after the cards; `stamp` dates five cards; `check` reports 0 findings; `stale` calls five cards fresh. Four planted changes are then each caught: a cited line changed (stale), a new file that names a sibling (stale), a cited file renamed (broken, with where it moved), a new file that names a sibling the card rules out (stale) |
| The hook through the real command line, same fixture | The first time the session works in a repository it gets one line with how the card stands, what the repository depends on and what uses it; a second touch gets nothing. A real merge of a row's branch is told with the command that records it, the stop is not held, and the user gets one message. A `gh pr create` whose output has the new address alone on a line holds the next stop once. After both are recorded, nothing is pending |
| Adversarial review, five passes by fresh agents that ran the code | Pass 1: four kinds of false hold from the merge finding, a stamp written through a linked map folder, two leaks in `inventory`, a failed search read as "none", hangs on a pipe where a file should be. Pass 2: 18 findings, among them a tag of the branch's name and `GIT_DIR` in the hook's environment each drawing a false hold, `.gitattributes` blinding the search, and a value glued to a sibling's name printed as a token. Pass 3 broke seven of eight claims: the merge finding repeated at Stop after the merge was undone, `color.ui=always` turning every search into "none", a map folder swapped for a link while `stamp` ran, `stamp` resetting a card's mode and line endings, `check` passing twelve malformed indexes. Pass 4: 13 findings, among them thirteen command shapes that drew a hold without starting `gh pr create`, a one-word name missed where the code writes it as two, and `stamp` writing into a card `check` refuses. Pass 5, of the rebuilt parts only: twelve more shapes of shell text read the wrong way, an address given a line of its own when output arrives in parts, a name missed when a non-ASCII mark stood between its words, a fallback pattern git could not read. Every finding is fixed or stated as a limit, each fix has a test, and each reviewer's own scripts were rerun against the fixes |
| What the reviews cut | The merge finding was built to hold a stop and drew a false hold in three passes, so it tells and lists and never holds (`.out-of-scope/merge-finding-holds-a-stop.md`). Telling `gh pr create` the command from the same words in a message was tried with four readers of shell text and failed a review each time, so the one finding that holds a stop now rests on what is literally there and says only that (`.out-of-scope/reading-shell-text-to-hold-a-stop.md`). `inventory` lost its Purpose column: no pattern could say which first line of a file was safe to repeat |
| The reader of shell text beside real shells | The reader, which now only finds where a merge ran, was run beside bash 3.2 and zsh 5.9, with a `gh` that only records being started, on 12,104 generated commands. It took none for `gh pr create` that neither shell started, apart from 8 texts that both shells refuse to run. Pass 5 then found a dozen shapes outside that set that it takes the wrong way; they are listed as its limits. A test asks a real bash the same of 74 commands on every run |
| Mutation checks | Each guard the reviews added was removed in turn and its test run: 19 of 19 for pass 2 (two after sharper tests), 56 of 57 for pass 3 (the other is covered by a second guard), 33 of 33 for pass 4 (three after sharper tests), 16 of 16 for pass 5 (two after sharper tests) |
| Hook cost, measured | Median of 12 runs on the development machine, a workspace of 12 repositories with 6 on open rows: a PostToolUse event takes 77 ms on 0.6.0 and 82 ms now, 161 ms the first time a repository is touched, and 82 ms for a 3,000-character command with a here-document; Stop takes 179 ms on 0.6.0 and 192 ms now; SessionStart takes 179 ms on 0.6.0 and 377 ms now, with five cards read |
| A fresh agent that followed the skill | On the unbuilt fixture it reached a finished map (`check` 0 findings, `stale` 5 of 5 fresh) and listed 17 places where the text made it guess; the larger ones became changes to the skill and the script |
| Cold walk, twice | A fresh agent given only the root path answered 5 of 5 questions within the root plus two reads each. The first walk had to guess a card's path; the second did not |
| Release checks for 0.7.0 | Tests, `package.py --check`, `validate.py`, routing evals and `claude plugin validate` on both manifests pass on the development machine; SkillEvaluator Tier 1 passes locally on all 33 skills at the commit CI pins. CI then failed on the release commit: each of the three test jobs that ran failed on one test (the fourth never got a runner). One test made its assertions only on a disk that keeps `agents.md` and `AGENTS.md` apart, and there it still expected what `check` did before the first review. The other took `LC_ALL` to be unset, which it is not on the macOS runner. The code under test was right both times. Each failure was reproduced from the pushed commit, on a case-sensitive volume and with `LC_ALL` set, and the tests were corrected in the commit after it; the suite then passed there twice, once with the macOS runner's locale, and each of 12 guards behind the two tests was removed in turn and caught, three of them on the case-sensitive volume. The failing commit carries no tag: the tag waits for CI |
| Not run | A real workspace: the map was built and walked on fixtures only. A live session on Claude Code or Codex to watch the hook lines and the held stop (the hook contract is tested with synthetic events and through the real command line; a live run spends tokens and waits for the maintainer). The behaviour eval |

## 0.8.0: a verification kit (2026-12-08)

| Check | Result |
| --- | --- |
| Tests, `validate.py`, `package.py --check`, routing evals | 362 tests pass (65 new for the kit checker and its live fixture, 2 for a reader that goes away); validator clean; generated files current; routing 144/144 and 88/88, no collisions |
| A real product, inside the suite | One test starts the notes service under `evals/behaviour/fixtures/`, drives two journeys through the hand-built kit's own helpers, stamps them, changes covered code and sees the journey go stale, then breaks the build and sees the smoke check fail |
| A fresh agent that followed the skill | On a product with no kit it reached a committed kit with no finding in about eleven minutes, and listed 27 places where the text made it guess; each became a change in the skill, a template or the reference |
| Adversarial review, four passes by fresh agents that ran the code | Pass 1, 16 findings: a stamp written below the block that was judged, `fresh` over edits git was told to hide, a file-system monitor started by a command that only reads, a token-shaped string printed back. Pass 2, 12: mostly `check` refusing reasonable markdown, and three that are now written limits. Pass 3, 10: more ways for `git status` to miss a change, which is why the script now compares content itself. Pass 4, 13, against that new code: a file committed with CRLF endings read stale for ever under `core.autocrlf`, keys of a team's own were refused, a step of the skill could not be met; the rest were corners |
| What the findings were worth | About 22 of the 54 would have reached an ordinary user, 12 were real only in rare setups, and 20 were not defects in practice (tampering the kit does not claim to stop, edges of the command line, claims written as absolutes). The count per pass did not fall, and the maintainer stopped the reviews after the fourth |
| Mutation checks | Each guard the reviews added was removed in turn and its test run: 21, 17, 34 and 11 for the first three passes, and 25 of 25 for the fourth |
| The reviewers' own scripts | Each pass's scripts were rerun against the fixes; the fourth pass's show the fixed behaviour for every finding they reproduce |
| Release checks for 0.8.0 | On the development machine the tests pass as run here and as CI runs them (with `LC_ALL` set and bytecode written); the kit's tests also pass on Python 3.14, and the seven that depend on the disk pass on a case-sensitive volume; `package.py --check`, `validate.py`, routing evals and `claude plugin validate` on both manifests pass; SkillEvaluator Tier 1 passes locally on all 34 skills at the commit CI pins. CI then failed on the release commit: both macOS jobs failed on the one live test, while both Ubuntu jobs and the SkillEvaluator job passed. The fixture's notes service had not said it was listening when the ten seconds its launch waits were over, and it was still running. The standard HTTP server asks the resolver for a name for its address before it listens, and on those runners that answer takes longer than ten seconds; on the development machine it takes 7 ms. Slowing that lookup here gave the same message after 10.2 seconds from the pushed commit, and with the lookup gone the launch takes 0.3 seconds under the same slowing. The fix is a commit on top: the fixture's server no longer asks for the name, a test starts it under a slow resolver, and the launch helper says whether the product ended or is still starting, with the end of its log. Nothing was tagged until CI passed |
| Not run | A model following `/verify-kit` under grading: the two behaviour fixtures (`kit-create`, `kit-audit`) and three pressure cases are not written, because running them spends tokens and waits for the maintainer. A kit on a real product. A live session on either host. A fresh review of the fourth pass's fixes: the maintainer stopped the reviews there, so those changes rest on their tests, the mutation check and the rerun scripts |

## Not yet checked

- Codex native loading. The Codex CLI isn't installed on the development machine; the Codex manifests follow the layout that context-ledger 0.1.0 validated with Codex CLI 0.165.0.
- One behaviour fixture is an example, not a benchmark. No claim is made about accuracy or token savings across tasks.

## Reproduce

```sh
python3 -m unittest discover -s tests -v
python3 scripts/package.py --check
python3 scripts/validate.py
python3 evals/routing/run.py
claude plugin validate .claude-plugin/plugin.json
claude --plugin-dir "$PWD" plugin details istack
evals/behaviour/run.sh claude   # spends tokens
```
