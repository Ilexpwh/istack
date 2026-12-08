# Auditing a kit

An audit keeps the map true as the product changes. Its unit is the journey: read each stale one from source, drive each listed one live, and ship at most one commit of corrections that were driven.

## What may change
Only the kit: `.verify/`, the `Verification kit:` line and the pointer skill. If the product no longer does what the map says, that is either drift in the map or a regression in the product. Product code is never edited in an audit.

## The reader's brief
One reader per stale journey, read-only. Give it the journey's file and the changed files `stale` named. Ask for exactly this back:

```
JOURNEY: <name>
HOW IT WORKS NOW: <three lines, from source>
ENTRY POINTS: <path:line, one per way in>
LIKELY DRIFT: <what the journey's file says that the source no longer does, with path:line; or none>
RECIPE: <one way to drive it live, in the kit's own terms>
```

Check a claim of drift at its `path:line` before you act on it. Do not prove again what a reader called clean.

## Three things that hold through every drive
1. **Health before driving.** Doctor before the first drive, and again after anything surprising. Where Doctor cannot see the fault (a stuck screen on a healthy process), go back to a known state or launch again.
2. **Evidence outlives cleanup.** After each cleanup, look at the evidence at its path. Do not assume it.
3. **Nothing outlives its drive.** What a drive started is stopped when the drive ends, whether it passed, failed or hung. On an instance others share, clean up what you added, not the instance.

A Doctor failure caused by a stale kit is drift: fix the kit and try once more before replying `blocked`.

## Triage

| Class | How you can tell | What to do |
|---|---|---|
| Map drift | The product does what a user expects; the journey's file describes another route, label or step. | Correct the journey's file, drive it again, stamp. |
| Harness gap | The journey is right and the helper cannot drive it: a selector that moved, a wait with no deadline. | Fix the helper, see it fail once, drive again, stamp. |
| Covers gap | The journey went stale for a file it never runs through, or stayed fresh while its code changed. | Correct `covers:` to the folders the journey enters, drive again, stamp. |
| Product regression | The journey is right, the helper is right, and the product no longer does it. | Report it with the evidence. In run mode record a tracker row. Leave the journey unstamped and its recipe as it was. |

A journey that cannot be reached is `unreachable` only with the prerequisite that is missing (an account, an entitlement, an operating system, a state outside the product) and the route that was tried. If the map does not name that prerequisite, that is map drift.

## Outcomes
- `clean`: every listed journey was read and driven, and nothing needed changing. No commit.
- `changed`: one commit holds the corrections, each of them driven. Its diff touches only the kit.
- `blocked`: the audit could not finish, or a correction could not be driven. Say exactly what stopped it.
