# Journeys of Notes

One file per thing a user does with this product. Each says how a user reaches it, how to drive it with the kit's harness, and what end state proves it works.

## Baseline
An instance started by `.verify/helpers/launch.py` that passes `.verify/helpers/doctor.py`. It starts with no notes. No account is needed.

## Conventions
Every journey is driven over HTTP by `.verify/helpers/drive.py`: one request, then the reply and the store read back with `GET /notes`, then an assertion. Each request has a five-second deadline.

## Proof and skips
A journey is proved by the path a user takes, not by a setter or an endpoint that exists only for tests. Capture the action and the state it left, and check the side effects: files written, rows inserted, messages sent. Mock only where production already stands apart from the other system. A dry-run or test mode is trusted for what it was seen to skip, not for its name.

A journey that cannot be reached is reported as unreachable, with the prerequisite that is missing and the route that was tried. It is never made easier so that it passes.

Nothing more.

## Entry contract
Each journey's file opens with `feature:` (the file's name), `covers:` (the files and folders the journey runs through, by path, comma-separated; empty when it tracks no code) and, once it has been driven, a `checked:` line that only `check_kit.py stamp` writes. Its sections are Sub-features, How to get to it, Driving it and Gotchas, in that order. A stamp says the journey was driven against that code. It is not a verdict.

## Features
- [Add a note](add-note.md): a user saves a note and sees it in the list.
- [Search notes](search-notes.md): a user finds the notes that hold a word.
