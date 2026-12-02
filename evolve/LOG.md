# Evolution log

Newest first. One entry per processed batch of inputs.

## 2026-12-02: fixes from the SkillEvaluator run
- **Input:** the seven findings deferred from the SkillEvaluator run below.
- **Accepted:** all seven, as evidence rows E21–E24: no symlinks in the tree, runtime-built test credentials, example addresses, Codex manifest fields and implicit-invocation policy, Examples and Scripts sections, trimmed descriptions under a validator budget, and a SkillEvaluator Tier 1 job in CI with reviewed per-skill baselines. Re-measured results are in [docs/skillevaluator](../docs/skillevaluator/README.md#after-the-fixes).

## 2026-12-02: NVIDIA SkillEvaluator run
- **Input:** NVIDIA SkillEvaluator 1.4.0 (Tier 1 static checks, harness check, Tier 2 description similarity) on istack 0.2.0 and six other engineering packs, 236 skills in all.
- **Accepted:** the results in [docs/skillevaluator/](../docs/skillevaluator/README.md), a "Checked, not claimed" section and a "Your part" walkthrough in the README, and a project page in `docs/index.html`. No rule or behaviour changed, so the evidence register is untouched.
- **Deferred:** the seven fixes listed under "What we're fixing next" in the results. Each lands with its own evidence row.

## 2026-12-02: rename to istack (0.2.0)
- **Input:** maintainer request to rename the pack, its entry and setup skills, the profile folder and the environment switches.
- **Accepted:** the rename across code, docs, evals and manifests. No rule or behaviour changed, so the evidence register is untouched.

## 2026-12-02: maintainer workflow
- **Input:** request to document how the pack is built and to support feeding future sessions and ideas into it.
- **Accepted:** `docs/philosophy.md`, `docs/evidence.md` (register E1–E20), `docs/evolving.md`, the `evolve-stack` maintainer skill with a redacting session miner, and this log.

## 2026-12-01: 0.1.0 from the first study
- **Inputs:** several weeks of the maintainer's Claude Code and Codex sessions (about 200 prompts, one multi-day run), the hand-kept run ledger and handoff packages, four public skill packs, Cloudflare's security-audit skill, and articles from OpenAI, Anthropic, Cursor and AI Hero.
- **Accepted:** observations E1–E20 in [docs/evidence.md](../docs/evidence.md), encoded as the 0.1.0 principles, playbooks, skills, ledger run mode and guard hook.
- **Rejected:** long planning documents and automatic transcript memory (see [.out-of-scope/](../.out-of-scope/)).
