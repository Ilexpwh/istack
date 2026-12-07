# The workspace map: formats and rules

What `scripts/workspace.py` reads, writes and refuses. The index says where each repository is. The map says how the repositories depend on each other, one cited line per edge.

## What lives where
```
<root>/AGENTS.md         the index: routing rules, and one pointer line per repository
<root>/CLAUDE.md         one line: @AGENTS.md
<root>/areas/<area>.md   optional: the pointer lines of one area, past about 20 repositories
<root>/map/README.md     what the map is (a copy of ../assets/map-readme.md)
<root>/map/<name>.md     one connection card per repository
```
The map folder is `map/` unless the index's `- Map: <folder>/README.md.` line names another: a short, plain folder, at most three levels down, named by one line. It belongs to the workspace alone. It may not be a link or be reached through one, and it may not lie in a repository below the root, listed or not: otherwise nothing is read from it or written to it. The root's own repository, when the root is one, is where a map belongs. It holds `README.md` and the cards, nothing else.

## The index
The script reads these lines and nothing else:

| Where | Line |
|---|---|
| Under `## Repositories`, in the root file and in each area file | `- <name> (<what it is>): <path>. Clone from <remote> if missing.` |
| The same, for a repository with no remote | `- <name> (<what it is>): <path>. No remote.` |
| Anywhere in the root file | `- <Area>: see areas/<file>.md.` |
| Anywhere in the root file | `- Map: map/README.md.` |

- `<name>` is what cards and tracker rows call the repository, and the name of its card file: letters, digits, `.`, `_` and `-`.
- `<path>` is a local path with no colon in it, taken from the root. An absolute path, or one that starts with `~`, is taken as written, so a repository may live outside the root.
- Any other line that starts with `- ` under `## Repositories` is a finding, reported by its line number and never repeated. So are a name listed twice, two names for one folder, names that differ only by case, a path no file system could hold, a listed path that is on disk and that git itself does not take for a checkout, and a checkout listed inside another listed one.
- Each index file holds at most 6,000 bytes. The phrase says what the repository is; it does not describe it.
- Leave out `## Areas` when there are none. Linked worktrees and submodules are not listed: `inventory` shows a worktree with the repository it belongs to, and marks a submodule.
- `inventory` looks `--depth` folders down (3 unless you say otherwise). It does not look inside a checkout other than the root, inside a dot-folder, or inside `node_modules`. It prints what git and the disk say and repeats no file's text. A remote is shown without its login, and not at all unless it is one plain address with no part that reads like a token; a path someone wrote in the index is shown only when it reads as a plain path. A secret that reads like an ordinary folder name cannot be told from one.

**Why every repository keeps its own `CLAUDE.md`.** Claude Code loads a nested repository's `AGENTS.md` by itself only when no `CLAUDE.md` sits in the working directory or above it. A root `CLAUDE.md` turns that off, so each repository needs a one-line `CLAUDE.md` that holds `@AGENTS.md`. Prefer that file to a symlink: it survives Windows checkouts and archive tools. Codex reads `AGENTS.md` from a repository's git root down to the working directory, so it sees the workspace index only in a session started at the root. On both hosts a `cd` loads nothing, which is why the index says to read a repository's `AGENTS.md` before changing it.

## Audit verdicts
`inventory` prints the first four in its Audit column. The others need a reader. A repository may earn several.

| Verdict | Means | Fix |
|---|---|---|
| `missing` | No `AGENTS.md`. | Write one from `../../istack-mode/templates/agents-md.md`. |
| `too big` | `AGENTS.md` is over 6,000 bytes. | Move detail to `docs/` and point to it. |
| `unlinked` | `CLAUDE.md` is missing, holds content, or points somewhere else. | Merge what it holds into `AGENTS.md`, then make it the one line `@AGENTS.md`. |
| `case twin` | A file named like `agents.md` beside `AGENTS.md`. On macOS and Windows one silently replaces the other. | Keep one. |
| `manual` | Prose and procedures where commands, a directory map and repo-only rules should be. | Trim to the template; move the rest to `docs/`. |
| `repeats policy` | Says again what the root index or your own global instructions already say. | Delete the repeat. |
| `thin` | Present, and holds no commands, no map and no rules. | Add the commands to test and run it, and its directory map. |

