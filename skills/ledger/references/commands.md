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

When the outcome spans repositories, say where each row's work is: `--repo api --branch feat/rate-limit`. `--repo` takes a name from the workspace root's `AGENTS.md` index, or a path under the ledger root; it must be a git checkout, and a path the index lists is stored under its index name. `--branch` is stored as given. An empty string clears either. With them, a checkpoint records the head of each open row's repository (up to eight), the handoff says when one has moved since, and the hooks can tell a session what that repository depends on (see "What a hook injects"). A row that names no repository is taken to be in the ledger root's own.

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

**In a workspace with a map.** When the ledger root holds a workspace index and connection cards (the `workspace` skill writes them), two more lines appear, and neither ever holds a stop. The first time a session works in a repository the index lists, by a file it touches or by its working directory, the hook adds one line: how that repository's card stands, what it depends on, what uses it, how many listed repositories have no card yet, and the open tracker rows there. It comes once per repository, and once more after a compaction. When a session starts, the handoff's Freshness list names up to five cards that are stale, broken or unstamped, for repositories on open rows only. Both read the cards' cited lines only, inside a budget of 150 and 300 milliseconds. When git cannot answer in that time, the first line calls the card unknown and the list leaves it out; neither ever calls it fresh. A card is a file someone else may have written, so both lines are built from names the index lists, counts and fixed phrases, never from a card's own words. Every git call a hook makes passes `--no-optional-locks`, so a hook never takes a repository's index lock while your own git command wants it. `"sync_guard": "off"` turns both lines off.

### Sync guard

The hook holds a stop only for what it can see without reading anything into it, and each finding says what was seen and no more. A task without a tracker raises nothing, because it has no row to record anything in.

- **An unrecorded pull request holds a stop, once.** It rests on three things that are simply there. A command of this session has the words `gh pr create` in it. A pull request's address stands alone on a line of that command's output, of which the last 40,000 characters are looked at; that is how `gh` prints the one it made. And no row of the task's tracker records it: by its address in any field, as `owner/repository#N`, or by its number in the row's pull request field. An "already exists" reply raises nothing. The finding reads "A command of this session has `gh pr create` in it, and its output has pull request <URL> alone on a line; no row of this task's tracker records it."

  Whether the words were the command or part of a message is not judged. Up to 0.6.0 the hook tried to tell, and five adversarial reviews each found shell text that a reader took the wrong way (the pack's `.out-of-scope/reading-shell-text-to-hold-a-stop.md`). So a command that only carries the words and prints an address the same way is held on too, with a sentence that is still true, and the reason says that a pull request that is not part of this run needs nothing more.
- **A merged branch on a row that does not say so is told, and never holds a stop.** Every one of these must hold. This session's command names a `git merge` of a branch that a row in `todo`, `doing` or `pr-open` names with `--branch`, as the branch itself or its copy on `origin`. In the folder that command ran in, the newest entry of a branch's own reflog, which git writes, is a merge of that name made in the last quarter of an hour: the branch the checkout is on, or one it was on a moment ago. The commit that merge brought in is the one the row's branch points at, and the branch stood there before the merge. When only its copy on `origin` was named, the branch itself must stand at that same commit. When the same command deleted the branch, the reflog's word is taken, unless a tag bears the name. And the checkout belongs to the row's repository: the one `--repo` names, which git must take for a checkout itself, or the ledger root's own. So words in a commit message, a merge git refused or that changed nothing, a tag of the same name, a merge in another repository that has a branch of the same name, a detached HEAD, and a checkout that is on the branch itself raise nothing. The hook says it once, when it sees it: "git's reflog records that `main` took in `feat/x` by a merge in the last few minutes, and this session's command names that merge", with the command that records it. Until the row says `merged` it stays listed as what the reflog recorded at that time, because the merge may have been undone since. It was built to hold a stop, and cut back after three adversarial reviews each drew a false hold from it (the pack's `.out-of-scope/merge-finding-holds-a-stop.md`).

  Where a merge ran is the folder `git -C` names, or the one a `cd` to a plain path leads to; the folder the host reports stands in for it only when it ends the way that path does. After a `cd` to a variable, a `pushd`, `--git-dir`, `--work-tree` or `GIT_DIR`, no folder is looked in.

  To find the merge and its folder, the hook reads the command as a shell would, as far as it can be read with certainty. Quotes and backslashes are honoured as a shell honours them. The body of a here-document is data up to its end word. Brackets that touch a word hold data: an array's values, a pattern. A command substitution, written with a dollar sign and brackets or with backticks, is read as commands of its own. A command the host gives as a list of words is read word by word. The script of `bash -c`, given among the shell's own options, and what `eval` is given are read as shell text, and a program that only starts another (`env`, `nohup`, `timeout 60`, `command`) is looked through. Reading stops, and what came before stands, where an end is not certain: a `${...}` with more than a pair of double quotes inside, backticks inside backticks, a `case` inside a substitution. A quote, a substitution or a subshell left open gives nothing of the command it is in. A command is read up to 4,000 characters, a list up to 200 words.

  This reader is not a shell, and nothing that holds a stop rests on it. It does not follow control flow, it does not check that an `if` has its `fi`, it reads a function's body whether or not the function is called, and it knows little of what only one shell accepts. Run beside bash and zsh on 12,104 generated commands, with a `gh` that only records being started, it took none for `gh pr create` that neither shell started; a fifth review, looking for other shapes, still found a dozen it takes the wrong way.

On Stop, with an `active` goal and outside the host's plan mode, it holds the stop once per unrecorded pull request. Its message starts `istack sync for <task>`, lists every new one, and gives each with the command that records it. A finding is raised once and never again, so a pull request that is not part of this run needs nothing more. Recording it also removes it from the pending lists below. The hook holds at most one stop per human prompt and at most 20 in a session, and it saves the finding before it replies, so a host that turns the reason into a new prompt cannot loop. Binding the session again to the same task keeps what the guard has already raised. A finding that may not hold a stop, which is a merge always and a pull request in `warn` mode, becomes one message to the user. The reason says the goal's tier, scope and won't-do list are unchanged.

The hook does not read the agent's reply. Comparing the reply with the tracker by patterns was built three ways and cut after three adversarial reviews, because each version held truthful replies (the pack's `.out-of-scope/reply-check-by-pattern.md` has the numbers). So a reply that says "W3 is verified" while the row is `doing` passes unchecked: record first, then say it. In the session's file under `.context-ledger/sessions/`, the hook keeps the pull request URL, or the row, its branch and the branch it was merged into, and the finding's key. That file is the hook's own memory between events. It repeats a stored finding only in the shape a hook writes, and it cannot tell a finding someone typed into the file from one it saw. For the first-touch line it also keeps the folder of each repository the index lists and the names of those this session has worked in. It never stores command or output text and never writes the tracker.

Pending findings also appear in the periodic checkpoint reminder, under "Unrecorded activity" in `HANDOFF.md`, and as `out_of_step` in `doctor`. A status answer repeats the tracker rows as stored, titles included: the tracker is the record this hook exists to restore.

Switch: `"sync_guard"` is `"block"` (default), `"warn"` (messages only) or `"off"` (no status rows, no findings, no lists of unrecorded activity, no card lines). The environment variable `ISTACK_SYNC_GUARD`, set to `block`, `warn` or `off`, overrides the file for one process. Limits: the reply is not checked. A merge made through a pull request, a merge queue or `git pull`, a conflicted merge finished with `git commit`, a merge of several branches at once, a merge whose commit the branch has since moved past, and every release and deployment, cannot be seen from the session, so `report` and `pickup` still check them live.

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
