# istack under NVIDIA SkillEvaluator

[SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator) is NVIDIA's open-source framework for evaluating agent skills and plugins. On 2 December 2026 we ran it on istack 0.2.0 (commit `6a1184a`) and, for comparison, on six well-known engineering packs: 236 shipped skills in all.

This is a self-run evaluation with a public tool. It is not a certification or an endorsement by NVIDIA, and istack is not part of NVIDIA's Verified Skills programme. Every number below can be reproduced with the commands at the end, and the raw tables are in this folder.

## Results for istack

| Check | Result |
| --- | --- |
| Skills that pass every blocking Tier 1 check | **25 of 30**, the second-highest rate of the seven packs |
| Schema and repository-governance failures | **0** (one of three packs with none) |
| Quality score, mean (A–F) | **87.7 (B)**, range 81.5–90.2; 13 skills at A, 17 at B; every skill above the 70 pass mark |
| Critical and high security findings, whole repository | 39 occurrences, all reviewed: **none exploitable** ([triage](istack-security-triage.csv)) |
| Secrets (Gitleaks), licence, Unicode smuggling, dependency audit | Pass |
| Always-on context in Claude Code | At least 2,791 tokens by SkillEvaluator's static estimate; Claude Code itself reports about 5.7k (`claude plugin details istack`). Skill bodies load only when used |
| Agent harnesses that load the skills | All 30 load in all 7 checked: Claude Code, Codex, Copilot CLI, OpenCode, OpenClaw, Hermes, pi. None is dropped; most are marked degraded, because of the skill-list size below and because some harnesses ignore `disable-model-invocation` |

