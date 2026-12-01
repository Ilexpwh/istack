# ilex profile (private)

Facts every ilex-stack session reads first, so you don't re-teach them. Keep this file at `~/.ilex/profile.md` (or point `$ILEX_PROFILE` at it), mode 600, outside every repository. Names and routes only: never tokens, passwords, keys or recovery codes. Write `None` in a section that doesn't apply.

## Identity & accounts
| Where | gh account | SSH key file | Commit name and email |
|---|---|---|---|
| `github.com/acme/*` (work) | `octocat-acme` | `~/.ssh/id_ed25519_acme` | Octo Cat, `octocat@example.com` |
| everything else (personal) | `octocat` | `~/.ssh/id_ed25519` | Octo Cat, `octocat@users.noreply.github.com` |

- Switch with `gh auth switch --user <account>`; check with `gh auth status`.
- Sign-in is always the tool's own login, run by me (`! gh auth login`).

## Network quirks
- GitHub is reachable only over SSH and `gh`; HTTPS git times out. Use `git@github.com:` remotes.
- `staging.example.com` resolves only on the VPN. If it doesn't resolve, ask me to connect; don't work around it.

## Toolchain versions
- Node 20 (`nvm use 20`); pnpm 9.
- Python 3.12 for tools; ilex-stack needs 3.10+.

## Model policy
- Preferred model: the strongest one available, for the main session and for workers.
- Never switch to a smaller model silently.
- On a rate or usage limit: say so, record it in the ledger, checkpoint, and wait for me. Don't downgrade to keep going.

## Reply language
- Replies to me: English. Code, commits, PR and issue text: English.

## Default tier per kind of repo
| Kind of repo | Tier |
|---|---|
| Someone else's repo, or exploring | T0 |
| Personal or prototype | T1 |
| Team service with a staging environment | T2 |
| Production, infrastructure, shared clusters | T3 |

## Connectors
- Chat: <chat tool>, read-only. Draft messages for me to send; never post as me.
- Meeting minutes: <minutes tool>; links look like `https://minutes.example.com/<id>`.

## Things I never want
- A push to the default branch, or a plain force-push.
- A secret pasted into chat; ask me to sign in instead.
- Steps written out for me to run when you have a shell.

## Retro log
<!-- retro appends lessons here when no ledger task fits: date | lesson | rating | accepted or rejected | where it lives or why not -->
