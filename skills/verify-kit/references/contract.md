# The kit's format

`scripts/check_kit.py` reads this format and nothing looser. `check` prints one line per finding, with the file and the line where it has one. It never repeats a line of a file, and it prints a path only when the path reads as a plain one. The templates in `assets/` already have this shape.

## Layout

```
.verify/
  README.md            how to run and operate the product
  .gitignore           the line `evidence/`; `run/` too, when the kit keeps scratch state there
  features/README.md   the index of journeys and the rules they share
  features/<name>.md   one journey
  helpers/             scripts the kit calls
  evidence/            what drives captured; never committed
  run/                 a launched instance's scratch state; never committed, removed by Cleanup
```

REPO, the first argument of every command, is the folder that holds `.verify/`: a repository's root, or a package's folder inside a repository. Paths in `covers:` start there, and so does every path the script prints. `.verify` and the folders in it must be the repository's own, not links.

Three rules are the same in every file. A block of keys is the lines between a first line that is exactly `---` and the next line that is exactly `---`. A key is read from the one line of the block that starts with it and a colon, as in `covers: notes/search`. The script reads the keys it names and leaves the rest of the block alone, as long as each of its lines is blank, gives a key (letters, digits, dots, dashes and underscores, then a colon), starts with a blank or with `- ` and so belongs to the key above it, or is a comment that starts with `#`. A heading is a line that starts with `## `, after at most three blanks, outside a fenced block; that is the whole rule, so such a line inside a comment or a `<pre>` is a heading too. A section is empty when no line below its heading holds anything but blanks.

## `.verify/README.md`
- It opens with a block of keys that holds these three, each once; other keys are left alone. `kit: 1`. `app:` is the product's short name: 1 to 64 lower-case letters, digits and dashes, the first not a dash; the pointer skill is `verify-<app>`. `instances:` is `one` when two instances cannot run side by side, and `many` otherwise.
- Its headings are exactly these, in this order: `Launch`, `Doctor`, `Drive`, `Evidence`, `Cleanup`, `Helpers`, `Checks`. None is empty.
- It has at most 150 lines. Detail belongs in the journeys' files.
- Its commands are written to run from REPO. The script cannot check that; step 7 of the skill runs each of them once more.
- `Helpers`: every file directly in `.verify/helpers/` is a script: it is executable, and the text `helpers/<file>` stands in this section. Every `helpers/<name>` or `.verify/helpers/<name>` written here begins the name of a script in the folder; a path such as `app/helpers/format.py` is the product's and is not read as one. Code the scripts share goes in a sub-folder of it, which is not read. A file whose name starts with a dot is nobody's script. A script over 64,000 bytes is reported, because it cannot be looked at for markers and secrets.
- `Checks`: a table. It is the row `| Check | Command | Passes when | Files | Locked |` and the rows right below it, up to the first line that does not start with `|`; another table under the heading is not read, and a line inside a fenced block is no row. It has a row named `smoke`, and five cells in every row, the first three of them filled: a name, a command and what passing looks like. Write `\|` for a bar inside a cell. `Files` names the paths a check guards, so a reader can tell whether a change calls for it. `Locked` is `-`, or empty, until someone fixes the check as an acceptance check of a run; then it holds the commit at which that was done, and the check's command and pass condition are not loosened without the owner's word. The `smoke` check is one command that starts what it needs, fails when the product is broken, and cleans up after itself.

What each section has to say is written in `assets/kit-readme.md`.

## `.verify/features/README.md`
- Its headings are exactly, in order: `Baseline`, `Conventions`, `Proof and skips`, `Entry contract`, `Features`. None is empty.
- Under `Features`, exactly one line names each journey's file, as a link of any kind or in plain words, and no line names a `.md` file that is not in the folder. A line names `search.md` when it holds `search.md`, `./search.md`, or a path whose last folder is `features`, such as `.verify/features/search.md` or `../features/search.md`. A path into any other folder, such as `docs/search.md` or `docs/otherfeatures/search.md`, names a file elsewhere and is not counted, and neither is the name in another casing.