The five skills that miss the Tier 1 gate are `draft-message`, `istack-setup`, `land` and `security-check` (scanner pattern hits, triaged below) and `istack-mode` (SkillEvaluator marks its security scan incomplete because SkillSpector's own risk score is lower than the issues it lists).

## Compared with six engineering packs

| Pack | Skills | Quality mean | Tier 1 pass | Schema fails | Security fails | Skill-list size vs. budget¹ | Always-on tokens² |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **istack** | 30 | 87.7 | **83%** | **0** | 4 | 1.27× | 2,791 |
| [pstack](https://github.com/cursor/plugins/tree/main/pstack) | 59 | 83.4 | 81% | 4 | 6 | 0.04× | 72 |
| [Cursor Team Kit](https://github.com/cursor/plugins/tree/main/cursor-team-kit) | 18 | 86.9 | 100% | 0 | 0 | 0.27× | 767 |
| [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | 26 | 88.3 | 50% | 0 | 11 | 1.36× | 2,979 |
| [mattpocock/skills](https://github.com/mattpocock/skills) | 27 | 84.8 | 26% | 15 | 4 | 0.28× | 1,483 |
| [obra/superpowers](https://github.com/obra/superpowers) | 15 | 89.1 | 53% | 1 | 7 | 0.33× | 664 |
| [garrytan/gstack](https://github.com/garrytan/gstack) | 61 | 89.3 | 0% | 61 | 58 | 1.09× | n/a³ |

¹ Characters in the names and descriptions of skills the model can invoke on its own, against the roughly 8,000 characters Claude Code lists on a 200k-token context window (or when the window is unknown). ² SkillEvaluator's static estimate of what Claude Code loads into every session with the plugin installed natively; for istack and superpowers it marks the figure as a lower bound. ³ gstack ships no plugin manifest, so there is no bundle-level figure.

How to read it:

- **Quality scores cluster.** The rubric docks every pack for the same template sections (Purpose, Limitations, Troubleshooting, `metadata.author` and `metadata.tags`), so all seven land between 83 and 90. A few points here is not a real difference.
- **The Tier 1 gate separates the packs more.** It fails a skill on any blocking schema, PII or security finding. gstack fails every skill on unrecognised frontmatter fields, and mattpocock/skills fails 15 on a missing top-level heading.
- **Most security failures in every pack are pattern hits on safety advice.** A skill that says "never run `git reset --hard`" trips the same rule as one that runs it.

Full tables: [packs.csv](packs.csv) (one row per pack) and [all-skills.csv](all-skills.csv) (one row per skill, all 236).

## Security triage

SkillSpector, Gitleaks and Bandit reported 39 critical or high occurrences across the whole repository, tests and docs included. Each one was read in context ([istack-security-triage.csv](istack-security-triage.csv)):

| Verdict | Count | What they are |
| --- | ---: | --- |
| False positive | 30 | Text or tests that forbid or block the risky action: "Never `git reset --hard`", the guard's own test cases, the credential-file checklist in `security-check`, `git@github.com` SSH remotes read as email addresses |
| By design | 6 | `validate.py` and the installer tests run the plugin's own hook commands with `shell=True`; `istack-setup` reads the plugin list to find the install |
| Scanner limit | 1 | SkillSpector cannot model what hook scripts do with their input (superpowers gets the same finding) |
| Fix | 2 | A credential-shaped database URL written literally in a guard test, and an example address in the sample profile |

## Overlap with other packs (Tier 2)

Tier 2 compared every skill description with every other (embedding similarity, threshold 0.75), run locally with `nomic-embed-text`.

- **18 of istack's 30 skills** have a close counterpart in another pack, most often mattpocock/skills (`diagnose` and `diagnosing-bugs` at 0.88, `grill` and `grill-me` at 0.87, `tdd` and `tdd` at 0.86) and pstack (`architect` at 0.86).
- **12 have none:** `istack-mode`, `istack-setup`, `intake`, `charter`, `plan-slices`, `ledger`, `report`, `draft-message`, `deploy-safely`, `cleanup`, `home-repo` and `threat-model`. They are the delegation layer that istack exists to add.
- Inside istack, 8 of 435 skill pairs are that similar (1.8%), for example `review-change` and `security-check`.

Each skill's closest match: [istack-overlap.csv](istack-overlap.csv).

## What we're fixing next

| # | Finding | Fix | Expected effect |
| --- | --- | --- | --- |
| 1 | The 19 model-invocable descriptions total 10,127 characters (439–765 each), so Claude Code shortens its skill list on 200k-token models | Trim each to a trigger-first sentence near 300 characters, or make phase skills that only the router calls user-invoked; add a validator check on the total; rerun the routing evals | List fits the budget; routing stays at 120/120 |
| 2 | `CLAUDE.md` and `.claude/skills` are symlinks, and SkillEvaluator's plugin validation stops at the first one | Make `CLAUDE.md` a one-line `@AGENTS.md` import; generate `.claude/skills` from `scripts/package.py` or exclude it | Plugin-level validation runs as shipped |
| 3 | Literal credential-shaped URL in `tests/test_guard.py` | Build it at runtime, as AGENTS.md already requires | Clears the only critical secret finding |
| 4 | Example address in `istack-setup/assets/profile.example.md` | Use an example.com address; record the SSH remote as a reviewed PII waiver | `istack-setup` passes the PII check |
| 5 | Reviewed false positives block the Tier 1 gate | Add SkillEvaluator to CI with a reviewed SkillSpector baseline, so only new findings fail | Tier 1 gate 30 of 30, held in CI |
| 6 | `istack-mode` and `ledger` score 65 on correctness: no worked example, scripts not listed in a table | Add a short Examples section and a scripts table to each | Both reach the A band |
| 7 | Codex manifest `interface` lacks longDescription, developerName, category and other fields | Fill them in `scripts/package.py` | Clears the manifest warning |

Each fix follows [AGENTS.md](../../AGENTS.md): an evidence row, a log entry, and the routing evals rerun after any description change.

## Not measured yet

Everything above is static: no agent ran. SkillEvaluator's Tier 3 runs a real agent on the same tasks with the pack installed and without it, and reports the lift. A ten-case engineering benchmark is ready for it: a boundary bug, test-first feature work, a diff review, a security pass, a rate-limit plan, a fix that only a live run exposes, a refactor, a handoff note, a flaky test and one negative control. It passes SkillEvaluator's strict dataset check. Results will be published here when it has run. Until then, no claim is made that istack improves an agent's results more than any other pack.

The LLM-judged checks (Tier 1 rubric review and LLM security review, Tier 2 dedup verdicts) were also not run, so SkillEvaluator reports publication eligibility as incomplete.

## Method

- **Tool:** SkillEvaluator 1.4.0 from source, with SkillSpector 2.13.7, Gitleaks 8.30.0 and Bandit. Semgrep, which is optional, was not installed.
- **Skills evaluated:** what each pack ships. That is the plugin manifest's skill list where there is one (mattpocock/skills lists 27 of its 40 folders), the `skills/` folder otherwise, and gstack's top-level skill folders without test fixtures. Repositories were cloned on 2 December 2026.
- **Per skill:** `skillevaluator tier1 <skill> --no-llm` and `skillevaluator harness-check <skill>`.
- **Per pack:** `skillevaluator validate <pack> --tiers 1 --no-llm`, run twice, once as shipped and once on a copy with symlinks resolved, since the validator refuses symlinks.
- **Skill-list budget:** computed the same way for every pack from each skill's frontmatter, counting only skills without `disable-model-invocation`. harness-check measures the budget only when skills sit in a folder named `skills/`.
- **Tier 2:** `skillevaluator similarity-check <all skills> --type skill` against a local Ollama server (`nomic-embed-text`).

```sh
uv tool install --python 3.13 "skillevaluator[all]"   # Python 3.12–3.14
skillevaluator tier1 skills/tdd --no-llm -r json -o reports/tdd
skillevaluator harness-check skills/tdd
skillevaluator validate . --tiers 1 --no-llm -r json,html -o reports/bundle
```
