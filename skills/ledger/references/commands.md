# CLI reference

Examples use `LEDGER` for the absolute path to this skill's `scripts/ledger.py`.
Set it once with proper shell quoting. Global flags precede the subcommand.
CLI input files are UTF-8 and bounded. Use a file for multiline prose; never interpolate user prose into shell source.

## Initialize and bind

Create a goal file based on `../assets/goal.example.md`. Requirements:

- `## Objective`: the intended result, preserving significant user wording.
- `## Constraints`: scope and invariants, or `None specified.`
- `## Acceptance criteria`: unique `- AC1: ...`, `- AC2: ...` lines.
- Maximum 4,000 characters. Put large specs in a separate document and include a specific pointer, while retaining the essential contract here.

```sh
python3 -I "$LEDGER" --root /path/to/project init --task checkout-fix --goal-file /path/to/goal.md
python3 -I "$LEDGER" --root /path/to/project list
python3 -I "$LEDGER" --root /path/to/project --host codex --session "$CODEX_THREAD_ID" bind --task checkout-fix
```

For Claude, replace host and session with `--host claude --session ACTUAL_SESSION_ID`. The native Claude commands supply this id. Codex init/checkpoint can infer host/session from `CODEX_THREAD_ID`. Bind uses a hash of host plus id; no global active-task pointer exists. Worktrees keep independent stores. Binding a second chat to the same task is allowed, but concurrent checkpoint revisions must be merged explicitly.

The CLI discovers the nearest `.context-ledger` or Git worktree boundary. In non-Git projects, initialize at the intended project root. Pass `--root` for deterministic targeting.

## Checkpoint and resume

```sh
python3 -I "$LEDGER" --root /path/to/project status --task checkout-fix
python3 -I "$LEDGER" --root /path/to/project checkpoint --task checkout-fix --from-file /path/to/state.md --expected-revision 0
python3 -I "$LEDGER" --root /path/to/project handoff --task checkout-fix
python3 -I "$LEDGER" --root /path/to/project resume --task checkout-fix
python3 -I "$LEDGER" --root /path/to/project doctor --task checkout-fix
```

`--expected-revision` is the current checkpoint revision from `status`, not the goal revision. A mismatch refuses the write: read the newer state, merge facts, and retry deliberately. Do not retry blindly.

Checkpoint text has the six sections in `../assets/state.example.md`, maximum 7,000 characters. Use `None` in unused sections. The CLI wraps it with integrity metadata, writes STATE.md atomically, then renders HANDOFF.md. Do not directly edit generated STATE.md, GOAL.md or goal.json. Edit a draft, then use the CLI.

`handoff` only regenerates the wrapper; it does not create new semantic facts. `resume` renders from current source records, so it does not trust a stale HANDOFF.md. Dirty Git status is always a warning: the metadata signature cannot notice every content edit, nor does it validate test results.

## Goal changes and status

```sh
python3 -I "$LEDGER" --root /path/to/project goal-revise --task checkout-fix --from-file /path/to/revised-goal.md --expected-revision 1 --reason 'User added keyboard behavior to the acceptance criteria'
python3 -I "$LEDGER" --root /path/to/project goal-status --task checkout-fix --status blocked --reason 'Waiting for the test service credentials'
python3 -I "$LEDGER" --root /path/to/project goal-status --task checkout-fix --status active --reason 'User supplied the missing service access'
```

Goal revision preserves an earlier copy and invalidates the previous checkpoint's goal association. Write a fresh checkpoint after reconciling the change. A new revision becomes active and clears old completion evidence.

To complete, supply one verified evidence entry per current criterion:

```json
{
  "AC1": {"result": "pass", "evidence": "tests/checkout.test.ts: regression test passes; recorded run in work/verify.txt"},
  "AC2": {"result": "pass", "evidence": "Keyboard interaction checked in browser; result recorded in work/verify.txt"}
}
```

```sh
python3 -I "$LEDGER" --root /path/to/project goal-status --task checkout-fix --status complete --evidence-file /path/to/evidence.json
```