## `.verify/features/<name>.md`
- `<name>` is 1 to 64 lower-case letters, digits and dashes, the first not a dash. A `.md` file that is a link, is over 64,000 bytes, or has another kind of name is reported, is not read as a journey, and stands as `broken` in `stale`. Other files and folders there are left alone. At most 200 journeys are read.
- It opens with a block of keys between two lines that are exactly `---`: `feature:` (the file's name without `.md`), `covers:`, and after its first drive `checked:`, each once; other keys are left alone. `stamp` writes into that block and nowhere else, so a closing line with a blank after it is not a closing line.
- `covers:` lists files and folders below REPO, on one line, separated by commas; a path may stand between backticks or quotes. Each is matched as it is written and never as a pattern, so `app/posts/[id]` is a folder's name; a slash at the end changes nothing. A folder covers every committed file under it. The value may be empty. It is one line: a list or an indented line right below it is refused, because it would not be read. It may not be REPO as a whole, an absolute path, a path with `..`, or the kit itself: a journey that covered its own file would be stale the moment it was stamped. Each path must match a committed file, and none may be a submodule or hold one: what lies inside a submodule is not this repository's to vouch for. A journey names at most 100 paths and covers at most 5,000 files.
- What to put in `covers:` is the author's call, and the script cannot check it. Name the code that is this journey's own: its handlers, its storage, its screens. Leave out what every journey passes through, such as the entry point, the router and shared configuration: with those in, every journey goes stale together and the list says nothing. The `smoke` check's `Files` cell is the place for them.
- Its headings are exactly, in order: `Sub-features`, `How to get to it`, `Driving it`, `Gotchas`. None is empty. This is what `check` says of a journey's prose. It is advice: it does not make a journey `broken`, and it holds no stamp back.
- `checked: <date> <commit> sha256:<digest>` is written by `stamp` and by nothing else. A journey without it is a finding: it was never driven.

## Every file of the kit that is read
The two READMEs, each journey's file, each script directly in `helpers/`, and the pointer skill:
- No template marker (`<fill: ...>`) is left in it.
- It holds no secret-shaped string: nothing with the shape of an access key, a token or a private key. A line that names the variable a credential comes from, such as `token=$NOTES_TOKEN`, holds none.

## Around the kit
- `.verify/.gitignore` is a file with the line `evidence/` or `/evidence/`, so the rule travels with the repository; a rule in one machine's own exclude file does not count. With it, git ignores `.verify/evidence/`, and nothing in that folder or in `.verify/run/` is committed or staged.
- `AGENTS.md` beside `.verify/` has exactly one line that starts `- Verification kit: .verify/README.md`. So has `CLAUDE.md` when there is one, unless a line of it, outside a fenced block, is `@AGENTS.md` or `@./AGENTS.md`: a host that reads it then reads the other file too. An empty `CLAUDE.md` is one that needs the line. Either file may be a link that stays inside REPO, and where the two are one file under two names the one line serves both. A file of either name that is there and cannot be read, or is over 400,000 bytes, is a finding.
- No draft of a killed `stamp` lies in `.verify/features/`: a plain file named `.<journey>.md.<number>.draft`. A folder or a link of that name, and a file of any other name, is left alone and is no finding.
- The pointer skill, `.claude/skills/verify-<app>/SKILL.md` beside `.verify/`, is optional: Codex and other hosts find the kit through the line above. When the file is there, its block of keys holds the line `name: verify-<app>`, it names `.verify/README.md`, and it holds no template marker and no secret-shaped string. The rest of its keys are the host's to read.

## What `stale` says

| State | Meaning | What to do |
|---|---|---|
| `fresh` | At HEAD the covered files are as they were at the stamp, in content and in mode. On disk each of them is the committed file, and the covered folders hold no other file that git does not ignore. | Nothing. It is not disproved. It is not proved either. |
| `stale` | A covered file changed since the stamp, or a file was added or removed under a covered folder. Or, on disk, a covered file is edited, replaced or gone, or a covered folder holds a file that is not committed and not ignored. Or the stamp is not the one `stamp` wrote for this journey: `covers:` was edited, the stamp's day or commit was changed by hand, or it was copied from another journey. | Drive it again, then stamp. |
| `unstamped` | It was never stamped. | Drive it, then stamp. |
| `untracked` | `covers:` is empty, so no change can call it stale. | Drive it in every audit. |
| `broken` | The journey's block of keys breaks this format, the file cannot be read as a journey, or a covered path matches no committed file or is a submodule. | Fix the file. `check` says what is wrong. |
| `unknown` | git gave no answer (not a repository, no commit yet, git missing or slow, or its working tree set to another folder), a covered file or folder cannot be read, or a covered file is not checked out here (a sparse checkout). | Treat it as stale. |
| `no file` | A journey was named on the command line and has no file. | Check the name. |

After the journeys, `stale` prints the list an audit drives: every journey that is not fresh, and the three fresh ones with the oldest stamps. It exits 1 when a journey is stale, unstamped, broken or has no file, or when the folder holds more journeys or files than are read; 3 when none is and one is unknown; and 0 otherwise, which is when every journey is fresh or untracked. `check` exits 0 with no finding and 1 with any. It never fails because a journey is stale: a build that turns red on staleness teaches stamping in bulk.

How the disk is compared. The script does not take git's word for which files changed: git can be told to assume a file is unchanged, to skip it, or to trust its size and times. The covered files are listed from HEAD's tree. Each is read from disk and given to git to hash, by its path as an argument, so that nothing in a name is read as anything but a name: first byte for byte, and, when that is not the id HEAD holds, as git would store it, with the repository's own rules for line endings and filters. A file that comes out with HEAD's id neither way counts as edited; so a file committed with CRLF endings is itself, whatever `core.autocrlf` says today. A covered file that can only be reached through a link, as when its folder was swapped for a link to a copy, is not on disk as committed. The covered folders are listed on disk. A folder there that is not committed is asked of git first and is not entered when git ignores it. A file or a link found there that is not committed counts unless git says it ignores it; git is asked about its name as git itself would read it from the folder, which on macOS means with its accents composed. A pipe, a socket or a device is nothing git could hold and is passed over, and so is anything named `.git`. A name in another casing or another spelling of its accents is the committed file only when the folder lists it in place of the committed name, the disk takes the two for one file, and no other name in the folder is that file too: a second name for a committed file (a hard link) is a file of its own. A committed link is compared by where it points; in a repository that checks links out as small files (`core.symlinks` set to false), such a file stands for the link.

## What `stamp` asks

`stamp REPO <name> --evidence <file>` dates one journey. It writes the `checked:` line of that one file, inside its block of keys, and keeps every other byte. The one other thing it does in that folder is remove a draft that an earlier stamp of the same journey left when it was killed: a plain file named `.<journey>.md.<number>.draft`, once it is a minute old. It refuses unless:
- the journey's block of keys is right, and its file holds no template marker and no secret-shaped string;
- the file can be written, and still holds what was read when the command looks at it once more just before replacing it;
- every covered file on disk is the committed one, and no covered folder holds a file that is not committed and not ignored;
- the file, with its stamp, stays within 64,000 bytes;
- `<file>` is a regular file with something in it, inside `.verify/evidence/` or a folder below it, not a link. Any one file the drive wrote will do, such as its transcript. A path that is not absolute is read from the current folder, and then from REPO;
- `<file>` has no second name elsewhere (a hard link);
- `<file>` is newer than every covered file as it lies on disk; for a journey that covers nothing, there is no code to compare it with, so it was written within the last day.

The stamp holds the day, HEAD, and one fingerprint of the journey's name, that day, that commit and the covered files: each path with its mode and the id git gives its content.

## Limits
- A stamp is a claim, not a verdict. It records that evidence newer than the covered code existed when it was written. It cannot prove a drive happened; it makes skipping one a deliberate act. A verdict on a change comes from `prove-it-live` or the verifier.
- `covers:` is the kit author's judgement of which code a journey runs through. Code outside it can break the journey without making it stale. That is why an audit drives the oldest stamps too.
- A fresh clone or a branch switch gives files new times, so evidence from before no longer backs a stamp. Drive again.
- A file git ignores is not seen, whatever it does to the product: local settings, build output. The other way round, a file the product writes into a covered folder while it runs counts as an edit until git is told to ignore it.
- A stamp vouches for content, not for a place or a history. The same journey file over the same covered files reads fresh in a copy of the repository, and after a squash or a rebase that left the covered files as they were.
- An edit to a journey's file that lands in the instant between `stamp`'s last look and its replacement of the file is lost, as it would be to any program that saved the file then.
- `check` reads the kit as it lies on disk. Committing it is step 7 of the skill.
- A path with a comma in it cannot be written in `covers:`. Cover its folder.
- The script consults no file-system monitor and tells git to fetch nothing a partial clone lacks (git 2.45 and later obey; the reason a journey is stale may then name no files). Hashing a file runs whatever filter the repository's own configuration sets for it.
- A change of a file's mode alone, not yet committed, is not seen: the disk is compared by content.
- The covered folders are listed on disk up to 50,000 entries a command, not counting what lies in folders git ignores; past that the answer is `unknown`. Cover less.
- On macOS git composes the accents of the names it reads from a folder, and the script composes a name the same way before it asks git whether the file is ignored. For a few rare letters the two ways of composing differ, and an ignore rule that spells such a name out may then be read the other way.
- An interrupt or a request to end (SIGINT, SIGTERM, SIGHUP) ends a command with 128 plus the signal's number: it prints nothing more and leaves no draft behind, and a signal its caller told it to ignore stays ignored. Before the command has begun its work, in its first instants, such a signal just ends it. A kill that cannot be caught may leave a draft; `check` reports it, and the next stamp of that journey removes it once it is a minute old.
- All git calls of one command together get 20 seconds. Past that the answer is `unknown`. At most 200 lines of findings are printed, with a count of the rest.
