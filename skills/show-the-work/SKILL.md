---
name: show-the-work
description: Explain a PR, branch, finished agent run or system to someone who will not read the code, covering what it does and why, a mermaid diagram of how it flows, what behaviour changed, the risks and how it was verified, with links to the files. Use when asked to "show me the work", "tell me what it does and why", "explain this PR", "what does this PR do", "walk me through it", "what did you change", "draw the logic flow", "draw a diagram", "system overview" or "how does this work". Not for a verdict on whether the change is right (review-change).
metadata:
  phase: review
---

# Show the work

A plain-language account of a change or a system that a person can act on without opening the code.

## When to use
- Someone asks what a PR, branch or finished run does, and why.
- A delegated run ends and the human needs to see the work before trusting it.
- Someone asks for the logic flow or an overview of a system or area.

**Not for:** judging whether the change is right (`review-change`) or hunting vulnerabilities (`security-check`). If you spot a likely bug while explaining, list it under Questions and recommend a review.

## Steps
1. **Name the subject and the reader.** Decide what you are explaining (a PR, a branch, a run, a system) and at which commit. Assume the reader knows the product, not the code. *Done when:* you can write "Explaining <subject> at <short sha> for <reader>".
2. **Collect facts, not impressions.** For a PR: `gh pr view <n> --json title,body,url,headRefOid,baseRefName,additions,deletions,files,commits,closingIssuesReferences`, `gh pr diff <n>` and `gh pr checks <n>`. For a branch: `git log --oneline <base>..HEAD` and `git diff --stat <base>...HEAD`. For a run: the ledger's `SUMMARY.md`, tracker and evidence files. For a system: entry points, routes, jobs, queues and config, found with `rg`. *Done when:* every claim you plan to make has a source in what you collected.
3. **Sort core from mechanical.** Core files change behaviour. Mechanical files are generated code, lockfiles, renames, moves, formatting, import churn, snapshots and version bumps. *Done when:* each changed file is labelled, and mechanical files fit in one line with their count.
4. **Find the why in the record.** Read the linked issue, PR body, commit messages, review threads and ledger decisions, and cite them. Mark your own reading as *(inferred)*. Say plainly what the record doesn't answer. *Done when:* the why cites a source or says "no recorded reason".
5. **Describe behaviour, not lines.** For each core file, write a short plain-language pseudocode summary of what it now does: at most six lines, no syntax the reader has to parse. Build a before and after table for every change a user, caller or operator would notice. *Done when:* the reader can say what is different, and for whom.
6. **Draw the flow when it spans components.** When the change touches two or more components, a request crosses a process or network boundary, or the reader asked for a diagram, draw it in mermaid using `references/diagrams.md`. Name nodes as the code names them, mark changed nodes, and keep one question per diagram with at most 15 nodes. *Done when:* every node and edge maps to a file or external system from step 2.
7. **State risks and verification as facts.** Risks: what could break, how many places call the changed code (`rg -l <symbol> | wc -l`), migrations, flags and how to roll back. Verification: what ran, where, with what result and evidence path. Write "not verified" where nothing ran (`seen-working`). *Done when:* every behaviour change has a verification line or a "not verified" mark.
8. **Deliver it.** Reply in the profile's reply language with the shape below. With an active ledger, also save it as `run/evidence/show-<id>.md`. Link files as PR file links or repo-relative `path:line`. *Done when:* the reply is sent and every file mention is a link.

## Red flags
| If you're thinking | Do this instead |
|---|---|
| "I'll paste the diff, they can read it." | They asked not to read code. Describe behaviour and link the files. |
| "The why is obvious from the code." | Code shows what. Cite the issue, PR or decision, and mark guesses *(inferred)*. |
| "One big diagram of everything looks thorough." | One question per diagram, at most 15 nodes, changed parts marked. |
| "Tests exist, so I'll call it verified." | Say what ran and where. Unit tests are not the target seen working (`seen-working`). |
| "This part looks buggy, I'll list it as a finding." | Put it under Questions. Findings come from `review-change`. |
| "I'll describe every file." | Core files get summaries; mechanical files get one line together. |
| "The PR title says what it does." | Read the diff. Titles and bodies drift from the code; describe what the code does. |

## Verify
- [ ] Every claim traces to a file, commit, PR, issue or evidence file.
- [ ] Inferences are marked *(inferred)*.
- [ ] A diagram is present when two or more components are involved, and each of its nodes maps to a real file or system.
- [ ] The before and after table covers each behaviour change.
- [ ] Verification says what ran and where, or "not verified".
- [ ] No pasted diff hunks longer than a few lines.

## Reply
```
<Subject> in one line: <what it does, for whom>

Why: <1-3 lines, each with a source link; (inferred) where it is your reading>

How it flows: <mermaid block; omit for a one-component change>

| Before | After | Who notices |
|---|---|---|

Core files:
- <path:line link>: <pseudocode summary, up to 6 lines>
Mechanical: <n> files (<kinds>)

Risks: <bullets with blast radius and rollback>

| Check | Where | Result | Evidence |
|---|---|---|---|

Questions: <for the author, or "none">
```

## Credits
Splitting core from mechanical files and summarising verbose code as pseudocode come from Cursor team kit's `pr-review-canvas`. Explaining for a reader new to the area follows pstack's `how`; answering why from the record, marking inferences and naming what the record doesn't answer follow pstack's `why`, both by Lauren Tan.
