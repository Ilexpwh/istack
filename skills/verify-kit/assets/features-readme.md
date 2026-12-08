# Journeys of <fill: the product's name>

One file per thing a user does with this product. Each says how a user reaches it, how to drive it with the kit's harness, and what end state proves it works.

## Baseline
<fill: what holds before any journey starts: a launched instance that passes Doctor, the seed data, the test account by the names of its variables>

## Conventions
<fill: how every journey is driven here: one action, then a fresh snapshot, then an assertion; elements chosen by role or label; every wait with a deadline>

## Proof and skips
A journey is proved by the path a user takes, not by a setter or an endpoint that exists only for tests. Capture the action and the state it left, and check the side effects: files written, rows inserted, messages sent. Mock only where production already stands apart from the other system. A dry-run or test mode is trusted for what it was seen to skip, not for its name.

A journey that cannot be reached is reported as unreachable, with the prerequisite that is missing and the route that was tried. It is never made easier so that it passes.

<fill: anything this product adds to those rules, or "Nothing more.">

## Entry contract
Each journey's file opens with `feature:` (the file's name), `covers:` (the files and folders the journey runs through, by path, comma-separated; empty when it tracks no code) and, once it has been driven, a `checked:` line that only `check_kit.py stamp` writes. Its sections are Sub-features, How to get to it, Driving it and Gotchas, in that order. A stamp says the journey was driven against that code. It is not a verdict.

## Features
<fill: one line per journey: a markdown link to its file, and a few words on what the user does>