## A card
```
---
names: api, @acme/api, orders-api
checked: 2026-12-07 8582f9a689ee sha256:d3326963d54d
---
# api

## Depends on
- billing (package): uses the billing client library. At `package.json:5` has `@acme/billing-client`.
- billing (http): charges and refunds orders. At `src/clients/billing.ts:3` has `billing-svc`.
- auth (http): fetches signing keys to verify tokens. At `src/middleware/auth.ts:1` has `AUTH_JWKS_URL`.
- auth (package): dev dependency, token fakes for tests. At `package.json:9` has `@acme/auth-testkit`.

## Ruled out
- web: the shop's name in a log message, no call. At `src/routes/orders.ts:2` has `web-shop`.

## Told by owner
- finance warehouse (data): reads this service's orders table every night. Told 2026-12-07.

## Used by
<!-- generated by workspace.py stamp; do not edit -->
- web (http): lists and places orders. From `map/web.md`.
```

| Part | Rule |
|---|---|
| `names:` | What other repositories call this one: its index name, the packages it publishes, its service name in deploy files. At most 12, each one word such as `orders-api` or `@acme/api`. `edges` searches the other repositories for them. |
| `checked:` | Written by `stamp`: the date, the commit, a digest of the cited lines and, on a card that rules something out, a digest of the names those siblings were searched by. Never type it. |
| `# <name>` | The index name, and the file's name. |
| `## Depends on` | One line per edge this repository's code shows. The repository is an index name, the kind is required, the path is relative to this repository, and the token is on that line at HEAD. |
| `## Ruled out` | The same line, with the kind optional, for a place that names a sibling without depending on it. It covers the files that named the sibling when the card was stamped. |
| `## Told by owner` | `- <who or what> (<kind>): <phrase>. Told <YYYY-MM-DD>.`, with the kind optional, for what code can't show: a shared database, a queue, a consumer outside the workspace. At most 10 lines. Put it on the card of the repository the thing uses, and write the phrase so it says who relies on whom. |
| `## Used by` | Generated by `stamp` from the other cards' Depends on lines. It ends with `- No card yet for: <names>. They have not been examined.` while a listed repository has no card; without that line, every listed repository was examined. Never edit it. |

- **Direction.** The line goes on the card of the repository that would break. If the other repository changed the thing, would this one have to change? Then this one depends on it. An event consumer depends on the publisher. A chart that deploys an image, or that carries another service's address, depends on that image or that service.
- **Kinds.** `package` (a library taken through a manifest, dev dependencies included), `http` (calls its HTTP API), `rpc` (gRPC or another typed call), `event` (consumes a topic, queue or webhook it publishes), `data` (reads or writes its store), `deploy` (builds, ships or configures it, or carries its address or image).
- **Phrase.** At most 12 words on what crosses the edge, and nothing the cited code does not show. No summary of either side.
- **Names belong to one repository.** The index's name for a repository outranks a name in a manifest, which outranks a name a card claims. A card that claims a name belonging to another repository is refused.
- **Empty.** Write `- None.` under a heading that has nothing. `Depends on` and `Used by` are required; `Ruled out` and `Told by owner` may be left out. The headings keep this order.
- **Refused by `check`.** Prose lines, other headings, a line written twice, a card over 4,000 bytes, a card that is a symbolic link, a repository the index doesn't list, a citation of an env, key or secret file, and any URL, address, host with a port, email or secret-shaped string. Name the thing, not where it runs. The scan for addresses and secrets is a backstop, not a guarantee.

