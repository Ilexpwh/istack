<!-- istack workspace map v1 -->
# Map

One card per repository: `<name>.md`, where `<name>` is the name the root `AGENTS.md` gives it.

- **Depends on** lists the other repositories this one needs. Each line cites the code that shows it: a path inside this repository, a line, and a token on that line.
- **Used by** lists the repositories that need this one. Read it, and Told by owner, before you change what this repository offers to others.
- **Ruled out** lists places that name another repository without depending on it.
- **Told by owner** lists what code can't show: a shared database, a queue, a consumer outside this workspace. Each line sits on the card of the repository that is relied on, unless its words say otherwise.
- `names:` at the top holds what the other repositories call this one.

No card means the repository has not been examined. It does not mean nothing depends on it. While a repository the root `AGENTS.md` lists has no card, every Used by block ends with a line that names it; without that line, every listed repository was examined.

A card is checked against the code, not trusted. The `checked:` line holds the date of the last check, the commit it was checked at, a digest of the cited lines and, on a card that rules something out, a digest of the names it was searched by. If the repository has moved past that commit, the card may be stale: `stale` in the workspace skill's script says which cards still match, and `stamp` dates one after its lines were read again. Don't edit a `checked:` line or a Used by block by hand.
