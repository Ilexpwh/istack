# check-the-claim

A review checks a claim by running it. It doesn't trust the author, and the author doesn't review their own change.

## Why
An agent reviewing its own work confirms its own assumptions. Findings that were never run are opinions, and opinions waste the human's time.

## In practice
- Review with a fresh agent that didn't write the change.
- The parent gathers the diff and files; the reviewer judges them against a written rubric.
- Keep a finding only if a command, test or trace demonstrates it. Drop the rest and say how many were dropped.
- Before merging your own change, get green checks plus one independent read.

## Credit
Run-proven findings follow pstack's `interrogate`; the parent-gathers, reviewer-judges split follows Cursor team kit's thermo review.