## Candidates
`edges` reads committed code only, at HEAD, and prints places and tokens, never the text of a line. A token is the sibling's own name as the line writes it (`BILLING_SVC` in `BILLING_SVC_URL`), and nothing glued to it; cite any token on the line you like.

| Candidate | Found by | Decided when the card has |
|---|---|---|
| A dependency, `(package)` | A manifest lists a package whose name belongs to a sibling. | A line for that sibling that cites the manifest with the package's whole name. |
| A mention, `(http?)`, `(deploy?)`, `(?)` | Code or configuration uses one of a sibling's names. Up to five files are shown, configuration first. | A line for that sibling that cites one of the files naming it. |

- A name is matched by its letters, read off whole words that sit together with two marks at most and no blank between them, in any casing and however they are joined: `billing` is found in `BILLING_URL`, `billingClient` and `billing-svc`, and not in `rebilling`; `PayPalGateway` is found in `PAYPAL_GATEWAY_URL`, and `orderhub` in `ORDER_HUB_URL`. The longest name on a line wins.
- A listed repository is searched for by its index name and its card's names whether or not it is cloned.
- Left out of the search, and nothing else is:
  - tests: anything under `test/`, `tests/`, `__tests__/` or `e2e/`, and files named `test_*.py`, `*_test.py`, `*_test.go`, `*.test.js`, `*.spec.ts` and their like, `*Test.java` and its like, and `*_spec.*` under `spec/`. Any other file in a `spec/` folder is read: it may describe an interface;
  - dependency manifests, which give the `(package)` candidates instead;
  - documentation: `*.md`, `*.mdx`, `*.rst` and the top-level `docs/`;
  - what package managers fetch and lock: `node_modules/`, `vendor/`, `*.lock`, `package-lock.json`, `npm-shrinkwrap.json`, `pnpm-lock.yaml`, `packages.lock.json`, `go.sum`, `bun.lockb`, `gradle.lockfile`;
  - what a build or a test run writes: `*.min.js`, `*.min.css`, `*.js.map`, `*.css.map`, `*.snap`;
  - keys, a tool's own settings dot-file (a name ending in `rc` or `cfg`, where logins are kept) and password files, data files named for secrets, credentials, keys or an environment, and every env-like file that is not an example (`.env`, `.env.local`, `.envrc`, `prod.env`; `.env.example` stays in);
  - any line that looks like it sets a credential.
- A short line that spells a scoped package the manifest lists (`@acme/billing-client`, as an import does) is not a mention. A package with a plain name is passed over nowhere, because a service may be called the same.
- Every other committed file is read as text, whatever `.gitattributes`, a replace ref, your git configuration or your locale says, and a long line is read to its end.
- The kind after a mention is a guess from the file and the line. You choose the kind when you write the card line.
- `skipped`: a name two repositories share is never searched. Neither is a name that is one common word (`api`, `auth`, `web`) or under four letters, when the repository has no other. Give it a more specific name under `names:` if the others have one for it, and ask the owner what depends on it.
- `unknown`: git could not list or search a repository, its answer was not in the form asked for, one line names siblings in more than 2,000 places, or a file whose name a card cannot cite (a backtick or a line feed in it) names a sibling. Its candidates are then not known, and that is never read as "none".
- **What the search cannot see.** A dependency reached through a variable named for the other service's role, a topic or queue name, or a shared table is found by reading, not by `edges`. So is anything behind a name you haven't listed, and anything in a file that is not ASCII-compatible text, UTF-16 for one.

