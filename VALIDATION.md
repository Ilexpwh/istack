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
