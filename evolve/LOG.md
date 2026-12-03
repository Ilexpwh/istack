# Evolution log

Newest first. One entry per processed batch of inputs.

## 2026-12-03: systemview and techreport
- **Input:** the maintainer asked for two skills, with twelve of their own past reports (six system maps; six analysis, research and plan reports) as examples, plus pstack's `technical-writing` and a survey of outside references. The reports are private; only their structure was used, paraphrased.
- **Accepted:** `systemview` (E25) and `techreport` (E26), both user-invoked because they start long runs and only 371 characters of the model-invoked listing budget are left. One shared shell, scaffold and checker in `skills/systemview/`; techreport calls them, as skills call the ledger. `show-the-work`, `research` and the research playbook hand over to them. `.out-of-scope/planning-documents.md` is narrowed: a plan for people to decide on is in scope, but it never becomes the run's tracker.
- **Fixed after CI:** SkillEvaluator failed `systemview` on three scanner hits: the local-path detector's own regex, a docstring naming dotenv files, and a `{{env ...}}` placeholder its parser could not resolve. All three were reworded rather than baselined (E24 rule: fix the skill first).
- **Rejected:** hand-placed SVG as the default diagram (slow, fixed coordinates, scrolls sideways on phones; mermaid plus an HTML layer stack instead); web fonts (self-contained pages, no third-party requests); numeric RICE scores (labels for impact, effort and confidence carry the decision); live status inside a system map (stale within days; that is `report`).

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
