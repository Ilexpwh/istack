# Getting started

Five minutes from install to a first delegated run.

## 1. Install

Pick one method per machine or project. Installing twice registers hooks twice.

**Claude Code**
```sh
claude plugin marketplace add Ilexpwh/ilex-stack
claude plugin install ilex-stack@ilex-stack
```

**Codex**
```sh
codex plugin marketplace add Ilexpwh/ilex-stack
codex plugin add ilex-stack@ilex-stack
```
Then open `/hooks` in Codex and trust the ilex-stack hook definitions. Codex skips untrusted hooks.

**Skills only, any agent that reads `SKILL.md`**
```sh
npx skills add Ilexpwh/ilex-stack
```
This copies the skills without hooks: no automatic ledger restore and no guard.

**One project, without a plugin**
```sh
python3 /path/to/ilex-stack/scripts/install.py --project . --host claude --hooks
```
It installs into `.claude/skills` (or `.agents/skills` for Codex) and merges hooks into the project's local settings, refusing to overwrite anything it doesn't own.

Restart the host after installing.

## 2. Set up your profile

```
/ilex-setup
```
This writes `~/.ilex/profile.md` from a template: which git and `gh` identity to use where, network quirks, toolchain versions, model policy, reply language, default tier per kind of repository. It never stores secrets. It also checks the install, runs the guard once, and lists overlapping skills you may want to remove.

## 3. Delegate something small

In a repository with a known bug:

```
/ilex-mode fix: the date parser accepts 2026-02-30. Done means a regression test passes and the CLI rejects the date. Tier T1.
```

The router picks the `bug-fix` playbook, writes a charter into the ledger, reproduces the bug with a failing test, fixes it, has a fresh reviewer check it, and reports with evidence.

## 4. Steer and come back

- `status?` gets a Question / Answer / Evidence table from the ledger plus a live check.
- `continue` resumes the next open step.
- `/pickup` in a new session reconnects to the ledger and reconciles it with git and CI.
- The summary lives at `.context-ledger/tasks/<task>/run/SUMMARY.md`.

## 5. When something keeps going wrong

```
/retro
```
It mines the ledger and your session history for repeated corrections, rates each lesson, and proposes where it should live: a script or hook first, then lint, tests, docs or your profile.
