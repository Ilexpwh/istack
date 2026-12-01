# Handoff: <task> (<date>)

From <agent or person> to <agent or person>. Ledger task `<task>`, checkpoint r<N>.

## Read this first, in this order
1. This file.
2. `HANDOFF.md`: goal, current state, next actions.
3. `SUMMARY.md`: tracker and "Waiting on you" (run mode only).
4. <the one spec, issue or PR the next action depends on>.

## Sources of truth, and which one wins
| Question | Source | Wins over |
|---|---|---|
| What is running and working | the live system: <version URL or command> | everything below |
| What the code does | the default branch of each repo | the ledger, docs, chat |
| What is planned, decided or blocked | the ledger (`HANDOFF.md`, `SUMMARY.md`) | docs, chat |
| Why and background | <docs, issues, ADRs> | chat |
| Anything else | the chat that produced this package | nothing |

If two sources disagree, trust the higher row and correct the lower one.

## State, pinned
| Repo | Remote | Branch | Commit (full SHA) | PR | Deployed |
|---|---|---|---|---|---|
| <name> | <git@example.com:acme/name.git> | <feat/slug> | <sha> | <URL or none> | <version or none> |

## Unpushed work
| File | Holds | Restore (run inside a clone of the repo) |
|---|---|---|
| `<repo>.bundle` | commits `<base>..<branch>` | `git bundle verify <dir>/<repo>.bundle && git fetch <dir>/<repo>.bundle <branch>:<branch>` |
| `patches/<repo>/*.patch` | the same commits as patches | `git switch -c <branch> <base> && git am <dir>/patches/<repo>/*.patch` |
| `<repo>-uncommitted.patch` | edits that were never committed | `git apply <dir>/<repo>-uncommitted.patch` |

`ledger-<task>.tgz` holds the ledger task. Restore it at the project or workspace root the ledger used:

```sh
mkdir -p .context-ledger && tar -xzf <dir>/ledger-<task>.tgz -C .context-ledger
[ -e .context-ledger/.gitignore ] || printf '*\n' > .context-ledger/.gitignore
```

## Deliberately not included
- Secrets, `.env` files, keys and credentials. Sign in with each tool's own login (`gh auth login`, <cloud CLI login>).
- Transcripts and the sender's private profile.
- Build output, caches, `node_modules`.
- <anything else left out, and why>.

## First action for the receiver
Run `pickup` on task `<task>` (it binds your session and checks live state), then `<exact command>`.
