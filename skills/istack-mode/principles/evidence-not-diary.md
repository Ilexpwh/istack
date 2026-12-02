# evidence-not-diary

Record what is true now, why decisions were made, what was checked and what to do next. Don't narrate what you did.

## Why
A diary grows without bound and buries the one fact the next agent needs. A checkpoint that answers six questions survives compaction and handoff.

## In practice
- State answers: current state, decisions, verification, dead ends, next actions, open questions.
- Each decision carries a why and a pointer to evidence.
- Keep bulky output in files under `evidence/` and record the path, not the output.
- Keep each record within its size budget; rotate old entries into history.
