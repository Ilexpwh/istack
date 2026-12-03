# Writing a technical report

The reader is a busy engineer or lead who will decide something from this page. They should get the answer from the first screen, and be able to check any claim in one click.

## Shape
- **One mode per page.** Analysis, research and plan answer different questions. A request that spans two gets two linked pages.
- **Answer first.** The verdict says the answer, then the supporting points grouped under it, then the asks. Detail follows in the order a sceptical reader would check it.
- **Headings carry the point.** "Two causes, one dominant", not "Analysis". A reader who reads only the headings should get the argument.
- **Tables end in an action.** The first column is the subject. The last is the change, verdict or owner. Don't show the same numbers as a chart and as a table.

## Claims
- **Be specific.** "Renaming a column fails the nightly export", not "schema changes can cause issues".
- **Numbers carry their unit, window and source.** Example: "p95 2.4 s over 7 days to 2026-12-01 (dashboard link)". Ask what limits the number, and what else it could be measuring.
- **Tag doubtful claims.** `verified` means you read it in code or ran it, and you cite the ref or the output. `inferred` means you reasoned it, and you say from what. `unverified` means a source or a person says so, and you say what would check it. A project's own benchmark is `unverified` until you run it.
- **Cite precisely.** Code is cited as `path:line` at the pinned commit. Outside code is a permalink to a commit, not to a branch. Pages get a deep link with an anchor, a publisher and a date.
- **Say what the record doesn't answer.** "No commit or issue explains why the retry limit is 3" is a finding, not a gap to paper over.

## Sentences
- One idea per sentence. Split a sentence over about 25 words.
- Name the actor: "the worker retries", not "retries are performed".
- Give each thing one name and keep it. Define a term the first time it appears, or in a glossary.
- Make every "this" and "it" point at one thing.
- Address the reader as "you" when telling them to do something. Put the condition before the instruction.

## Cut list
Delete on sight:
- Throat-clearing: "It's worth noting that", "In this report we will".
- Vague attribution: "experts agree", "it is widely known".
- Stacked hedges: one "likely" per claim, at most. Use a tag instead of a hedge.
- Empty intensifiers and sales words: very, extremely, robust, seamless, powerful, best-in-class.
- Generic conclusions: "In summary, performance matters".
- Code restated as prose. Say what the code does and why, and link it.
- Repeated data: the same numbers in a chart, a table and the text.
- Background the decision does not need.

## Length
Mini: under about 1,500 words plus tables, fitting in roughly three screens. Full: under about 4,000. Longer than that becomes two reports, or an appendix in `<details>`.
