---
kit: 1
app: notes
instances: many
---
# Verifying Notes

How to start this product, tell whether an instance is worth driving, drive it as a user would, and clean up. An agent reads this cold, in the middle of a task: every command here was run on the day it was written. The journeys are in `features/`. Run every command from the repository's root.

## Launch
`.verify/helpers/launch.py` starts `python3 -m notes serve` on an empty data folder under `.verify/run/` and waits for the line `listening on <port>`. It prints `launched pid <pid> at <url>` and records both in `.verify/run/`. The port is `$NOTES_PORT`, or one the system picks when that is unset, so two instances can run side by side from two checkouts. Stop it with Cleanup.

## Doctor
`.verify/helpers/doctor.py` changes nothing. It asks `GET /health` of `$TARGET_URL`, or of the instance Launch recorded, and compares the version it answers with the one in `notes/__init__.py`. A pass prints `ok notes <version> at <url>` and exits 0. A failure prints `not ok: <reason>` and exits 1.

## Drive
`.verify/helpers/drive.py <journey>` drives one journey over HTTP against `$TARGET_URL`, or against the instance Launch recorded: one request, then the reply and the note store read back, then an assertion. Journeys: `add-note` and `search-notes`. With `--wrong` it expects something the product does not do, so it must fail: use that once to see that a pass means something.

## Evidence
Each drive writes one folder, `.verify/evidence/<journey>-<time>/`: `transcript.txt` holds every request and reply, and `store.json` the notes as `GET /notes` listed them afterwards. A proof needs both: the reply to the action, and the state it left. Nothing here needs a credential.

## Cleanup
`.verify/helpers/stop.py` stops the one process Launch recorded, by its process id, and removes `.verify/run/` with its data folder. Evidence stays.

## Helpers
- `helpers/launch.py`: start an instance on an empty data folder.
- `helpers/doctor.py`: is this instance worth driving?
- `helpers/drive.py <journey> [--wrong]`: drive one journey and write its evidence.
- `helpers/stop.py`: stop the instance Launch started.
- `helpers/smoke.py [--wrong]`: the smoke check. It starts an instance unless one is recorded, drives a save and a list, and stops what it started.

## Checks
| Check | Command | Passes when | Files | Locked |
|---|---|---|---|---|
| smoke | `.verify/helpers/smoke.py` | it prints `passed smoke` and exits 0 | notes/ | - |
