---
name: verify-<fill: app>
description: Drive <fill: the product's name> as a user would and capture evidence that a change works. Use when a change to <fill: the product's name> has to be seen working in a running instance, or when asked to verify, prove or smoke-check it.
---
# Verify <fill: the product's name>

The kit is `.verify/README.md` at this repository's root. Read it and follow it: run its Doctor before any drive, open the journey's own file under `.verify/features/`, and run its Cleanup afterwards. Evidence goes under `.verify/evidence/`.

A `checked:` stamp on a journey says it was driven against that code. It is not a verdict on your change: drive the journey your change touches.
