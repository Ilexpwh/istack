# ledger-is-truth

The ledger is the single source of truth for a delegated outcome. Chat history and memory are not.

## Why
Long runs cross compactions, days, machines and agents. Whatever lives only in the conversation is lost at the next boundary, and a summary written from memory drifts.

## In practice
- One ledger per outcome. Every agent working on it reads the ledger first and writes to it.
- Declare which source wins when they disagree, in this order unless the charter says otherwise: live system state, then code on the default branch, then the ledger, then docs, then chat.
- Status answers come from the ledger plus a live check, never from recollection.
- If the ledger is wrong, fix the ledger; don't just say the right thing in chat.
