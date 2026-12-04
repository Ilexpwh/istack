---
name: techreport
description: Write a technical report as one HTML page in one of three modes - analyse a system or problem and propose fixes, survey outside work (tech blogs, GitHub repos, papers) for ideas to cherry-pick, or plan a feature, refactor or design change as a design doc. It opens with the verdict and the decisions needed. Use when the user types /techreport or asks for a technical report, write-up, design doc, RFC, proposal, audit, improvement report, what should we borrow from these repos, or a cherry-pick report. Not for a quick cited answer (research), a system map (systemview) or a status update (report).
disable-model-invocation: true
argument-hint: "[analyse | research | plan] [subject]"
metadata:
  phase: report
---

# Techreport

One HTML report in one mode (analyse, research or plan) that opens with the verdict and the decisions needed, cites every claim, and marks what was measured, inferred or left unverified.

## When to use
- A system, service or problem needs a written diagnosis and a ranked fix plan.
- Outside work (repositories, engineering blogs, papers, other teams' designs) should be compared with ours, to decide what to cherry-pick.
- A feature, refactor or design change needs a design doc that people can decide on before it is built.

**Not for:** one question answered with sources (`../research/SKILL.md`), a map of how a codebase works today (`../systemview/SKILL.md`), status (`../report/SKILL.md`), or a merge verdict on a diff (`../review-change/SKILL.md`).

## Steps
Shared scripts live in `../systemview/scripts/` (Claude Code: `${CLAUDE_SKILL_DIR}/../systemview/scripts/`). Drafts go in `work/` at the workspace root, or the ledger task's `run/evidence/` when one is active.

1. **Pick one mode and the decision.** Choose `analyse`, `research` or `plan`, and write down the question, the decision the report feeds, the reader and the size. Mini fits in about three screens and is the default. Full is for when the user asks, or the change is hard to reverse. A request that spans modes gets one report per mode, linked; research usually comes before a plan. *Done when:* the draft opens with "Mode / Question / Decision / Reader / Size".
2. **Ground it in our system.** Read the code the report is about, and pin the commit. If a current systemview page exists, start from it. Otherwise run `python3 -I ../systemview/scripts/inventory.py <repo>`. *Done when:* the current behaviour the report judges, compares or changes is cited as `path:line`.
3. **Gather evidence for the mode** using `references/modes.md`.
   - **Analyse:** measure before judging, and give each finding a symptom, a cause and a trigger. Use sibling skills as lenses where they fit: `performance`, `security-check`, `diagnose`, `subtract`.
   - **Research:** follow the source order of `../research/SKILL.md` steps 2 to 5. Rate each idea for us on impact, effort, confidence and ring.
   - **Plan:** collect goals, non-goals and constraints. When an estimate is in weeks, run the ambition pass in `references/modes.md`: divide it by 30 and sort what blocks that date into real constraints, inherited steps and missing checks. List at least two options plus doing nothing, then prior art, the design, reversible phases and rollback.

   Independent sources or areas may go to parallel subagents with narrow briefs (`parallel-and-visible`). *Done when:* every claim in your outline has a source, a ref or a tag.
4. **Decide before you write.** Draft the verdict first: the answer in one sentence, the top three changes or picks, and the decisions needed. Each decision gets options, a recommendation, an owner and a date. If you cannot write the verdict, the evidence is not enough yet, so return to step 3. *Done when:* the verdict fits in 250 words.
5. **Write the page.** Run `python3 -I ../systemview/scripts/new_report.py --kind <mode> --sections assets/<mode>.html --title "<claim>" --out work/techreport-<YYYY-MM-DD>-<slug>.html --repo <repo>`. Fill it following `references/writing.md` and draw diagrams per `../show-the-work/references/diagrams.md`. Every number carries its unit, window and source. Every table row ends in an action or a verdict. *Done when:* no placeholder is left.
6. **Cut.** Run the cut list in `references/writing.md` over each section. Remove repeated data, filler and anything no decision needs. Keep a mini report under about 1,500 words and a full one under 4,000, tables aside; split anything longer. *Done when:* the report is within budget and every paragraph supports a decision.
7. **Check it and test it on a reader.** Run `python3 -I ../systemview/scripts/check_report.py <page> --repo <repo>` until it passes, then open the page in a browser if you have one. Write five questions the decision-maker would ask, have a fresh subagent answer them from the page alone, and fill the gaps. *Done when:* the check passes, the diagrams render and the page answers all five questions.
8. **Deliver and feed forward.**
   - If the host can publish a private page (for example Claude Code's Artifact tool), publish it there, following the host's design rules for look.
   - With an active ledger, record each decision the user makes: `python3 -I "$LEDGER" --root <workspace> decide --task <task> --decision '<choice>' --why '<one line>' --evidence <page>`. `$LEDGER` is `../ledger/scripts/ledger.py`.
   - An approved plan becomes a charter and slices (`../charter/SKILL.md`, `../plan-slices/SKILL.md`). The report records the decision; the ledger tracks the work.

   *Done when:* the reply carries the link or path, and each decision is recorded or the reply says no outcome depends on it.

## Red flags
| If you're thinking | Do this instead |
|---|---|
| "I'll build up the background, then reveal the recommendation." | Verdict first. Many readers stop after the first screen. |
| "The decisions can go at the end." | Put the asks in the verdict too, each with a recommendation and an owner. |
| "This headline number tells the story." | Check its window, unit and source, and what else it could be measuring. One burst is not a trend. |
| "Every idea in the survey is interesting." | Each candidate needs a "for us" line and a ring. Ideas that don't fit go under "Not taking". |
| "One option is obviously right." | Show doing nothing and at least one real alternative, with why not. |
| "The project's blog says it scales to ten times that." | Mark it `unverified` (self-reported) unless you read the code or ran it. |
| "More detail shows rigour." | Cut to what the decision needs. Mini is the default. |
| "I can see the fix; I'll make it while I'm here." | A report changes nothing (`autonomy-by-stakes`). Propose it; build it only when asked. |
| "The design doc will track the work." | The ledger tracks the work. The report records why. |

## Verify
- [ ] The report has one mode, and the verdict comes first: the answer, the top changes and each decision with a recommendation and an owner.
- [ ] `check_report.py --repo` passes, and the diagrams render.
- [ ] Every number has a unit, a window and a source. Every claim has a ref, a link or a tag.
- [ ] **Analyse:** each finding has evidence, and each change has a measurable "Done when".
- [ ] **Research:** each candidate has a source permalink, a "for us" line, impact, effort, confidence and a ring.
- [ ] **Plan:** there are non-goals, doing nothing plus an alternative, phases with "Done when", and a rollback.
- [ ] The reader test ran, the report is within its word budget, and it holds no secrets, hosts or absolute local paths.

## Reply
```
**Report:** <path or link>: <mode>, <subject> at <sha>
**Verdict:** <one sentence>
**Decisions needed:** D1 <ask> (recommend <option>); D2 ...
**Confidence:** high | medium | low, because <reason>; <n> unverified claims under Limits
**Check:** check_report PASS; reader test <n>/5
**Ledger:** <decisions recorded> | no active outcome
```

## Credits
Several ideas come from pstack's `technical-writing` by Lauren Tan (MIT): one document per mode (from Diátaxis), headings that carry the point, the specific example over the vague one, and counts that hold at the commit. Marking inferences follows pstack's `why`, and checking what a number measures follows its `explain-the-number`. The verdict-first order follows Barbara Minto's pyramid principle. Goals, non-goals, alternatives and mini docs follow Malte Ubl's "Design Docs at Google". Prior art, unresolved questions, rollout and rollback follow the Rust RFC and Kubernetes KEP templates. Rings follow the Thoughtworks Technology Radar, confidence follows RICE, and "where we got lucky" follows the Google SRE postmortem. The reader test follows Anthropic's `doc-coauthoring`. The ambition pass (divide the estimate by 30, then sort what blocks it into real, inherited and missing checks) comes from Addy Osmani's essay "Your Ambition is your Agent's Bottleneck".