## States
| State | Means | Do |
|---|---|---|
| fresh | Every cited line reads as it did at the stamp, at HEAD. A line that only moved is still fresh, and `stale` says where it went. | Nothing. |
| stale | A cited line changed; or a candidate is not on the card; or a file names a ruled-out sibling that did not when the card was stamped; or a ruled-out sibling goes by other names than it did then; or the card was edited after its stamp. | Read the lines it names, correct the card, `stamp`. |
| broken | `check` would refuse the card, or it cites a file or token that is gone. A renamed file comes with a "moved to" hint. | Fix it, `stamp`. |
| unstamped | Never stamped. | Finish it, `stamp`. |
| unknown | The repository is not cloned, a cited file has uncommitted edits, or git could not read or search it. | Never read it as fresh. |
| no card | You named a repository that has no card. | It has not been examined. |

`stale --fast` reads cited lines only and says so. `stamp` also refuses a card whose cited file is hidden from git status (assume-unchanged or skip-worktree). It changes a card's `checked:` line and its Used by block and nothing else: every other line, the file's mode and its line endings stay as they were, a card with nothing to change is not written, and a card `check` refuses is not written to at all. It writes only into the map folder that was there when it judged the index.

**What a stamp is, and is not.** It is a claim that the cited lines were read and every candidate judged at that commit. It is not a seal: nothing stops a person typing one. And it is not proof that the card is complete, so `stale` can only add work. One limit to keep in mind: an edge is watched from the side that depends. If the API renames the topic that billing consumes, billing's card stays fresh, because the line it cites is in billing.

## Exit codes
| Command | 0 | 1 | 3 |
|---|---|---|---|
| `inventory`, `edges` | always | | |
| `check` | no findings | findings | |
| `stale` | every card fresh | a card is stale, broken or unstamped, or a named repository has no card | nothing worse than unknown |
| `stamp` | every named card written | a card was refused | |

A usage error, or a failure to run, exits 2. `check` ends with what the index and the map hold, for the reply. `stamp` prints `read` before a card it stamps when files newly name a sibling that card rules out, or when such a sibling goes by other names than at the last stamp: stamping says you read where it is named.

## Moving and merging
- Merge before you point. A `CLAUDE.md` with content is folded into `AGENTS.md` first, then replaced by the one-line pointer.
- Find who refers to a file before you move it (`git -C <repo> grep -n <name>`), and fix those references in the same commit.
- Delete nothing. Propose the deletion and let the owner decide.

## The cold walk
Draw five questions from the inventory and the edges, so each has an answer you can check:

1. Where does `<name>` live, and where would you clone it from?
2. What do you read before changing `<name>`?
3. What depends on `<name>`? (its card's Used by, and Told by owner)
4. What does `<name>` depend on? (its card's Depends on)
5. Which repository `<does a job taken from a pointer phrase>`?

The walker's brief, with the root path and the questions filled in:

```
You have no context about this folder. Root: <root>. Start by reading AGENTS.md at that root; it is free.
For each question you may open at most two more files. A file opened for an earlier question counts again.
Read files by path only: no directory listings, no searches, no git, no other commands. Change nothing.
If you cannot answer within that limit, write "not found within the limit".
For each question give the answer, the files you opened in order, and anything in them that made you hesitate.
<the five questions>
```

A wrong answer, or "not found within the limit", is a miss. A hesitation is a hint. Fix the pointer line, the routing rule or the card, then ask again.

## With the ledger
- `track --repo <index name> --branch <branch>` puts the repository and branch on a tracker row. `--repo` also takes a path under the ledger root and stores the index name when the index lists that path.
- The first time a session works in a listed repository the hook adds one line, for example `api: map/api.md is fresh at 8582f9a; depends on auth, billing; used by web; the owner told of 1 more. Open tracker rows in api: W3 doing on feat/rate-limit.` While listed repositories have no card, it ends `; 2 listed repositories have no card yet`, because Used by is only as whole as the map. It reads cited lines only, and it is built from names the index lists, counts and fixed phrases, never from a card's own words.
- When a session starts, the handoff's Freshness list names up to five cards that are stale, broken or unstamped, for repositories on open rows.
- A checkpoint records the head of each open row's repository, up to eight, and the handoff says when one has moved since.
