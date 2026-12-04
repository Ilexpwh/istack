# Roadmap: <project>

Milestones in build order. This file holds intent: outcomes, exit checks and what to cut. Status lives in the ledger tracker, never here.

## Order and why
<Which risk each milestone retires, riskiest first, in three to five lines.>

## M0: Checks and walking skeleton
Outcome: <the thinnest path a user can take end to end on the real target, plus one check per AC>
Covers: none
Exit checks:
- X-0.1: `<smoke command>` passes three times in a row on <target>
- X-0.2: every AC check exists and fails for the right reason: `<check command>`
- X-0.3: `<path to check_docs.py> <docs folder> --stage plan` passes
Appetite: <days>. Due: <YYYY-MM-DD>
Cut first: <what to drop if the appetite runs short>

## M1: <one closed loop of the hardest capability>
Outcome: <what a user can see working>
Covers: R-001
Exit checks:
- X-1.1: `<exit command>` gives <threshold> on <the target>
Appetite: <its days>. Due: <its YYYY-MM-DD>
Cut first: <requirement or polish to drop first>

## M2: <the next outcome>
Outcome: <what a user can see working next>
Covers: R-002
Exit checks:
- X-2.1: `<its exit command>` gives <its threshold>
Appetite: <M2 days>. Due: <M2 YYYY-MM-DD>
Cut first: <what M2 drops first>
