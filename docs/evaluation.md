# Evaluation

Four layers, cheapest first. All but the behaviour eval run in CI.

| Layer | Command | What it proves |
| --- | --- | --- |
| Structure | `python3 scripts/validate.py` | Every skill has the template's sections, ≤150 lines, valid frontmatter and Codex metadata; links resolve; manifests are current; every hook command runs for both hosts; no secret-shaped strings (and, locally, no private terms). |
| Routing | `python3 evals/routing/run.py` | From descriptions alone, ≥95% of positive prompts rank their skill first, ≥90% of negative prompts don't, and no two descriptions are too similar. A TF-IDF proxy, not a model. |
| Behaviour | `evals/behaviour/` (manual) | A real model, in a headless session, follows a skill on a fixture repository. See [evals/behaviour/README.md](../evals/behaviour/README.md). |
| External | NVIDIA SkillEvaluator Tier 1 (CI) | Static quality, schema, security, PII and harness-loading checks on every skill from an independent open-source tool. Reviewed false positives sit in per-skill [baselines](../evals/skillevaluator/README.md); anything new fails the job. Results and the comparison with six other packs: [skillevaluator/README.md](skillevaluator/README.md). |

Every skill ships at least three prompts that should route to it and two close-sounding prompts that shouldn't, in `evals/routing/cases/<skill>.jsonl`.

## Ledger engine: deterministic coverage

The automated suite checks observable mechanics: task and host isolation, revision conflicts, goal drift, explicit repair, evidence requirements, bounded reads, ignored files, hook output contracts, one-shot Stop behavior, the keep-going guard's cap and no-progress exit, enforced edges and parent rows, stale-lock recovery, generated manifests and install/uninstall preservation.

The file-only recovery fixture starts with a goal and checkpoint, runs a PreCompact event, then binds another host/session and runs SessionStart. It checks that the objective, constraints, unresolved verification, failed approach and next step survive without a transcript. This is a protocol test, not an LLM performance evaluation.

## Kit checker: deterministic and live coverage

`tests/test_verify_kit.py` holds the verification kit's checker to its format reference: one case per rule of the format, each state `stale` can report, and the one command that writes, down to the bytes it leaves alone. Each finding of the adversarial reviews is kept as a test. One test is live: it starts the fixture notes service from `evals/behaviour/fixtures/`, drives it through the hand-built kit there, stamps, changes covered code, and breaks the build to see the smoke check fail. That test proves the checker and one kit against a product that really runs. It says nothing about whether a model follows the skill; no model run of `/verify-kit` has been graded yet.

## Manual or model-driven comparison

For an accuracy claim, use matched repository snapshots and tasks with objective tests. Evaluate at least these arms:

1. Full available history, without Context Ledger.
2. Fresh session with only the task, code and normal host compaction.
3. Fresh session with Context Ledger's goal, checkpoint and retrieval tools.

At a common point, freeze the repository and preserve the agent-generated checkpoint. Restart independently for each arm. Include changed-goal and changed-worktree cases; a correct recovery must identify stale assumptions rather than blindly continue them. Use multiple tasks and repeats; report model, host versions, input/output tokens, tool calls, compactions, wall time, acceptance-test results and human corrections.

Do not score only whether the handoff mentions the right words. Score the subsequent code behavior, constraints preserved and evidence supporting completion. Include unsaved-information failures and noisy/irrelevant documentation.

## What has not been established

No benchmark gain, dollar saving, token-reduction percentage or general equivalence to full context is claimed. The repository includes mechanics tests and native packaging checks. Any future model-driven evaluation should publish its task fixtures, conditions and results separately.
