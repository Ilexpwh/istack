---
name: verify-kit
description: Build a repository's verification kit, or audit one. The kit is a committed folder that records how to start, health-check, operate and clean up the product, a map of user journeys, and the named checks. Use when the user types /verify-kit or /verify-kit audit, asks for a verification kit, wants that recipe written down once so agents stop rediscovering it, or says the kit or its journey map has drifted. Not for one harness for one check (build-harness), a verdict on a released change (prove-it-live) or a codebase map for people (systemview).
disable-model-invocation: true
argument-hint: "[audit [all]]"
metadata:
  phase: verify
---

# Verify kit

A committed folder, `.verify/`, that tells the next agent how to start this product, whether an instance is worth driving, how to drive each user journey and how to clean up, with a script that says which journeys the code has moved under.

## When to use
- `/verify-kit`: agents keep working out from scratch how to run and operate this product.
- `/verify-kit audit`: a kit exists and the product has changed, or `stale` lists journeys. `/verify-kit audit all` drives every journey.

**Not for:** one harness for one check (`../build-harness/SKILL.md`), a verdict on a released change (`../prove-it-live/SKILL.md`), or a map of the code for people (`../systemview/SKILL.md`). A library whose tests are its only user surface needs no kit: reply `not needed`.

`KIT` below stands for `python3 -I scripts/check_kit.py` from this folder (Claude Code: `python3 -I "${CLAUDE_SKILL_DIR}/scripts/check_kit.py"`). Write the command out each time: it is shorthand here, not a shell variable. Its first argument after the command is the folder that holds `.verify/`. The format and every rule it checks are in `references/contract.md`.

## Steps

### Create
1. **Locate or stop.** Look for a kit: `.verify/`, a `Verification kit:` line in `AGENTS.md`, a `verify-*` skill under `.claude/skills/` or `.cursor/skills/`. If one exists, run the audit instead. Name what a user touches (a web UI, a CLI or TUI, a desktop app, an HTTP API) from routes, commands and docs; with several, take the main one and list the rest. A command that only starts the product is how it runs, not a surface of its own. *Done when:* you said "new kit for <surface>", or replied `not needed` and stopped.
2. **Interview the repository, not the user.** Answer `references/interview.md` from the code, its docs, its CI and by running things: how it starts, what it needs, how an agent can drive it, what can be captured, whether two instances can run side by side. Ask the user only what cannot be observed. The answers go into the kit in step 4; they are not a file of their own. *Done when:* every answer cites a file or a command's output.
3. **Prove the base.** Start the product from an empty data folder with the command you found. Write Doctor: one command that changes nothing and says whether this instance is worth driving (it is up, it is the build under test, the port is ours). Run it twice: against the running instance, and after stopping it. If the product does not build or start, fix that with `../diagnose/SKILL.md` or reply `blocked` with the exact failure. *Done when:* Doctor passed while the product ran and failed once it was stopped. Keep both outputs for the reply.
4. **Write the kit.** Copy `assets/kit-readme.md` to `.verify/README.md`, `assets/features-readme.md` to `.verify/features/README.md` and `assets/gitignore` to `.verify/.gitignore`. Replace every `<fill: ...>` marker with what steps 2 and 3 found, except the Features marker in the index, which step 5 replaces. Write each command so that it runs from the folder that holds `.verify/`. Put what you ran more than once in `.verify/helpers/` as an executable script, and name it under Helpers with its call; a helper that has to drive a terminal or a browser is built with `../build-harness/SKILL.md`. Give Checks a `smoke` row: one command that starts what it needs, fails when the product is broken, and cleans up after itself. *Done when:* `KIT check <repo>` has findings only about journeys (none mapped, the Features marker) and the pointer line.
5. **Map and drive three to five journeys.** Take the ones a user would name first. For each, copy `assets/feature.md` to `.verify/features/<name>.md`, fill it from the user's point of view, set `covers:` to the code that is this journey's own (`references/contract.md` says what to leave out), and link it under Features in the index. Drive it by the kit's own words; each drive writes a folder of its own under `.verify/evidence/`. See it fail once before you trust a pass, with a wrong expectation (give the harness a switch for one) or the broken state, and keep that evidence too. Then `KIT stamp <repo> <name> --evidence <a file the passing drive wrote>`: the covered code must be committed, the journey's own file need not be yet. See the smoke check fail once as well. A journey the seed data cannot reach stays failing and unstamped, with the reason under Gotchas; `check` goes on naming it as `never driven and stamped`, which is true. *Done when:* each journey failed once, and then either passed and carries a stamp, or stays failing with its reason written down.
6. **Prove cleanup.** Run the kit's Cleanup. Show that nothing you started still runs, with whichever of `pgrep -fl`, `lsof -i :<port>` and `tmux ls` fits what you started, and that the evidence is still where the kit says. *Done when:* both are in the reply.
7. **Wire and check.** Add one line to the `AGENTS.md` beside `.verify/`, and to a `CLAUDE.md` there too, except when one of its lines is `@AGENTS.md`: `- Verification kit: .verify/README.md. Run its Doctor before you drive the product.` That line is what leads Codex and other hosts to the kit. For Claude Code, also copy `assets/pointer-SKILL.md` to `.claude/skills/verify-<app>/SKILL.md` in that folder and fill it. Run every command the README names once more, as written. Commit the kit, the pointer line and the pointer skill together on a branch; push only if the user asks or the run's tier allows it. Then run `KIT check <repo>` and `KIT stale <repo>`. Last, give a fresh subagent the pointer line and one journey's name, nothing else: it drives the journey and returns evidence. Fix in the kit whatever made it guess. *Done when:* after the commit `check` finds nothing but `never driven and stamped` for a journey step 5 left failing, `stale` calls every stamped journey fresh, and the fresh agent's evidence exists.

