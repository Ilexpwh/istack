---
kit: 1
app: <fill: the product's short name, lower-case with dashes>
instances: <fill: one or many>
---
# Verifying <fill: the product's name>

How to start this product, tell whether an instance is worth driving, drive it as a user would, and clean up. An agent reads this cold, in the middle of a task: every command here was run on the day it was written, and each runs from the folder that holds `.verify/`. The journeys are in `features/`.

## Launch
<fill: the exact command that brings the product to a usable state from an empty data folder, migrations and seed data included; the line or prompt that means it is ready; the port and environment it needs; where its scratch state lives, such as `.verify/run/`; the command that stops it>

## Doctor
<fill: one command that changes nothing and says whether this instance is worth driving: it is up, it is the build under test (a version or commit the instance reports, compared with this checkout; where it reports none, say so and tie the instance to the process Launch started), the port is ours, the test account signs in. What a pass prints and what a failure prints, each as it was seen>

## Drive
<fill: the harness for this product, with selectors, commands or routes that exist in this repository; the variables that point it at another target, such as TARGET_URL, and at any local state a check reads>

## Evidence
<fill: what a proof captures here (the action and the state it left, side effects included) and where it goes: one folder per drive under `.verify/evidence/`, named for the journey and the time, failed drives included. Secrets and personal data are redacted before a file is written>

## Cleanup
<fill: how to stop what a drive started, by the session name, process id or port it was started with, never by a program's name; what scratch state to remove. Evidence stays>

## Helpers
<fill: one line per script in `helpers/` with its exact call, such as `.verify/helpers/doctor.sh`; or "None.">

## Checks
| Check | Command | Passes when | Files | Locked |
|---|---|---|---|---|
| smoke | <fill: one command that starts what it needs, fails when the product is broken, and cleans up> | <fill: what it prints or how it exits> | <fill: the paths it guards> | - |
