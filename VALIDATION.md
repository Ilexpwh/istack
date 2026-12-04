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