In run mode, each entry's `evidence` must name an evidence record (`run/evidence/<id>.md`, from `templates/evidence.md`) whose every Verdict is `VERIFIED` and whose content passes the checks under "Evidence records" below. Outside run mode, every file an entry names must exist, and a named file whose Verdict is not `VERIFIED` is refused. The evidence object still records the agent's claims. It is not cryptographic attestation or a substitute for verification. User-requested pauses and cancellations remain effective regardless of unfinished criteria.

## Selective reading

```sh
python3 -I "$LEDGER" --root /path/to/project index
python3 -I "$LEDGER" --root /path/to/project lookup 'checkout contract' --limit 5
python3 -I "$LEDGER" --root /path/to/project read docs/checkout.md --start 40 --lines 60
```

Indexing excludes Git-ignored files, runtime memory, dependency/build directories and symlinks. In a non-Git folder, hidden directories are also excluded. The index is local metadata. A lookup searches paths and headings, returns at most 20 results, and marks changed/missing matches stale. For content search, use a focused `rg` query on selected documents. Do not read the full JSON index into context.

## Run mode: tracker, decisions, blocked, glossary, summary

Use run mode when one outcome spans several changes, workers or repositories. Initialize the task at the workspace root (`--root WORKSPACE`), then record each change as a tracker item. Data lives in `.context-ledger/tasks/TASK/run/`; Markdown views (`SUMMARY.md`, `TRACKER.md`, `DECISIONS.md`, `BLOCKED.md`, `GLOSSARY.md`) are regenerated after every write. Keep evidence files in `run/evidence/`, worker briefs in `run/briefs/<worker>.md` and drafted messages in `run/messages/<slug>.md`. `decide --evidence` is not checked for existence, because a decision can cite a document written later; `track --state verified --evidence` is.

```sh
python3 -I "$LEDGER" --root /path/to/workspace track --task rate-limit --id W1 --title 'Add limiter middleware' --owner W1-api --issue https://example.com/issues/12
python3 -I "$LEDGER" --root /path/to/workspace track --task rate-limit --id W1 --state pr-open --pr https://example.com/pulls/31
python3 -I "$LEDGER" --root /path/to/workspace track --task rate-limit --id W1 --state verified --evidence evidence/w1-staging.md
python3 -I "$LEDGER" --root /path/to/workspace decide --task rate-limit --decision 'Use a token bucket per API key' --why 'Smooths bursts and is fair across tenants' --evidence docs/adr/0003.md
python3 -I "$LEDGER" --root /path/to/workspace block --task rate-limit --id B1 --need 'Sign in to the cloud CLI' --command 'aws sso login --profile staging' --unblocks W2
python3 -I "$LEDGER" --root /path/to/workspace unblock --task rate-limit --id B1 --resolution 'Signed in; W2 deploy resumed'
python3 -I "$LEDGER" --root /path/to/workspace term --task rate-limit --term burst --definition 'Requests allowed above the steady rate'
python3 -I "$LEDGER" --root /path/to/workspace summary --task rate-limit
```

Tracker states: `todo → doing → pr-open → merged → released → verified`, plus `blocked` and `dropped`. Record dependency edges with `--blocked-by W1,W2` (kept separately from `--note`; `--blocked-by ''` clears them).

Where working files go: before a task exists, drafts (intake briefs, research briefs, goal drafts) go in `work/` at the workspace root, which is git-ignored. After `init`, they go in the task's `run/` folder: `run/issues/<ID>.md`, `run/briefs/<worker>.md`, `run/messages/<slug>.md`, `run/evidence/`, and design notes as `run/design-<slug>.md`.

