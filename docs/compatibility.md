# Compatibility and troubleshooting

Compatibility baseline checked on 2026-12-01. The implementation targets the documented command-hook contracts and is tested with synthetic event fixtures. Host behavior can change; rerun native validation after upgrades.

| Surface | Integration |
| --- | --- |
| Claude Code | `.claude-plugin/plugin.json`; skills, `agents/` subagents and `hooks/hooks.json` discovered by default. User-invoked skills appear as `/istack:<name>` (or `/<name>` when no other command uses it). |
| Codex CLI / desktop | Portable `plugin.json` plus `.codex-plugin/plugin.json`; skills with `agents/openai.yaml` metadata; `hooks/codex.json`. The `agents/` subagent files are Claude Code only; Codex workers follow `skills/istack-mode/worker.md` directly, and the verifier's brief is in `skills/ambitious/references/milestones.md`. |
| Any agent reading `SKILL.md` | `npx skills add Ilexpwh/istack`, or copy `skills/`. No hooks: restore the ledger with `pickup` and save with `handoff`. |
| Standalone project install | `scripts/install.py --project DIR --host claude|codex [--hooks]` into `.claude/skills` or `.agents/skills`. |
| Runtime | Python 3.10+; macOS and Linux; standard library only. |

## Hooks

| Event | Handler | What it does |
| --- | --- | --- |
| SessionStart, UserPromptSubmit | ledger | Restores the bound task's goal, state and run section after start or compaction, inside 9,000 characters; injects changes once. When a prompt asks where things stand, adds the tracker rows as stored and what is not yet recorded. In a workspace with a map, a session start also names the stale connection cards of repositories on open rows. |
| PostToolUse | ledger | Reminds the agent to checkpoint every N tool calls (default 20) and names what is not yet recorded. When a command of this session has `gh pr create` in it and prints a pull request's address that no tracker row records, or names a `git merge` that git's reflog shows took in a branch whose row does not say merged, says so with the command that records it (tasks with a tracker only). In a workspace with a map, adds one line the first time the session works in a listed repository: how its connection card stands, what it depends on and what uses it. |
| PreCompact, Stop, SessionEnd | ledger | Regenerates HANDOFF.md from the last saved state, with an "Unrecorded activity" section. On Stop, holds the stop once when a command with `gh pr create` in it printed a pull request's address that no tracker row records (`sync_guard`; see the ledger's command reference). A merge the tracker does not show becomes one message to the user, never a hold. The reply is not read. When the goal carries `- Keep going: N`, tells the agent to continue while tracker rows are open (bounded). |
| UserPromptSubmit | guard | Blocks a prompt that contains a secret (set `ISTACK_GUARD_SECRETS=warn` to warn instead). |
| PreToolUse (Bash) | guard | Denies `git reset --hard`, force-push (not `--force-with-lease`), `git clean -f`, bare `git stash`, `git checkout/restore .`, and literal secrets in commands. |

`ISTACK_GUARD=off` disables the guard. `ISTACK_SYNC_GUARD=warn` or `off`, or `"sync_guard"` in `.context-ledger/config.json`, stops the ledger hook holding a stop; `off` also drops the status rows. The guard fails open: if it crashes it prints an error and allows the action, so a bug never locks you out of a session.

The host versions used during development are recorded in [VALIDATION.md](../VALIDATION.md). Full interactive model behavior is separate from manifest/protocol validation; no coding-accuracy claim follows from those checks.

## Different compaction contracts

Codex PreCompact ignores plain stdout. The Codex adapter writes the local handoff silently; `SessionStart(source=compact)` injects it before the continuation. Claude PreCompact command stdout becomes compaction guidance, so the Claude adapter also emits short instructions. Neither adapter attempts to make the hook itself run a new model call. [Codex](https://learn.chatgpt.com/docs/hooks), [Claude](https://code.claude.com/docs/en/hooks#precompact)

## Hooks do not fire

A ledger hook finds its store from the session's binding, so it keeps working after the agent changes into a nested repository or a worktree (before 0.6.0 it went silent there). A session that was never bound gets the one-time hint only at the store's own root.

Confirm that the host loaded the plugin or project hook file, Python 3 is available, and the project has an initialized store. In Codex, review the actual hook definitions in `/hooks` or Settings → Hooks; changed bundled scripts require renewed trust. Managed host policy can disable non-managed hooks. The installer never bypasses host trust.

For standalone installs, restart after installation. If the project moved, reinstall so the absolute script paths are updated. Do not install both the native plugin and project hooks for the same project.

## The chat is unbound

This is intentional. Use `list`, then `bind --task TASK` with the actual host/session id. New, cleared or forked sessions may need a new binding. Claude plugin commands receive the session id through documented substitution; Codex normally exposes `CODEX_THREAD_ID`. If identity is unavailable, explicit `--task` commands work, but automatic restoration remains inactive.

## The handoff is stale

Run `resume`, which reads canonical goal/state records and a fresh repository snapshot. Inspect the relevant current files. Save a new checkpoint with verified facts; do not clear the warning by merely rewriting a timestamp. A dirty worktree warning is deliberately conservative and remains even after checkpointing.

## Integrity mismatch or interrupted update

Copy the damaged record to a separate local backup. Compare current user instructions, the handoff and saved history. Write a reconciled draft. Use the last recorded revision from `goal.json` or STATE.md's metadata:

```sh
python3 -I "$LEDGER" repair --task checkout-fix --kind goal --from-file work/reconciled-goal.md --expected-revision 1 --reason 'Restored the stated API constraint after an accidental direct edit'
python3 -I "$LEDGER" repair --task checkout-fix --kind state --from-file work/reconciled-state.md --expected-revision 3 --reason 'Reconciled saved facts against the current files and test output'
```

Repair archives the damaged original and increments the revision. It never silently edits a hash to bless unknown content. If STATE.md's metadata itself is lost, restore that metadata from a trusted backup before repair; do not fabricate a revision. If both files are damaged, repair the goal first, then the state. The first command may report the remaining state problem after successfully repairing the goal; inspect the new revision before retrying.

Goal updates replace two files separately. A crash between them is detected as an integrity mismatch on next read. Checkpoints use an atomic STATE.md replacement; HANDOFF.md can be regenerated. A process killed while holding `.context-ledger/.lock` can leave the lock directory behind: inspect `owner.json`, verify that the process is gone, and remove only that stale lock directory before retrying. Do not delete a live writer's lock.

## Installer refuses an upgrade

It found an existing unowned skill or a modified installed file. Preserve the customization and resolve the collision deliberately. Uninstall also refuses to delete modified files. Do not remove the receipt just to suppress the check. Run one installer per project at a time; installation is preflighted but not a multi-file filesystem transaction.

## Platform limits

A verification kit lives in `.verify/` inside the repository, which both hosts can write. Codex and any other host are led to it by the `Verification kit:` line in `AGENTS.md`. The `verify-<app>` pointer skill is written for Claude Code only: Codex keeps `.agents/` read-only by default, so no pointer is put there.

The hook commands and standalone installer use POSIX shell quoting and `python3`; Windows has not been validated. Hosts that do not support the required hook events can still use the skills and the ledger CLI manually. The package does not alter compaction thresholds, implement a token counter, rerun the agent by itself after a session ends, or train an SSSM. The opt-in keep-going guard is a bounded nudge inside a session; on Codex it follows the documented hook contract and has not yet been seen working there.
