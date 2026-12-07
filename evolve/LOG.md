# Evolution log

Newest first. One entry per processed batch of inputs.

## 2026-12-07: a ledger that stays true
- **Input:** the maintainer's report that in multi-repository runs agents forget to update the ledger and answer from memory, with a request to consider hooks and to study how pstack and Addy Osmani handle it; a request to close the verification gaps; and a request to study icm-architect for the workspace skill. Read first-hand: pstack and agent-skills at pinned commits, Addy Osmani's essays on agent files and long-running agents, OpenAI's harness engineering post, Anthropic's context engineering post, icm-architect and its paper, and both hosts' hook references. Three independent design reviews followed, one for each of three planned releases; this entry is the first.
- **Accepted:** the hook finds its store from a nested repository, fits the host's cap, waits for the lock and bounds git (E35); status answers read the ledger, and a sync guard holds a stop once for a pull request the hook saw opened and nobody recorded (E36); the evidence gate reads the record (E27).
- **Narrowed:** [automatic-transcript-memory](../.out-of-scope/automatic-transcript-memory.md): the hook reads its own session's `gh pr create` output and the final reply, and keeps parsed fields only. Review cut the first design: no `drift` command (`doctor` and the handoff show the facts), no rule on commit counts or timestamps (a `doing` row gains commits without changing state), no hook that edits the tracker, no journal of observed events.
- **Reviewed:** an adversarial review of the first implementation ran the code and found the reply rule held the stop on truthful or hedged replies in 52 of 55 tries, that binding a session again erased the guard's memory, that a session with no ledger paid for a git call on every tool event, and that a verdict inside a code block passed the evidence gate. Each became a regression test. A second review of the rewritten rule still drew a hold from 129 of 151 truthful replies written to probe it, and a third, of a version that read only status tables and count lines, from 103 of 108. The reply check was cut.
- **Deferred:** tracker rows that name a repository and branch, with a merge proof, to the workspace release, where the index supplies the names; a diff script for a lowered bar, and verification kits, to the release after it.
- **Rejected:** [comparing the final reply with the tracker by patterns](../.out-of-scope/reply-check-by-pattern.md), after three reviews; a different model as judge (no evidence, and E5 records a rejected silent model switch); a model call inside the Stop hook (cost, and one host only).

## 2026-12-07: home-repo renamed workspace
- **Input:** the maintainer's request to rename the `home-repo` skill to `workspace`.
- **Accepted:** the rename in one change with its callers (the `afk-run` playbook, `istack-setup`, the routing cases, the README and the site); E18 points at the new path. The description leads with the workspace index and keeps "home repo" as the name of the pattern. "Workspace" is a common word, so the lexical routing check now ranks this skill first for a short prompt such as "clean up the workspace"; a new negative case guards the longer form, and no model routes to the skill by description, because it is user-invoked on both hosts.

## 2026-12-05: ambitious
- **Input:** the maintainer's request for a slash skill that drives a big goal by itself, with a long example prompt (kept private; paraphrased in E32) and a post on prompts that "feel a little delusional". Read for it: first-hand write-ups of long autonomous builds (Anthropic, Cursor, OpenAI, Geoffrey Huntley, Steve Yegge, Simon Willison, Felix Rieseberg, METR), pstack, agent-skills and the Cursor team kit at pinned commits, the spec-driven methods (spec-kit, Kiro, BMAD, superpowers, GSD, OpenSpec) and document formats, and both hosts' hook and subagent docs. Two independent reviews of the first design.
- **Accepted:** the `ambitious` skill with a document checker and the `verifier` subagent (E32); enforced edges, parent and child rows, the opt-in keep-going guard and the `- Playbook:` goal line (E33); two hook fixes (E34).
- **Narrowed:** [planning-documents](../.out-of-scope/planning-documents.md), for builds that start from an idea. The first design was cut by a subtract review: no separate brief file, no scaffold script, no gate rows, no research subagent, and three references instead of five, because existing skills already hold those rules.
- **Rejected:** a headless runner that reruns the agent until done (it spends tokens with nobody watching; `/ambitious continue` resumes instead); the per-phase human approvals of spec-driven tools (they stall a hands-off run; recommendations are logged and human-only steps are blocked); a spend meter (the pack cannot count tokens); keep-going on by default (silence must not widen authority, E31).

## 2026-12-04: validated ambition
- **Input:** Addy Osmani's essay "Your Ambition is your Agent's Bottleneck" (2026-12-02), and an outside review of 0.3.0 by Codex that compared the pack with it. Both were read in full; the review's six suggestions were checked against the code, and its four evidence-gate cases were reproduced in a temporary ledger.
- **Accepted:** the evidence gate now reads the evidence record (E27); checks before code and a verify class per criterion (E28); an inventory limit and `ledger metrics` (E29); the `explore` playbook, keep-or-kill criteria with `track --due`, `ledger impossible` and the divide-by-30 ambition pass (E30); silence never widens authority (E31). The analysis is a `techreport` analyse page.
- **Narrowed:** a product-experiment workflow became a playbook composed of existing skills, not a new skill, because nothing it needs is missing from the pack. The structured evidence record the review proposed became enforcement of the existing `templates/evidence.md`.
- **Rejected:** letting agents merge, reorder or replace playbook steps. The verbatim rule is what stops skipped checks, which the essay itself forbids; a step that doesn't apply is already marked done with a reason. The real gap, checks built too late, is fixed in `plan-slices` instead.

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