- `pr-open` needs `--pr`. `verified` needs `--evidence`: a text record under `run/`, the task folder or the project with a `Verdict` line (`| Verdict | VERIFIED |` or `Verdict: VERIFIED`), every Verdict `VERIFIED` and no `<...>` placeholder left in its table or headings. A URL alone, an empty file, a missing Verdict, or `NOT VERIFIED` / `INCONCLUSIVE` is refused; link URLs and screenshots from inside the record. The full list of what the record must hold is under "Evidence records" below.
- Edges are enforced at the start. `todo → doing` and `blocked → doing` refuse while a `--blocked-by` item has not landed, which means `merged`, `released`, `verified` or `dropped`. Ids that are not in the tracker are ignored. Recording a later state you found live, and moving back after a regression, are never held. With local commits only (T1), record the merge into your integration branch as `merged`, or verify the item, so its dependents can start.
- An id with a dot is a child of the row named before the dot, when that row exists: `M2.W1-api` belongs to `M2`. A parent cannot move to `verified` while a child is not `verified` or `dropped`, and a child inherits its parents' edges. Reopening a child under a verified parent is allowed; completion then refuses until it is finished.
- `--due YYYY-MM-DD` dates an item: it should be `verified` (kept) or `dropped` (killed) by then. `--due ''` clears it. Overdue items appear in `SUMMARY.md`.
- A goal constraint `- Inventory limit: N` makes `todo → doing` refuse while N items sit in `pr-open`, `merged` or `released`. Moving back to `doing` after a regression is never held.
- `metrics --task TASK` prints inventory, rework (items that moved backwards over items that reached `pr-open`), `Revert "` commits since the run began (when the root is a git repository), hours human-only steps waited, and dated items decided on time.
- `impossible [--out PATH]` writes `IMPOSSIBLE.md` (default `.context-ledger/IMPOSSIBLE.md`) from every task's items dropped with `--note 'impossible (<model>): <why>'`.
- `blocked` and `dropped` need `--note`. Moving backwards (for example `verified → doing` after a regression) needs `--note`.
- Single-line fields are capped at 600 characters, commands at 1,000. Put detail in a file and record its path.
- `goal-status --status complete` refuses while any tracker item is not `verified` or `dropped`, or any blocked item is unresolved.
- `SUMMARY.md` opens with a Question / Answer / Evidence table, then "Waiting on you" with exact commands, the tracker, recent decisions and the checkpoint's next actions. HANDOFF.md includes a short run section.

### Evidence records

`track --state verified --evidence FILE` and completion in run mode read the record. `FILE` resolves from the task's `run/` folder first (`evidence/w1.md`), then the task folder, then the project. It is refused unless:

- every `Verdict` is `VERIFIED` and no `<...>` placeholder is left in a table row or heading (a verdict or a link inside a code block is not read: it is an example or a command);
- each check has a filled `Claim`, `Target`, `Treatment` and `Checked at` (table rows as in `templates/evidence.md`, or `Name: value` lines); `TBD`, `n/a`, `?` and `...` count as empty; a second `Claim` starts the next check, so a record may hold several;
- it has a fenced block with at least one line that is not a placeholder: the commands that were run (the engine cannot tell whether they were, which is why a fresh verifier closes a milestone);
- every local file it links exists, looked for beside the record, then in the run folder, the task folder and the project. Web links, anchors and absolute paths are not checked.

`Checked at` takes any text; write a time with its zone. A verdict alone is a claim. Records written before 0.6.0 that hold only a verdict are refused the next time they are used, including when a goal completes, and nothing flags them before then: rewrite them from the template. Rows already `verified` keep their state.

## Hooks and recovery

`.context-ledger/config.json` supports:

```json
{"remind_after_tools": 20, "stop_guard": false, "sync_guard": "block"}
```

The interval is clamped to 5–200. `stop_guard: true` permits one checkpoint reminder on Stop when due, bounded by the host's `stop_hook_active` signal. It does not force goal completion. Leave it false when turn extension is undesirable. `sync_guard` is described under "Sync guard" below.

**Where a hook looks for the store.** A hook's working directory follows `cd`, so it may be inside a nested repository or a worker's worktree. The hook uses the store this session is bound to, searching upward from the working directory, from the host's project directory, and from the repository's main worktree. It never adopts a store the session did not bind to. The CLI itself is unchanged: it still stops at the nearest `.context-ledger` or Git boundary, so pass `--root`.