### Audit
Edit only the kit: `.verify/`, the pointer line and the pointer skill. An audit never edits product code.
1. **Check and list.** Run `KIT check <repo>` and fix what it finds, then `KIT stale <repo>`. Drive what it prints after "Drive in an audit": every journey that is not fresh, and the three oldest stamps. With `all`, drive every journey. Read recent commits for a user-facing surface the map lacks; one counts only with a source path. *Done when:* the list is written with each journey's state.
2. **Read what moved.** For each stale journey, one read-only reader, in parallel where the host allows, explains from source how it works now and returns its entry points, likely drift with `path:line`, and one recipe. Readers never drive and never edit. *Done when:* each stale journey has that return.
3. **Drive.** One agent drives, the way Launch says; with `instances: one`, one journey at a time. Run Doctor before the first drive and after anything surprising. After each cleanup, check the evidence is still at its path. Nothing a drive started outlives it. *Done when:* every listed journey has a result (passed, failed, or unreachable with the missing prerequisite) and an evidence path.
4. **Triage each failure** with `references/audit.md`: map drift, harness gap, covers gap, or product regression. Fix the first three in the kit and drive again. Report a regression, and in run mode record it as a tracker row; never edit the map to hide it. *Done when:* every failure has one class and its action.
5. **Stamp and commit.** Stamp each journey that passed, one at a time, with its own evidence. Reply `clean` (nothing to change, no commit), `changed` (one commit of corrections that were driven) or `blocked` (what stopped it, exactly). *Done when:* `git diff --stat` shows only kit paths, and `stale` lists only what the reply reports.

## Red flags
| If you're thinking | Do this instead |
|---|---|
| "Nothing is stale, so it works." | Not stale means not disproved. Drive the journey your change touches. A stamp is no verdict. |
| "Stamp them all to clear the list." | One journey per stamp, after its own drive, with its own evidence. |
| "The recipe fails; I'll rewrite it to match the product." | Triage first. A product regression is reported, not written into the map. |
| "`covers: src/` is safest." | Then every commit makes it stale and the list means nothing. Name the folders the journey enters. |
| "I'll touch the evidence file so `stamp` takes it." | That fakes a drive. Drive it again; the kit makes that one command. |
| "It won't start; I'll write the kit from the README." | A kit that was never run is a draft. Fix the base or reply `blocked`. |
| "The seed data lacks what the journey needs; I'll shorten the journey." | Leave it failing and write the reason under Gotchas. |
| "I'll stop it with `pkill node`." | Stop what you started, by the id you started it with (`clean-shared-hosts`). |

## Verify
- [ ] Doctor passed against a running instance and failed against a stopped one.
- [ ] Every journey driven was seen failing once, and its evidence is under `.verify/evidence/`.
- [ ] `KIT check` finds nothing, or only `never driven and stamped` for a journey left failing on purpose, and the `stale` output is in the reply.
- [ ] Nothing you started still runs, and the evidence survived the cleanup.
- [ ] Create: a fresh agent drove one journey from the pointer line alone. Audit: the diff touches only the kit.
- [ ] No secret is in the kit: test accounts appear by the names of their variables.

## Reply
```
Kit <path>: <created | clean | changed | blocked | not needed>. Doctor: <command> -> <running: result>; <stopped: result>.
| Journey | Result | Stamp (date, commit) | Evidence |
Stale: <what `stale` printed last>.
Triage: map <n>, harness <n>, covers <n>, product <n>.   (audit only)
Commit: <sha on branch, or none>. Check: <n> finding(s).
Waiting on you: <one exact command, such as the push or the merge>.   (omit if none)
```

## Credits
Interviewing the repository instead of the user, the Launch, Doctor, Drive, Evidence, Cleanup and Helpers sections, a journey file's four sections, proving the kit once before handing it over, and the audit's source readers, single live pass and triage come from pstack's `create-verification-skill` and `maintain-verification-skill` by Lauren Tan. Calling a document stale when the code it describes changed, and never current when that cannot be told, follows Addy Osmani's `documentation-and-adrs`.
