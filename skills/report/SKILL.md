---
name: report
description: Answer a status question from the ledger plus a fresh live check of PRs, CI and what each target actually serves, never from memory. Use when the user asks status?, what's done, is it done, where are we, is everything deployed or live, what do you need from me, what's blocked, or wants the summary after time away. Not for ledger records (ledger) or messages (draft-message).
metadata:
  phase: report
---

# Report

Answer "where are we?" with a reconciled, evidence-linked status: outcome and counts, a Question / Answer / Evidence table, what's waiting on the human, the worker board and next actions.

## When to use
- A status nudge mid-run: "status?", "everything done?", "is it all deployed and live?".
- The user comes back after time away and wants the morning summary.
- A playbook's report step, or a pause point.

**Not for:** recording state (`../ledger/SKILL.md`), or a status update addressed to someone else (`../draft-message/SKILL.md`).

## Steps
`ledger <cmd>` below means `python3 -I "$LEDGER" --root <workspace> <cmd> --task <task>`, with `LEDGER` at `../ledger/scripts/ledger.py` (Claude Code: `${CLAUDE_SKILL_DIR}/../ledger/scripts/ledger.py`). `run/` is the task's run folder.

1. **Load the ledger.** Select the bound task (`list` if unsure) and run `ledger summary` and `ledger metrics`; read `run/SUMMARY.md`, then `TRACKER.md` and `BLOCKED.md` for detail. If there is no ledger, say so, rebuild the picture from git, PRs and issues (`../istack-mode/playbooks/pickup-or-takeover.md`), and label the answer "reconstructed". *Done when:* you hold every tracker item and open blocker.
2. **Check the live state.** For every item not yet `verified` or `dropped`, and every open blocker, look now. When the question is whether things are live or deployed, recheck that each `verified` item's target still serves its version too, or give its evidence's Checked-at time instead of "live". Use `references/live-checks.md`: PR state and checks, the release run, the version the target serves, whether a blocker's need is already met. Read only; don't fix anything yet. Note the time you checked. *Done when:* each open item has a live observation from this turn.
3. **Reconcile, ledger first.** Live state wins (`ledger-is-truth`). For each mismatch, fix the ledger before you answer: `ledger track --id <id> --state <live state> --note 'live check <time>: <what you saw>'`, `ledger unblock`, or a new `ledger block`. Then run `ledger summary` again. *Done when:* the regenerated `SUMMARY.md` agrees with every live observation.
4. **Build the worker board.** List every live worker from the fan-out board, the host's background tasks and `doing` items with an owner: name, item, minutes running, last progress (time and what), stuck or not. A worker is stuck when it has shown no progress past half its time limit, or failed the same way twice. *Done when:* every live worker has a row, or you can say none are running.
5. **Prepare "Waiting on you".** Take the open blockers after reconciling. Drop any you can do yourself, and do them after replying (`no-homework`). Each remaining item is one copyable command or one click path, plus what it unblocks. *Done when:* every item is a single step only the human can take.
6. **Answer, then resume.** First line answers the question as asked ("No: 7 of 9 are released to staging; 2 wait on the merge queue."). Then the shape in **Reply**, in the profile's reply language. Use the exact state words: merged, released and verified are different facts (`seen-working`). After replying, act on stuck workers with `../fan-out/SKILL.md` step 7 and resume the next open step (`parallel-and-visible`). *Done when:* the reply is sent and the next step is running.

## Red flags
| If you're thinking | Do this instead |
|---|---|
| "I remember it merged an hour ago." | Check it now. Memory is not a source (`ledger-is-truth`). |
| "The ledger says released, so it's live." | Confirm the target still serves that version before saying "live". |
| "It merged, I'll call it deployed." | Say merged. Released and verified need their own evidence. |
| "CI is red; I'll fix it before answering." | Answer first, then fix. A status question gets an answer now. |
| "I'll ask them to confirm the deploy worked." | Check it yourself. "Waiting on you" is for human-only steps. |
| "The worker has been quiet; probably fine." | Look at its last progress. Mark it stuck if it is, then act with `fan-out`. |
| "I'll correct it in chat; the ledger can catch up." | Fix the ledger first, then report from it. |
| "A full narrative shows how much got done." | Answer, counts, table. Narrative goes nowhere (`evidence-not-diary`). |

## Verify
- [ ] `ledger summary` ran this turn, after reconciliation.
- [ ] Every open item has a live check from this turn, with the time stated; a "live" claim about a verified item has one too, or its Checked-at time.
- [ ] Every answer in the table links evidence: a PR, a run, or an evidence file.
- [ ] No state word is stronger than the ledger's.
- [ ] Each "Waiting on you" item is one command or click the agent can't do.
- [ ] Every live worker appears on the board.

## Reply
```
<One line that answers the question as asked.>
Outcome: <one line>. <n> verified · <n> released · <n> merged · <n> PR open · <n> doing · <n> todo · <n> blocked (checked live <HH:MM time zone>)
Signals: inventory <n>/<limit> · rework <rate> · reverts <n> · human steps waited <median h> · overdue <n>   (from `ledger metrics`)

| Question | Answer | Evidence |
|---|---|---|
| Is everything merged? | <n of N; which aren't> | <PR links> |
| Is it released to <target>? | <n of N; version served> | run/evidence/release-pr<n>.md |
| Is it seen working? | <verdicts> | run/evidence/<id>.md |
| What needs you? | <n items> | run/BLOCKED.md |

Waiting on you
1. <need>: `<exact command>` (unblocks <id>)

Workers
| Worker | Item | Running | Last progress | Stuck? |
|---|---|---|---|---|
| W2-api | W2 | 42 min | 12:10 tests green | no |

Next: <one to three actions you are taking now>
Ledger: <path>/run/SUMMARY.md
```
Write "Nothing is waiting on you." or "No workers running." instead of an empty section.

## Credits
The answer-first Question / Answer / Evidence table and the "Waiting on you" list come from hand-kept run ledgers in the author's delegated runs and this pack's `istack-mode` reply contract. Stating the real time window checked echoes Cursor team kit's `what-did-i-get-done`.
