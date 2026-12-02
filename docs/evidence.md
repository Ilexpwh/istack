# Evidence register

Each row is an observation from real agent runs and where it is encoded. Before adding a rule, find the row it reinforces. Add a new row only for something new. Observations are paraphrased; no transcript text, names or hosts appear here.

**Strength.** Strong: repeated across sessions, or an explicit always/never. Medium: one explicit correction, or a pattern accepted more than once. Weak: one ambiguous case (not acted on).

| ID | Observation | Strength | Encoded in |
|---|---|---|---|
| E1 | The agent wrote numbered manual steps for the human when it had a shell and the access to do them. | Strong | [`no-homework`](../skills/istack-mode/principles/no-homework.md); `istack-mode` red flags; `report`'s "Waiting on you" takes one exact command per item; ledger `block --command` |
| E2 | "Tests pass" or "merged" was reported as done while the running service still misbehaved. | Strong | [`seen-working`](../skills/istack-mode/principles/seen-working.md); [`prove-it-live`](../skills/prove-it-live/SKILL.md); ledger refuses `verified` without evidence |
| E3 | Long runs crossed days, compactions and machines; decisions and next steps were lost or misremembered. | Strong | [`ledger`](../skills/ledger/SKILL.md) and its restore hooks; [`handoff`](../skills/handoff/SKILL.md); [`pickup`](../skills/pickup/SKILL.md) |
| E4 | Parallel subagents stalled and nobody noticed until the human asked, repeatedly; the human then asked the agent to take over their work. | Strong | [`parallel-and-visible`](../skills/istack-mode/principles/parallel-and-visible.md); [`fan-out`](../skills/fan-out/SKILL.md) time limits and takeover; worker board in [`report`](../skills/report/SKILL.md); `pickup-or-takeover` playbook |
| E5 | After a rate limit, runs fell back to a weaker model without saying so; the human rejected that and asked for the stronger model and a restart. | Medium | `parallel-and-visible`; [`worker.md`](../skills/istack-mode/worker.md); profile "Model policy" |
| E6 | The same environment facts were re-taught every session: which git identity, which network route, which tool versions. | Strong | Private profile via [`istack-setup`](../skills/istack-setup/SKILL.md); read in `istack-mode` step 1 |
| E7 | Questions meant as "just asking" were treated as requests to act. | Medium | `istack-mode` "Not for"; [`intake`](../skills/intake/SKILL.md) tags nothing as this run's work for "just asking" |
| E8 | New input mid-run was acknowledged in chat but never reached the plan or goal. | Medium | [`charter`](../skills/charter/SKILL.md) goal revision; `steer` playbook; ledger `goal-revise --reason` |
| E9 | Hundreds of installed skills overlapped and went unused; the human asked why and pruned them. | Medium | One router; about 30 skills; routing evals; sprawl audit in `istack-setup` |
| E10 | The human picked the "(Recommended)" option every time. | Strong | `charter` asks one numbered round with recommended answers and proceeds on them when the human is away |
| E11 | Passwords and auth codes were pasted into prompts and stored in plain-text history. | Strong | [`secrets-stay-out`](../skills/istack-mode/principles/secrets-stay-out.md); the guard hook blocks secret-shaped prompts |
| E12 | Real specs arrived as meeting recordings and colleagues' chat messages, in more than one language. | Strong | `intake` and the meeting-brief template; [`draft-message`](../skills/draft-message/SKILL.md) answers in the recipient's language |
| E13 | The human checked outcomes, not code: status questions, screenshots, "show me the work and why", diagrams. | Strong | [`report`](../skills/report/SKILL.md) Question/Answer/Evidence; [`show-the-work`](../skills/show-the-work/SKILL.md); ledger `SUMMARY.md` |
| E14 | Shared machines broke in quiet ways: a shared stash stack, message text in shell commands being executed. | Medium | [`clean-shared-hosts`](../skills/istack-mode/principles/clean-shared-hosts.md); the guard denies bare stash and hard reset; bodies passed as files |
| E15 | The same person wanted no check-ins on a team staging service and a review after every wave on a personal app. | Strong | [`autonomy-by-stakes`](../skills/istack-mode/principles/autonomy-by-stakes.md); `personal-project` playbook |
| E16 | Merges relied on an independent agent's read, not the author's own review. | Medium | [`check-the-claim`](../skills/istack-mode/principles/check-the-claim.md); [`review-change`](../skills/review-change/SKILL.md); `reviewer` subagent |
| E17 | About a hundred worktrees were left behind after merged runs. | Medium | [`cleanup`](../skills/cleanup/SKILL.md); "Created:" list in the checkpoint |
| E18 | Work spanned dozens of repositories; agents needed a routing index, not one repo's view. | Medium | [`home-repo`](../skills/home-repo/SKILL.md); the home AGENTS.md template |
| E19 | Handoff rules said: when a tool or classifier denies an action, don't work around it, report it. | Medium | [`denied-means-stop`](../skills/istack-mode/principles/denied-means-stop.md) |
| E20 | Overnight runs worked best from one reusable mission prompt: issue, implement, deploy, verify, keep a ledger, fan out, don't wait on others. | Strong | `afk-run` playbook; [mission template](../skills/istack-mode/templates/mission.md) |
| E21 | An independent evaluator (NVIDIA SkillEvaluator) refused to scan the tree because `CLAUDE.md` and `.claude/skills` were symlinks, and flagged a credential-shaped URL written literally in a guard test and an example email in the sample profile. | Medium | `.claude/CLAUDE.md` imports `AGENTS.md`; [`package.py`](../scripts/package.py) generates `.claude/skills` pointers; [`test_guard.py`](../tests/test_guard.py) builds the URL at runtime; [results](skillevaluator/README.md) |
| E22 | The same evaluator scored `istack-mode` and `ledger` lowest on correctness: neither showed a worked example or listed its scripts. | Medium | Examples and Scripts sections in [`istack-mode`](../skills/istack-mode/SKILL.md) and [`ledger`](../skills/ledger/SKILL.md) |
| E23 | The 19 model-invoked descriptions totalled 10,127 characters, more than Claude Code lists on a 200k-token model, so it shortened them; Codex also ignored `disable-model-invocation` and could fire the 11 user-invoked skills on its own. | Medium | Trimmed descriptions (7,092 characters, routing still 120/120); the listing budget in [`validate.py`](../scripts/validate.py) and [authoring.md](authoring.md); `allow_implicit_invocation: false` in user-invoked skills' `agents/openai.yaml` |
| E24 | The evaluator's static security patterns failed five skills on text that forbids or detects a risky command, which would bury any real new finding in known noise. | Medium | `skillevaluator` job in [ci.yml](../.github/workflows/ci.yml); reviewed per-skill baselines in [evals/skillevaluator](../evals/skillevaluator/README.md) |

## Adding a row

Give the next free ID. Describe the behaviour and the correction in one sentence. Set the strength. Link every file that encodes it. If a change only reinforces an existing row, update its strength or "Encoded in" column instead of adding a row.