**What a hook injects.** The restored handoff is kept inside 9,000 characters, because hosts cap injected text. When it is longer, the goal stays whole, the state's sections are added in the order Next actions, Current state, Open questions, Verification, Decisions, Dead ends, and the text names what was left out. After a compaction it adds one line: what the summary says about state is unverified until re-read from the ledger, the files or the live system. When a prompt asks where things stand, the hook adds the rows as they are in `tracker.json` at that moment, the age of the last checkpoint and tracker write, and anything not yet recorded. Such a prompt uses the `report` skill's trigger words (status, progress, where are we, what's done, left or next, is everything deployed, summary, recap, catch me up), or is a short question that names a row or a state.

### Sync guard

The hook holds a stop only for something it saw happen itself. Today that is one thing: a pull request URL printed by this session's own `gh pr create`, which no tracker row records. It must be the command itself, not the words inside `grep` or `echo`, and not an "already exists" reply. A task without a tracker has no row to record it in, so nothing is raised there.

On Stop, with an `active` goal and outside the host's plan mode, it holds the stop once per finding. Its message starts `istack sync for <task>`, lists every new finding, and gives each with the command that records it. A finding is raised once and never again, so a pull request that is not part of this run needs nothing more. Recording the pull request also removes it from the pending lists below. The hook holds at most one stop per human prompt and at most 20 in a session, and it saves the finding before it replies, so a host that turns the reason into a new prompt cannot loop. Binding the session again to the same task keeps what the guard has already raised. A finding raised while it may not hold a stop becomes a message to the user. The reason says the goal's tier, scope and won't-do list are unchanged.

The hook does not read the agent's reply. Comparing the reply with the tracker by patterns was built three ways and cut after three adversarial reviews, because each version held truthful replies (the pack's `.out-of-scope/reply-check-by-pattern.md` has the numbers). So a reply that says "W3 is verified" while the row is `doing` passes unchecked: record first, then say it. In the session's file under `.context-ledger/sessions/`, the hook keeps the pull request URL and the finding's key. It never stores command or output text and never writes the tracker.

Pending findings also appear in the periodic checkpoint reminder, under "Unrecorded activity" in `HANDOFF.md`, and as `out_of_step` in `doctor`.

Switch: `"sync_guard"` is `"block"` (default), `"warn"` (messages only) or `"off"` (the 0.5.0 behaviour: no status rows, no findings, no lists of unrecorded activity). The environment variable `ISTACK_SYNC_GUARD`, set to `block`, `warn` or `off`, overrides the file for one process. Limits: the reply is not checked; merges, releases and deployments cannot be seen from the session, so `report` and `pickup` still check them live.

### Keep going

A goal opts in with one Constraints line, `- Keep going: N` (N up to 200). It is the user's to grant: write it only on their own words, never on an unanswered recommendation. While it is there, the Stop hook tells the agent to continue when all of these hold:

- the goal is `active` and a tracker item is still open (`todo`, `doing`, `pr-open`, `merged` or `released`);
- the host reports no subagent, monitor or scheduled wake-up that will bring the session back (a background shell does not count, because a dev server never exits);
- fewer than N forced continuations since the last human prompt;
- the tracker, the blocked list, the decisions or the checkpoint changed during the last two forced continuations.

To stop on purpose, record each human-only step with `block`, then run `goal-status --status blocked --reason '...'` or `--status paused --reason '...'`. A user interrupt never reaches the hook. In plan mode the guard is off.

Limits. It is a bounded nudge, not a lock: a hook error, a timeout or a busy lock lets the stop through, and nothing fires after an API error or a usage limit, or on an install without hooks. The session bound to the task is the run's driver, so any prompt in it re-arms the count. On Claude Code a finished background worker may re-arm it too. Codex reports no in-flight work, so a lead that ends its turn while workers run is told to continue, at most twice without a ledger change. The guard follows Codex's documented hook contract and has not yet been seen working there.

## Explicit repair

If a goal or state hash fails, preserve the damaged files before attempting repair. Recover the last valid body from a handoff/history record and reconcile it against the current user request. Use the recorded revision in goal.json or STATE.md metadata, not a guessed revision:

```sh
python3 -I "$LEDGER" repair --task checkout-fix --kind goal --from-file /path/to/reconciled-goal.md --expected-revision 1 --reason 'Restored the user constraint after an accidental edit'
python3 -I "$LEDGER" repair --task checkout-fix --kind state --from-file /path/to/reconciled-state.md --expected-revision 3 --reason 'Reconciled with the working files and verification output'
```

Repair saves the damaged original in history and increments the revision. If STATE.md metadata is missing, restore it from a trusted backup first. Never conceal a mismatch by directly editing hashes. A killed writer can leave `.context-ledger/.lock`. The next ledger call breaks a lock older than two minutes by itself, because no call holds it that long. To clear a younger one by hand, inspect owner.json and confirm that the process is gone first. Do not delete a live writer's lock.
