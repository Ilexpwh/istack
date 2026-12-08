# Failing the check when a journey is stale

**Decided:** 2026-12-08. **Reason:** `check_kit.py check` reads a kit's format and exits 0 while journeys are stale. Making staleness a failure, so that CI turns red until every journey is stamped again, was considered and left out.

**A red build teaches stamping in bulk.** A stamp says someone drove the journey against that code. If a merge is blocked until the stamps are fresh, the cheapest way through is to stamp without driving, and the one fact a stamp carries is gone. The script cannot prove a drive happened; it can only make skipping one a deliberate act (the evidence file must be newer than the covered code).

**Stale can only add work.** `stale` lists what must be driven again, and an audit also drives the three oldest stamps. A journey it calls fresh is not disproved, and nothing treats that as proof: a verdict on a change still comes from `prove-it-live` or the verifier, on the target.

**What would reopen this.** A way to tie a stamp to a drive that a script can check, such as evidence produced and signed by the harness itself; or a team that asks for the gate knowing what it trades away, which would then be a switch in the kit and off by default.
