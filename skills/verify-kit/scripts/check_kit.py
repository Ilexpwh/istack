#!/usr/bin/env python3
"""Check a repository's verification kit, say which of its journeys the code has moved under, and date one that
was just driven.

    python3 -I check_kit.py check REPO                            the kit against its format
    python3 -I check_kit.py stale REPO [FEATURE ...]              which journeys must be driven again
    python3 -I check_kit.py stamp REPO FEATURE --evidence FILE    date one journey after driving it

REPO is the folder that holds `.verify/`: a repository's root, or a package folder inside a repository.

A kit records how to start, health-check, operate and clean up one product, and maps its user journeys, one file
each under `.verify/features/`. A journey's file names the code that is the journey's own (`covers:`) and carries
a stamp, `checked: <date> <commit> sha256:<digest>`: the day it was last driven, HEAD on that day, and a
fingerprint of the journey's name, that day, that commit and the covered files as committed. The format is in
`../references/contract.md`.

A stamp is a claim that someone drove the journey against that code. It is never a verdict, and nothing here
gives one. `stale` can only add work: a journey it lists must be driven again, and one it calls fresh is merely
not disproved. `check` reads the format and never fails because a journey is stale.

What `fresh` rests on is looked at here, not taken from `git status`. The covered files are listed from HEAD's
tree. Each one is read from disk and given to git to hash, by its path as an argument: first byte for byte, and
then as git would store it. A file that comes out with the id HEAD holds neither way has changed, whatever git's
index has been told about it. A file that can only be reached through a link is not on disk as committed. The
covered folders are listed on disk, and a file there that is not committed counts unless git says it ignores it.
A covered submodule is refused, because what lies inside one is not this repository's to vouch for.

Only `stamp` writes, and only the `checked:` line of the one file it is given, inside the block of keys that file
opens with, in `.verify/features/`, never through a symbolic link. It reads the file again just before it
replaces it and writes nothing if the file changed. The one other thing it does there is remove a draft that an
earlier stamp of the same journey left when it was killed: a plain file named `.<journey>.md.<number>.draft`,
once it is a minute old. It refuses unless the journey's block of keys is right, the
file holds no template marker and no secret-shaped string, every covered file on disk is the committed one, no
covered folder holds another file, and the evidence is a regular file inside `.verify/evidence/` that was written
after every covered file on disk was last changed. That last rule cannot prove a drive happened; it makes
skipping one a deliberate act instead of an oversight. `stamp` does not judge the prose of a journey: what
`check` says about headings is advice, and never holds a stamp back.

It consults no file-system monitor and tells git to fetch nothing a partial clone lacks. It prints places and
fixed phrases, never the text of a line someone else wrote, and a path only when it reads as a plain one.

Exit codes. check: 0 clean, 1 findings. stale: 1 when a journey is stale, unstamped or broken, or the kit holds
more than is read; 3 when none is and one is unknown; 0 otherwise. stamp: 0 written, 1 refused. Usage errors and a
failure to run: 2. Told to end by an interrupt, SIGTERM or SIGHUP: 128 plus the signal's number, with nothing more
printed and no draft left. All git calls of one command together get 20 seconds; past that they read as no
answer. Python 3.10+, standard library only.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # this script leaves no bytecode beside the scripts it loads

import signal

if __name__ == "__main__" and signal.getsignal(signal.SIGINT) is signal.default_int_handler:
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # until the command begins, an interrupt just ends it: no trace

import argparse
import bisect
from datetime import date
import hashlib
import importlib.util
import itertools
import os
from pathlib import Path
import posixpath
import re
import stat
import time
import unicodedata

HERE = Path(__file__).resolve().parent


def load(name, *parts):
    """A sibling skill's script, loaded by path: `python3 -I` keeps script folders off the import path."""
    path = HERE.parent.parent.joinpath(*parts)
    if not path.is_file():
        sys.stderr.write("check_kit.py needs " + "/".join(parts) + " beside the verify-kit skill: install the "
                         + parts[0] + " skill too\n")
        raise SystemExit(2)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# One hardened writer for every stamped file in the pack: the workspace script's, which loads the cards library.
workspace = load("istack_workspace", "workspace", "scripts", "workspace.py")
cards = workspace.cards

KIT = ".verify"
README_H2 = ("Launch", "Doctor", "Drive", "Evidence", "Cleanup", "Helpers", "Checks")
INDEX_H2 = ("Baseline", "Conventions", "Proof and skips", "Entry contract", "Features")
FEATURE_H2 = ("Sub-features", "How to get to it", "Driving it", "Gotchas")
CHECKS_HEADER = ("Check", "Command", "Passes when", "Files", "Locked")
NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
STAMP = re.compile(r"(?P<date>\d{4}-\d{2}-\d{2}) (?P<commit>[0-9a-f]{7,40}) sha256:(?P<digest>[0-9a-f]{12})")
# Anything on a line of the index that reads as a path to a Markdown file; `md_names` says which file it names.
PATHISH = re.compile(r"[A-Za-z0-9._~/+%-]*\.md(?![A-Za-z0-9_/-]|\.[A-Za-z0-9])")
# What a stamp that was killed leaves beside a journey's file: its draft, and nothing else has that shape.
DRAFT = re.compile(r"\.([a-z0-9][a-z0-9-]{0,63})\.md\.\d{1,10}\.draft")
# A helper as the README writes it: `helpers/x` or `.verify/helpers/x`, not `app/helpers/x`.
HELPER = re.compile(r"(?:(?<![A-Za-z0-9_./-])|(?<=\.verify/))helpers/([A-Za-z0-9_][A-Za-z0-9._-]{0,80})(?![A-Za-z0-9._/-])")
HEADING = re.compile(r" {0,3}## +(.*)")
KEY_LINE = re.compile(r"([A-Za-z0-9_.-]+)[ \t]*:(?:[ \t](.*))?")  # `key: value` or `key:`, the key at the line's start
FENCE = re.compile(r"(`{3,}|~{3,})")
SECRET = re.compile(cards.TOKEN_SHAPES)  # what a credential looks like; a line that names a variable holds none
MARKER = "<fill:"  # what the kit's templates put where a fact goes: a file that still holds it is not finished
POINTER = "- Verification kit: " + KIT + "/README.md"
IMPORTS = ("@AGENTS.md", "@./AGENTS.md")
IGNORED = ("evidence/", "/evidence/")
BOM = b"\xef\xbb\xbf"
README_LINES, FILE_BYTES, FEATURES, ENTRIES, COVERED, COVERS, SHOWN, PRINTED, BUDGET, DAY = 150, 64_000, 200, 2000, 5000, 100, 3, 200, 20, 86400
WALK, LINKS, BESIDE = 50_000, 500, 400_000  # entries listed under covered folders; covered links; bytes of AGENTS.md


def git(repo, *args, **how):
    """git as the cards library runs it, and with no file-system monitor: a check reads the working tree itself,
    starts nothing and leaves nothing behind."""
    return cards.git(repo, "-c", "core.fsmonitor=false", *args, **how)


def decode(raw):
    """A file's bytes as text, the way `cards.read` gives it: without a byte-order mark, odd bytes replaced."""
    return (raw[len(BOM):] if raw.startswith(BOM) else raw).decode("utf-8", errors="replace")


def block(rows):
    """Where the block of keys a file opens with ends: the index of its closing line, or None. Both of its lines
    are exactly `---`, so `check` and `stamp` can never disagree about where the block is."""
    if not rows or rows[0] != "---":
        return None
    return next((index for index in range(1, len(rows)) if rows[index] == "---"), None)


def key_of(row):
    """The key a line of a block of keys gives, or None: letters, digits, dots, dashes and underscores at the very
    start of the line, then a colon."""
    match = KEY_LINE.fullmatch(row)
    return match.group(1) if match else None


def front(text, wanted):
    """(keys, lines below, the number of the first of them, problems) of a file that opens with a block of keys
    between two `---` lines. Only the keys in `wanted` are read, each from its one line. The rest of the block is
    left alone as long as it reads as keys: a line of it is blank, gives a key, starts with a blank or with `- `
    and so belongs to the key above it, or is a comment that starts with `#`."""
    rows = cards.lines(text)
    close = block(rows)
    if close is None:
        return {}, rows, 1, ["line 1: the file must open with a block of keys between two lines that are exactly `---`"]
    keys, problems = {}, []
    for number, row in enumerate(rows[1:close], 2):
        name = key_of(row)
        if name is None:
            if row.strip() and row[0] not in " \t#" and row != "-" and not row.startswith("- "):
                problems.append(f"line {number}: not a `key: value` line")
        elif name in wanted:
            if name in keys:
                problems.append(f"line {number}: a key is given a second time")
            else:
                keys[name] = (KEY_LINE.fullmatch(row).group(2) or "").strip()
    return keys, rows[close + 1:], close + 2, problems


def with_stamp(raw, line):
    """A journey file's bytes with `checked: <line>` as the last key of its block, and every other byte as it was:
    a byte-order mark, each line's own ending, and whatever stands below the block. None when the file does not
    open with such a block."""
    mark = BOM if raw.startswith(BOM) else b""
    rows = raw[len(mark):].decode("utf-8", errors="surrogateescape").split("\n")  # each row keeps its own "\r"
    bare = [row[:-1] if row.endswith("\r") else row for row in rows]
    close = block(bare)
    if close is None:
        return None
    kept = [row for row, plain_row in zip(rows[1:close], bare[1:close]) if key_of(plain_row) != "checked"]
    ending = "\r" if rows[0].endswith("\r") else ""
    return mark + "\n".join([rows[0], *kept, "checked: " + line + ending, *rows[close:]]).encode("utf-8", errors="surrogateescape")


def fenced(rows):
    """(line number, line, whether it stands inside a fenced block) for numbered lines. A fence opens with three
    or more backticks or tildes and closes with a line of at least as many of the same; a line of code between
    backticks, all on one line, opens nothing."""
    fence = None
    for number, row in rows:
        stripped = row.strip()
        if fence is not None:
            yield number, row, True
            if stripped and set(stripped) == {fence[0]} and len(stripped) >= len(fence):
                fence = None
            continue
        mark = FENCE.match(stripped)
        if mark and not (mark.group(1)[0] == "`" and "`" in stripped[mark.end():]):
            fence = mark.group(1)
            yield number, row, True
        else:
            yield number, row, False


def sections(rows, first=1):
    """[(heading, its line number, [(line number, line) below it])] for every `## ` heading. The rule is a plain
    one, so that what it finds can be said in one sentence: a line that starts with `## `, after at most three
    blanks, is a heading unless it stands inside a fenced block. Nothing else is understood: such a line inside a
    comment or a `<pre>` is a heading too."""
    found = []
    for number, row, inside in fenced(enumerate(rows, first)):
        heading = None if inside else HEADING.fullmatch(row)
        if heading:
            found.append((heading.group(1).strip().rstrip("#").strip(), number, []))
        elif found:
            found[-1][2].append((number, row))
    return found


def at(label, finding):
    """A finding with its file in front: `file:12: ...` for one that names a line, `file: ...` for any other."""
    match = re.match(r"line (\d+): ", finding)
    return f"{label}:{match.group(1)}: {finding[match.end():]}" if match else f"{label}: {finding}"


def headings(found, wanted):
    """Findings about a file's `## ` headings: exactly the wanted ones, in order, each with a line that is not
    blank below it."""
    if tuple(heading for heading, _, _ in found) != wanted:
        return ["its `## ` headings must be, in this order and with no others: " + ", ".join(wanted)]
    return [f"line {number}: nothing is written under `## {heading}`" for heading, number, below in found
            if not any(row.strip() for _, row in below)]


def cells(row):
    """The cells of one table row, split where GitHub splits them: at each `|` that no backslash stands before.
    The bar that opens the row and the one that closes it are not cells."""
    text = row.strip()
    text = text[1:] if text.startswith("|") else text
    text = text[:-1] if text.endswith("|") and not text.endswith("\\|") else text
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", text)]


def plain(text, limit=5):
    """Findings about what no kit file may hold: a template's marker left in place, or a secret-shaped string.
    Each is given by its line number; the line is never repeated."""
    problems = []
    for number, row in enumerate(cards.lines(text), 1):
        if MARKER in row:
            problems.append(f"line {number}: a template's `{MARKER} ...>` marker is still here; write the fact in its place")
        if SECRET.search(row):
            problems.append(f"line {number}: holds a secret-shaped string; name the variable it comes from instead")
    return problems[:limit] + ([f"and {len(problems) - limit} more such lines"] if len(problems) > limit else [])


def cover_paths(written):
    """(paths, problem) from a `covers:` value: files and folders below REPO, separated by commas, each matched
    as it is written and never as a pattern (`app/posts/[id]` is a folder's name). A path that leaves REPO, REPO
    as a whole, and the kit itself are refused: a journey that covers everything is stale after every commit, and
    one that covers its own file is stale the moment it is stamped."""
    paths = []
    for part in written.split(","):
        part = part.strip().strip("`\"'").strip()  # a path may be written between backticks or quotes
        if not part:
            continue
        clean = posixpath.normpath(part)  # `./x`, `x//y` and `x/` are all `x`
        if (clean in (".", "/") or part.startswith(("/", "~")) or "\0" in part or ".." in part.split("/")
                or MARKER in part or len(part) > 300):
            return [], ("`covers:` must name files and folders below this one: not all of it, not a path that "
                        "leaves it, and not a template's marker")
        if clean == KIT or clean.startswith(KIT + "/"):
            return [], "`covers:` names the kit itself; it names the product's code, which the journey runs through"
        paths.append(clean)
    if len(paths) > COVERS:
        return [], f"`covers:` names {len(paths)} paths; name folders, {COVERS} paths at most"
    return list(dict.fromkeys(paths)), None


def feature(text, stem):
    """One journey's file, read: {"name", "covers", "checked", "problems", "format"}. `problems` are what `stale`
    and `stamp` need right: the block of keys, `feature:`, `covers:` and the shape of a stamp. `format` is what
    only `check` reports: the headings. `checked` is the stamp's parts or None."""
    keys, body, first, problems = front(text, ("feature", "covers", "checked"))
    item = {"name": stem, "covers": [], "checked": None, "problems": problems, "format": []}
    if not problems:
        if keys.get("feature") != stem:
            problems.append("its `feature:` must be the file's own name without `.md`")
        if "covers" not in keys:
            problems.append("it has no `covers:` line; leave the value empty for a journey that tracks no code")
        else:
            item["covers"], wrong = cover_paths(keys["covers"])
            inner = cards.lines(text)[1:first - 2]
            spot = next(index for index, row in enumerate(inner) if key_of(row) == "covers")
            after = next((row for row in inner[spot + 1:] if row.strip()), "")
            if after[:1].isspace() or after == "-" or after.startswith("- "):  # a list or a carried-over value is not read
                wrong = wrong or ("`covers:` is one line of paths with commas between them; what is written on the lines "
                                  "below it would not be read")
            if wrong:
                problems.append(wrong)
        if "checked" in keys:
            match = STAMP.fullmatch(keys["checked"])
            if match:
                item["checked"] = match.groupdict()
            else:
                problems.append("its `checked:` line is not one `stamp` wrote; remove it and stamp again after a drive")
        item["format"] = headings(sections(body, first), FEATURE_H2)
    return item


def folder(path, repo):
    """Whether a kit folder can be used: a real folder, not a link, inside REPO."""
    return cards.there(path, "dir") and not cards.linked(path) and cards.within(repo, path)


def read_kit(repo):
    """What the kit holds: {"dir", "features_dir", "features_id", "usable", "features": {name: item}, "odd":
    [(file name, why)], "drafts", "over"}. `features_id` is what the features folder is on disk now, so that a
    stamp is written into that folder and no other. `usable` is whether `.verify/features` is a folder of the
    kit's own. A `.md` file there that cannot be read as a journey goes under `odd` with the reason; a folder is
    left alone; `drafts` counts the plain files that have the shape of what a killed `stamp` leaves; `over` says
    the folder holds more than is read. A file's name is judged before the file is opened."""
    kit = repo / KIT
    features = kit / "features"
    found = {"dir": kit, "features_dir": features, "features_id": None, "usable": False, "features": {}, "odd": [],
             "drafts": 0, "over": False}
    if not folder(kit, repo) or not folder(features, repo):
        return found
    found["usable"], found["features_id"] = True, cards.ident(features)
    try:
        with os.scandir(features) as entries:
            names = sorted(itertools.islice(((entry.name, entry.is_dir(follow_symlinks=False), entry.is_file(follow_symlinks=False))
                                             for entry in entries), ENTRIES + 1))
    except (OSError, ValueError):
        found["usable"] = False
        return found
    if len(names) > ENTRIES:
        found["over"], names = True, names[:ENTRIES]
    for name, is_folder, is_file in names:
        if is_file and DRAFT.fullmatch(name):
            found["drafts"] += 1
        if is_folder or not name.endswith(".md") or name == "README.md":
            continue
        stem = name[:-3]
        if not NAME.fullmatch(stem):
            found["odd"].append((name, "its name must be 1 to 64 lower-case letters, digits and dashes, and not start with a dash"))
        elif len(found["features"]) >= FEATURES:
            found["over"] = True
            break
        else:
            text = None if cards.linked(features / name) else cards.read(features / name, FILE_BYTES)
            if text is None:
                found["odd"].append((name, f"it is a link, cannot be read, or is over {FILE_BYTES:,} bytes"))
            else:
                found["features"][stem] = {**feature(text, stem), "text": text}
    return found


def committed(repo):
    """What is committed under REPO at HEAD: ({path: (mode, kind, id)}, the paths in order, HEAD's id, REPO's own
    path inside the repository), or four times None when git gave no answer: REPO is not in a repository, has no
    commit yet, git is missing or slow, or the working tree git would look at is not this folder (`core.worktree`
    can point elsewhere)."""
    nothing = (None, None, None, None)
    head = git(repo, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    where = git(repo, "rev-parse", "--show-toplevel", "--show-prefix") if head else None
    if where is None or not re.fullmatch(rb"[0-9a-f]{40,64}\s*", head):
        return nothing
    top, _, prefix = where.decode("utf-8", errors="surrogateescape").partition("\n")
    prefix, here = prefix.strip("\n"), cards.ident(repo)
    if here is None or cards.ident(Path(top) / prefix) != here:
        return nothing
    raw = git(repo, "ls-tree", "-r", "-z", "HEAD", timeout=20)
    if raw is None:
        return nothing
    files = {}
    for entry in raw.split(b"\0"):
        about, tab, path = entry.partition(b"\t")
        parts = about.split()
        if tab and len(parts) == 3:
            files[path.decode("utf-8", errors="surrogateescape")] = tuple(part.decode("ascii", "replace") for part in parts)
    return files, sorted(files), head.decode("ascii").strip(), prefix


def below(order, cover):
    """The paths in an ordered list that lie under a folder."""
    return order[bisect.bisect_left(order, cover + "/"):bisect.bisect_left(order, cover + "0")]  # "0" follows "/"


def covered(item, tree):
    """(the committed files a journey covers, the `covers:` paths that match none). A path covers the file of
    that name and every file under the folder of that name."""
    files, order = tree[0], tree[1]
    hits, missing = set(), []
    for cover in item["covers"]:
        under = below(order, cover)
        if cover in files:
            hits.add(cover)
        hits.update(under)
        if cover not in files and not under:
            missing.append(cover)
    return sorted(hits), missing


def fingerprint(name, day, commit, paths, files):
    """One fingerprint of a stamp: the journey it is on, its day and commit as written, and each covered file as
    committed, with its mode and the id git gives its content. A stamp copied to another journey, or with its day
    changed by hand, does not carry the fingerprint of what it says."""
    listed = "\n".join([name, day, commit, *("\0".join((path, files[path][0], files[path][2])) for path in paths)])
    return hashlib.sha256(listed.encode("utf-8", errors="surrogateescape")).hexdigest()[:12]


def some(paths):
    """A few paths, fit to print."""
    return ", ".join(cards.shown(path) for path in paths[:SHOWN]) + (f" and {len(paths) - SHOWN} more" if len(paths) > SHOWN else "")


def rows_of(raw):
    return [row for row in (raw or b"").decode("utf-8", errors="surrogateescape").split("\0") if row]


def plain_links(repo):
    """Whether this repository checks links out as small files that hold the link's target (`core.symlinks` set to
    false, as on a disk that has no links)."""
    return (git(repo, "config", "--bool", "core.symlinks") or b"").strip() == b"false"


def chunks(paths, most=1000, room=100_000):
    """Paths a few at a time, so that a command line stays well within what a system takes."""
    chunk, size = [], 0
    for path in paths:
        weight = len(path.encode("utf-8", errors="surrogateescape")) + 1
        if chunk and (len(chunk) >= most or size + weight > room):
            yield chunk
            chunk, size = [], 0
        chunk.append(path)
        size += weight
    if chunk:
        yield chunk


def hashed(repo, paths, raw=False):
    """{path: the id git gives the file as it lies on disk}, or None when git gave no answer: byte for byte with
    `raw`, and otherwise as git would store it, with the repository's rules for line endings and filters applied.
    The paths go to git as arguments, so that nothing in a name is read as quoting, as an option or as the end of
    a line."""
    ids = {}
    for chunk in chunks(paths):
        answer = git(repo, "hash-object", *(["--no-filters"] if raw else []), "--", *chunk, timeout=BUDGET)
        found = (answer or b"").decode("ascii", "replace").split()
        if answer is None or len(found) != len(chunk):
            return None
        ids.update(zip(chunk, found))
    return ids


def composes(repo):
    """Whether git composes the accents of the names it reads from a folder here: on macOS with
    `core.precomposeunicode` set, as git sets it on a disk that takes either spelling for the other."""
    return sys.platform == "darwin" and (git(repo, "config", "--bool", "core.precomposeunicode") or b"").strip() == b"true"


def ignored(repo, paths, compose):
    """Those of some paths below REPO that git ignores, or None when git gave no answer. `./` goes in front of
    each, so that none is read as anything but a path. With `compose`, each is asked as git itself would read
    its name from the folder: with its accents composed."""
    asked = {}
    for path in paths:
        asked.setdefault("./" + (unicodedata.normalize("NFC", path) if compose else path), []).append(path)
    answer = git(repo, "check-ignore", "-z", "--stdin", ok=(0, 1), timeout=BUDGET,
                 data="".join(form + "\0" for form in asked).encode("utf-8", errors="surrogateescape"))
    return None if answer is None else {path for form in rows_of(answer) for path in asked.get(form, ())}


def through_link(repo, path, known):
    """Whether a path below REPO passes through a link on its way to its last part. git does not follow a link to
    reach a file it tracks, and neither does this: a folder swapped for a link to a copy holds none of the
    committed files. `known` remembers what each folder was."""
    current = ""
    for part in path.split("/")[:-1]:
        current = current + "/" + part if current else part
        if current not in known:
            try:
                known[current] = stat.S_ISLNK(os.lstat(repo / current).st_mode)
            except (OSError, ValueError):
                known[current] = False
        if known[current]:
            return True
    return False


def other_spellings(place, here, listed):
    """{a name a folder lists: the committed name it stands for}, for a disk that takes one casing, or one way of
    writing an accent, for another. A listed name stands for a committed one only when the folder does not list
    the committed name itself, the disk takes that name for this very file, and no other listed name is that file
    too: a second name for a committed file (a hard link) is a file of its own."""
    names = {name for name, _, _, _ in listed}
    absent = {}
    for child in here:
        if child not in names:
            try:
                found = os.lstat(place / child)
            except (OSError, ValueError):
                continue
            absent.setdefault((found.st_dev, found.st_ino), []).append(child)
    claims = {}
    for name, _, _, entry in listed if absent else ():
        if name not in here:
            try:
                found = entry.stat(follow_symlinks=False)
            except (OSError, ValueError):
                continue
            if (found.st_dev, found.st_ino) in absent:
                claims.setdefault((found.st_dev, found.st_ino), []).append(name)
    return {found[0]: absent[key][0] for key, found in claims.items() if len(found) == 1 and len(absent[key]) == 1}


def on_disk(repo, tree, items):
    """How the files some journeys cover lie on disk, against what is committed: {"changed", "missing", "sparse",
    "unreadable": sets of paths, "extra": an ordered list of paths}, or a sentence that says why it could not be
    told. Nothing here is taken from git's index, which can be told to look away.

    changed: a covered file that is neither byte for byte the committed one nor what git would store as it; or a
    link that points elsewhere; or something other than a file where a file is committed. missing: a covered file
    that is not on disk, or lies beyond a link. sparse: those of the missing that git was told to leave out of the
    checkout. unreadable: a covered file or folder that could not be looked at. extra: a file or link in a covered
    folder that is not committed and that git does not ignore. A folder that is not committed is asked of git
    before it is entered, and is not entered when git ignores it. A pipe, a socket or a device is nothing git
    could hold, and neither is anything named `.git`."""
    files, order = tree[0], tree[1]
    paths, folders = set(), set()
    for item in items:
        for cover in item["covers"]:
            under = below(order, cover)
            paths.update(under)
            if cover in files:
                paths.add(cover)
            if under:
                folders.add(cover)
    changed, missing, unreadable, regular, links, linked, small = set(), set(), set(), [], [], {}, []
    for path in sorted(paths):
        mode, kind, _ = files[path]
        if kind != "blob":
            continue
        if through_link(repo, path, linked):
            missing.add(path)
            continue
        try:
            entry = os.lstat(repo / path)
        except (FileNotFoundError, NotADirectoryError):
            missing.add(path)
            continue
        except (OSError, ValueError):
            unreadable.add(path)
            continue
        if mode == "120000":  # a link; where the repository checks links out as small files, such a file stands for it
            if stat.S_ISREG(entry.st_mode) and entry.st_size <= 8192 and not small:
                small.append(plain_links(repo))
            if stat.S_ISLNK(entry.st_mode) or (stat.S_ISREG(entry.st_mode) and entry.st_size <= 8192 and small[0]):
                links.append(path)
            else:
                changed.add(path)
        elif not stat.S_ISREG(entry.st_mode):
            changed.add(path)
        elif not os.access(repo / path, os.R_OK):
            unreadable.add(path)
        else:
            regular.append(path)
    if len(links) > LINKS:
        return f"more than {LINKS} links are covered; cover less"
    # First byte for byte: a file committed with CRLF endings is itself, whatever git would make of it today. Then,
    # for the files that differ, as git would store them: a checkout may have rewritten line endings or run a filter.
    exact = hashed(repo, regular, raw=True)
    differ = [path for path in regular if exact is not None and exact[path] != files[path][2]]
    stored = hashed(repo, differ)
    if exact is None or stored is None:
        return "git could not read the covered files as it would store them"
    changed.update(path for path in differ if stored[path] != files[path][2])
    for path in links:
        try:
            where = repo / path
            answer = git(repo, "hash-object", "--stdin",
                         data=os.fsencode(os.readlink(where)) if where.is_symlink() else where.read_bytes())
        except (OSError, ValueError):
            answer = b""
        if answer is None:
            return "git could not read the covered links as it would store them"
        if answer.decode("ascii", "replace").strip() != files[path][2]:
            changed.add(path)
    tops, kids = set(), {}  # the covered folders that lie in no other, and what is committed in each folder below them
    for top in sorted(folders):  # a folder comes before the folders in it
        parts = top.split("/")
        if any("/".join(parts[:end]) in tops for end in range(1, len(parts))):
            continue
        tops.add(top)
        for path in below(order, top):
            names = path.split("/")
            for depth in range(len(parts), len(names)):
                kids.setdefault("/".join(names[:depth]), {})[names[depth]] = depth < len(names) - 1
    level, candidates, seen, compose = [top for top in sorted(tops) if not through_link(repo, top + "/.", linked)], set(), 0, []
    no_answer = "git did not say which files in the covered folders it ignores"
    while level:  # one level of folders at a time, so that git is asked about a whole level's folders at once
        deeper, strange = [], []
        for current in level:
            try:
                with os.scandir(repo / current) as entries:
                    listed = [(entry.name, entry.is_dir(follow_symlinks=False),
                               entry.is_file(follow_symlinks=False) or entry.is_symlink(), entry) for entry in entries]
            except (FileNotFoundError, NotADirectoryError):
                continue  # the folder is gone, and its files are among the missing
            except (OSError, ValueError):
                unreadable.add(current)
                continue
            seen += len(listed)
            if seen > WALK:
                return f"the covered folders hold more than {WALK:,} files on disk; cover less"
            here = kids.get(current, {})
            spelled = other_spellings(repo / current, here, listed)
            for name, is_folder, holdable, _ in listed:
                known = name if name in here else spelled.get(name)
                if name == ".git":
                    continue
                if known is not None:
                    if is_folder and here[known]:
                        deeper.append(current + "/" + known)
                elif is_folder:
                    strange.append(current + "/" + name)
                elif holdable:
                    candidates.add(current + "/" + name)
        if strange:
            compose = compose or [composes(repo)]
            out = ignored(repo, strange, compose[0])
            if out is None:
                return no_answer
            deeper.extend(path for path in strange if path not in out)
        level = deeper
    extra = []
    if candidates:
        out = ignored(repo, sorted(candidates), (compose or [composes(repo)])[0])
        if out is None:
            return no_answer
        extra = sorted(candidates - out)
    sparse = set()
    if missing:
        answer = git(repo, "--literal-pathspecs", "ls-files", "-v", "-z", "--", *sorted(missing)[:1000])
        sparse = {row[2:] for row in rows_of(answer) if row[:1] == "S"}
    return {"changed": changed, "missing": missing, "sparse": sparse, "unreadable": unreadable, "extra": extra}


def before_disk(repo, item, tree, strict=False):
    """How one journey stands as far as its own file and HEAD's tree can say: {"state", "why", "files", "head"}.
    The state `disk` means nothing is wrong so far, and what remains is how the covered files lie on disk."""
    files, head = tree[0], tree[2]
    result = {"state": "unknown", "why": "", "files": [], "head": head}
    if item["problems"]:
        return {**result, "state": "broken", "why": item["problems"][0]}
    if files is None:
        return {**result, "why": "git gave no answer here: not a repository, no commit yet, git missing or slow, or its "
                                 "working tree is another folder"}
    paths, missing = covered(item, tree)
    if missing:
        return {**result, "state": "broken", "why": "covers " + some(missing) + ", which is no committed file or folder"}
    modules = [path for path in paths if files[path][1] == "commit"]
    if modules:
        return {**result, "state": "broken", "why": "covers a submodule, " + some(modules) + ": what lies inside one is not "
                                                    "this repository's to vouch for, so cover this repository's own code"}
    if len(paths) > COVERED:
        return {**result, "state": "broken", "why": f"covers {len(paths)} committed files; name the folders that are the "
                                                    f"journey's own, {COVERED} files at most"}
    result["files"] = paths
    if not item["covers"]:
        return {**result, "state": "ready" if strict else "untracked",
                "why": "covers nothing, so no change can call it stale: drive it in every audit"}
    stamped = item["checked"]
    if not strict:
        if stamped is None:
            return {**result, "state": "unstamped", "why": "never driven and stamped"}
        if stamped["digest"] != fingerprint(item["name"], stamped["date"], stamped["commit"], paths, files):
            commit = stamped["commit"]
            touched = git(repo, "--literal-pathspecs", "diff", "--relative", "--name-only", "-z", commit, "HEAD", "--",
                          *item["covers"])
            changed = rows_of(touched)
            if touched is None:
                why = (f"its stamp does not match the covered files as committed, and its commit ({commit[:7]}) cannot be "
                       "read in this repository")
            elif changed:
                why = f"covered files changed since {commit[:7]}: " + some(changed)
            else:
                why = "its stamp is not the one `stamp` wrote for this journey, this day and these covered files"
            return {**result, "state": "stale", "why": why}
    return {**result, "state": "disk"}


def after_disk(result, item, disk, strict=False):
    """How a journey stands once its covered files were looked at on disk. Fresh, or `ready` for a stamp, only
    when every covered file is the committed one and no covered folder holds another file."""
    if isinstance(disk, str):
        return {**result, "state": "unknown", "why": disk}
    mine, covers = set(result["files"]), item["covers"]
    inside = lambda path: path in mine or any(path == cover or path.startswith(cover + "/") for cover in covers)
    blocked = sorted(path for path in disk["unreadable"] if inside(path))
    if blocked:
        return {**result, "state": "unknown", "why": some(blocked) + " cannot be read on disk, so the journey cannot be vouched for"}
    extra = [path for cover in covers for path in below(disk["extra"], cover)]
    gone = mine & disk["missing"]
    edited = sorted((mine & disk["changed"]) | (gone - disk["sparse"]) | set(extra))
    if edited:
        return {**result, "state": "dirty" if strict else "stale", "why": "uncommitted edits in " + some(edited)
                + (": commit them first, so the stamp names the code that was driven" if strict else "")}
    away = sorted(gone & disk["sparse"])
    if away:
        return {**result, "state": "unknown", "why": some(away) + " is not checked out here (a sparse checkout), so the "
                                                     "journey cannot be vouched for"}
    if strict:
        return {**result, "state": "ready"}
    stamped = item["checked"]
    return {**result, "state": "fresh", "why": f"{len(mine)} file(s), stamped {stamped['date']} at {stamped['commit'][:7]}"}


def judge(repo, item, tree, strict=False):
    """How one journey stands against the code at HEAD and on disk: {"state", "why", "files", "head"}.

    States: fresh, stale (a covered file changed since the stamp, or is not on disk as committed, or the stamp
    does not carry the fingerprint of what it says), unstamped, untracked (it covers nothing, so nothing can ever
    call it stale), broken (its block of keys is wrong, or a covered path is no committed file, or is a
    submodule) and unknown (git gave no answer, or a covered file could not be read or is not checked out).
    Unknown is never fresh. With strict, which is what `stamp` asks, the state is `ready` when the covered files
    on disk are the committed ones, and the stamp the file may already carry is not looked at."""
    result = before_disk(repo, item, tree, strict)
    return after_disk(result, item, on_disk(repo, tree, [item]), strict) if result["state"] == "disk" else result


def stand(repo, only=()):
    """{journey: how it stands} for the kit under REPO, or for the named journeys alone, and the kit as read. A
    `.md` file that cannot be read as a journey stands as broken under its file name: it never drops out of the
    list. A name with no file of its own stands as `no file`. The disk is looked at once, for every journey whose
    stamp still matches what is committed."""
    kit = read_kit(repo)
    tree = committed(repo)
    wanted = {name: item for name, item in kit["features"].items() if not only or name in only}
    result = {name: before_disk(repo, item, tree) for name, item in wanted.items()}
    asked = [wanted[name] for name, found in result.items() if found["state"] == "disk"]
    disk = on_disk(repo, tree, asked) if asked else None
    for name, found in result.items():
        if found["state"] == "disk":
            result[name] = after_disk(found, wanted[name], disk)
    for name, why in kit["odd"]:
        if not only or name in only or name[:-3] in only:
            result[cards.shown(name)] = {"state": "broken", "why": why, "files": [], "head": tree[2]}
    for name in only:
        if name not in result and cards.shown(name + ".md") not in result:
            result[cards.shown(name)] = {"state": "no file", "why": "no journey of that name under " + KIT + "/features",
                                         "files": [], "head": tree[2]}
    return result, kit


def audit_list(result, kit):
    """The journeys an audit drives unless it is told to drive all: every one that is not fresh, and the three
    fresh ones whose stamps are oldest."""
    due = [name for name, item in sorted(result.items()) if item["state"] != "fresh"]
    fresh = sorted((kit["features"][name]["checked"]["date"], name) for name, item in result.items() if item["state"] == "fresh")
    return due, [name for _, name in fresh[:3]]


def helper_findings(kit_dir, repo, section):
    """Findings about `.verify/helpers/`: every script directly in it can be executed, is named under `## Helpers`
    by its path and holds no marker and no secret-shaped string, and every helper named there exists. A file
    whose name starts with a dot is nobody's script, and a path into a sub-folder names shared code."""
    helpers, problems = kit_dir / "helpers", []
    written = "\n".join(row for _, row in section)
    present = set()
    if cards.there(helpers) or cards.linked(helpers):
        if not folder(helpers, repo):
            return [KIT + "/helpers: must be a folder of the kit's own, not a link"]
        try:
            with os.scandir(helpers) as entries:
                listed = sorted(itertools.islice((entry.name for entry in entries), 201))
        except (OSError, ValueError):
            listed = []
        if len(listed) > 200:
            problems.append(KIT + "/helpers: holds more than 200 files; the rest are not read")
        for name in listed[:200]:
            try:
                entry = os.lstat(helpers / name)
            except (OSError, ValueError):
                continue
            if name.startswith(".") or not stat.S_ISREG(entry.st_mode):
                continue
            present.add(name)
            label = KIT + "/helpers/" + cards.shown(name)
            if not entry.st_mode & 0o111:
                problems.append(label + ": is not executable (chmod +x)")
            if "helpers/" + name not in written:
                problems.append(label + ": is not named under `## Helpers` with how to call it")
            text = cards.read(helpers / name, FILE_BYTES)
            if text is None:
                problems.append(label + f": cannot be read, or is over {FILE_BYTES:,} bytes, so it was not looked at for "
                                        "markers and secrets")
            problems.extend(at(label, finding) for finding in plain(text or ""))
    # A name is read off the section only as far as plain letters go; it is called missing when no script begins so.
    named = {name.rstrip("._-") for name in HELPER.findall(written)}
    absent = KIT + "/README.md: the Helpers section names helpers/"
    problems.extend(absent + cards.shown(name) + ", which is not a file there" for name in sorted(named)
                    if not any(script.startswith(name) for script in present))
    return problems


def checks_findings(section):
    """Findings about the table under `## Checks`: the exact header, five cells a row with a name, a command and
    a pass condition in the first three, a `smoke` row, and a `Locked` cell that is empty, a dash or a commit. The
    table is the header's row and the rows right below it, up to the first line that does not start with `|`. A
    line inside a fenced block is no row, and another table under the heading is not this one."""
    rows = [(number, row) for number, row, inside in fenced(section) if not inside]
    label = KIT + "/README.md"
    start = next((index for index, (_, row) in enumerate(rows)
                  if row.strip().startswith("|") and tuple(cells(row)) == CHECKS_HEADER), None)
    if start is None:
        return [label + ": the table under `## Checks` must open with the row | " + " | ".join(CHECKS_HEADER) + " |"]
    table = []
    for number, row in rows[start + 1:]:
        if not row.strip().startswith("|"):
            break
        if not all(re.fullmatch(r":?-+:?", cell) for cell in cells(row)):
            table.append((number, cells(row)))
    problems = []
    for number, row in table:
        if len(row) != len(CHECKS_HEADER):
            problems.append(f"{label}:{number}: a check's row needs {len(CHECKS_HEADER)} cells (write `\\|` for a bar inside one)")
        elif not all(row[:3]):
            problems.append(f"{label}:{number}: a check needs a name, a command and what passing looks like")
        elif not re.fullmatch(r"-?|`?[0-9a-f]{7,64}`?", row[4]):
            problems.append(f"{label}:{number}: `Locked` holds a commit, a dash or nothing")
    if not any(row and row[0].strip("`") == "smoke" for _, row in table):
        problems.append(label + ": the table under `## Checks` has no `smoke` row")
    return problems


def beside(repo, name):
    """The text of `AGENTS.md` or `CLAUDE.md` beside the kit, or None. A link is read only when it stays inside
    REPO: many repositories keep one of the two as a link to the other."""
    path = repo / name
    if cards.linked(path) and not cards.within(repo, path):
        return None
    return cards.read(path, BESIDE)


def pointer_findings(repo):
    """Findings about the one line that leads an agent to the kit: in `AGENTS.md` beside it, and in `CLAUDE.md`
    too when there is one, unless a line of that file, outside a fenced block, imports the other. An empty
    `CLAUDE.md` is one that needs the line. Where the two are one file under two names, the one line serves
    both."""
    problems, places = [], ["AGENTS.md"]
    if cards.there(repo / "CLAUDE.md") or cards.linked(repo / "CLAUDE.md"):
        claude = beside(repo, "CLAUDE.md")  # None when it is there and cannot be read: a finding, not a pass
        outside = [] if claude is None else [row.strip() for _, row, inside in fenced(enumerate(cards.lines(claude), 1)) if not inside]
        if not any(row in IMPORTS for row in outside):
            places.append("CLAUDE.md")
    for name in places:
        text = beside(repo, name)
        if text is None:
            problems.append(f"{name}: missing, unreadable, over {BESIDE:,} bytes or a link out of this folder, so it cannot "
                            "lead an agent to the kit")
        elif sum(1 for row in cards.lines(text) if row.startswith(POINTER)) != 1:
            problems.append(f"{name}: needs exactly one line that starts `{POINTER}`")
    return problems


def skill_findings(repo, app):
    """Findings about the pointer skill, when there is one: `.claude/skills/verify-<app>/SKILL.md` beside the kit.
    It is optional, so its absence is no finding. Its block of keys is the host's to read, in whatever form the
    host takes; all that is asked of it here is one line that gives its name."""
    if not NAME.fullmatch(app or ""):
        return []
    path = repo / ".claude" / "skills" / ("verify-" + app) / "SKILL.md"
    label = ".claude/skills/verify-" + app + "/SKILL.md"
    if not cards.linked(path) and not cards.there(path):
        return []
    text = None if cards.linked(path) else cards.read(path, FILE_BYTES)
    if text is None:
        return [label + ": unreadable, a link, or too large"]
    rows, wrong = cards.lines(text), []
    close = block(rows)
    if close is None or not any(re.fullmatch(r"name:\s*[\"']?verify-" + re.escape(app) + r"[\"']?\s*", row) for row in rows[1:close]):
        wrong.append("its block of keys must hold the line name: verify-" + app)
    if KIT + "/README.md" not in text:
        wrong.append("does not name " + KIT + "/README.md, so it leads nowhere")
    return [at(label, finding) for finding in wrong + plain(text)]


def git_findings(repo, kit_dir, kit, tree):
    """Findings git must answer: each covered path is committed and is no submodule, the evidence folder is
    ignored by a rule that travels with the repository, and nothing in it or in the kit's scratch folder is
    committed or staged."""
    problems = []
    rules = None if cards.linked(kit_dir / ".gitignore") else cards.read(kit_dir / ".gitignore", FILE_BYTES)
    if rules is None or not any(row.strip() in IGNORED for row in cards.lines(rules)):
        problems.append(f"{KIT}/.gitignore: must be a file with the line `evidence/`, so that every clone leaves evidence out")
    if tree[0] is None:
        return problems + [KIT + ": git gave no answer here, so `covers:` and the evidence folder could not be checked"]
    for name, item in sorted(kit["features"].items()):
        found = before_disk(repo, item, tree, strict=True) if not item["problems"] else {"state": ""}
        if found["state"] == "broken":
            problems.append(f"{KIT}/features/{name}.md: {found['why']}")
    # asked of a file in a sub-folder, named like no other: ignoring `*.txt` alone does not ignore the folder
    ignored = git(repo, "check-ignore", "--", KIT + "/evidence/any-drive/kit-probe.kit-probe", ok=(0, 1)) if rules is not None else b""
    if ignored is None:
        problems.append(KIT + "/evidence: git did not say whether it is ignored")
    elif rules is not None and not ignored.strip():
        problems.append(f"{KIT}/evidence: is not ignored by git; the line `evidence/` in {KIT}/.gitignore does that")
    for place in ("evidence", "run"):  # at HEAD and in the index: a file that is only staged is caught before its commit
        staged = git(repo, "--literal-pathspecs", "ls-files", "-z", "--", KIT + "/" + place)
        if staged is None:
            problems.append(f"{KIT}/{place}: git did not say whether anything in it is committed")
            continue
        tracked = set(rows_of(staged)) | set(below(tree[1], KIT + "/" + place))
        if tracked:
            problems.append(f"{KIT}/{place}: {len(tracked)} file(s) in it are committed or staged; what a drive leaves stays "
                            "out of git, so take them out of the index and keep the files")
    return problems


def md_names(row):
    """The Markdown files a line names in the journeys' folder: `search.md`, `./search.md`, or a path whose last
    folder is `features`. A path into any other folder names a file elsewhere."""
    names = set()
    for token in PATHISH.findall(row):
        while token.startswith("./"):
            token = token[2:]
        head, _, last = token.rpartition("/")
        if not head or head == "features" or head.endswith("/features"):
            names.add(last)
    return names


def index_findings(features, kit, found):
    """Findings about the list under `## Features`, by a rule plain enough to state: exactly one line of it names
    each journey's file, and no line names a `.md` file that is not in the folder. How the line is written, as a
    link of any kind or as plain words, is the author's business."""
    label = KIT + "/features/README.md"
    named = [md_names(row) for _, row in found[-1][2]]
    problems = []
    for name in sorted(kit["features"]):
        times = sum(1 for names in named if name + ".md" in names)
        if times != 1:
            problems.append(f"{label}: exactly one line under `## Features` must name `{name}.md` ({times} do)")
    gone = sorted({target for names in named for target in names if not cards.there(features / target)})
    problems.extend(f"{label}: names {cards.shown(target)}, which is not a file there" for target in gone[:20])
    return problems


def check(repo):
    """Everything wrong with the kit under REPO, as lines. Staleness is not among them."""
    kit_dir = repo / KIT
    if not cards.there(kit_dir) and not cards.linked(kit_dir):
        return [KIT + ": no kit here"]
    if not folder(kit_dir, repo):
        return [KIT + ": must be a folder of this repository's own, not a link"]
    problems, label, app = [], KIT + "/README.md", None
    text = None if cards.linked(kit_dir / "README.md") else cards.read(kit_dir / "README.md", FILE_BYTES)
    if text is None:
        problems.append(label + ": missing, unreadable, a link, or too large")
    else:
        keys, body, first, wrong = front(text, ("kit", "app", "instances"))
        app = keys.get("app")
        if not wrong:
            if keys.get("kit") != "1":
                wrong.append("needs the line `kit: 1`")
            if not NAME.fullmatch(keys.get("app", "")):
                wrong.append("needs `app:`, the product's short name: 1 to 64 lower-case letters, digits and dashes, the "
                             "first not a dash")
            if keys.get("instances") not in ("one", "many"):
                wrong.append("needs `instances: one` or `instances: many`")
        count = text.count("\n") + (1 if text and not text.endswith("\n") else 0)  # lines as line feeds end them
        if count > README_LINES:
            wrong.append(f"{count} lines; at most {README_LINES}, with detail in the journeys' files")
        found = sections(body, first)
        problems.extend(at(label, finding) for finding in wrong + headings(found, README_H2) + plain(text))
        if tuple(heading for heading, _, _ in found) == README_H2:
            by_name = {heading: section for heading, _, section in found}
            problems.extend(helper_findings(kit_dir, repo, by_name["Helpers"]))
            problems.extend(checks_findings(by_name["Checks"]))
    features, label = kit_dir / "features", KIT + "/features/README.md"
    kit = read_kit(repo)
    if not kit["usable"]:
        problems.append(KIT + "/features: missing, unreadable, or not a folder of the kit's own")
    else:
        text = None if cards.linked(features / "README.md") else cards.read(features / "README.md", FILE_BYTES)
        if text is None:
            problems.append(label + ": missing, unreadable, a link, or too large")
        else:
            found = sections(cards.lines(text))
            problems.extend(at(label, finding) for finding in headings(found, INDEX_H2) + plain(text))
            if tuple(heading for heading, _, _ in found) == INDEX_H2:
                problems.extend(index_findings(features, kit, found))
        odd = [f"{KIT}/features/{cards.shown(name)}: not read as a journey: {why}" for name, why in kit["odd"]]
        problems.extend(odd[:20] + ([f"{KIT}/features: and {len(odd) - 20} more files that are not read as journeys"] if len(odd) > 20 else []))
        if kit["drafts"]:
            problems.append(f"{KIT}/features: {kit['drafts']} draft(s) left by a stamp that was killed; remove them")
        if not kit["features"]:
            problems.append(KIT + "/features: maps no journey yet")
        if kit["over"]:
            problems.append(f"{KIT}/features: holds more than {FEATURES} journeys or {ENTRIES} files; the rest are not read")
        for name, item in sorted(kit["features"].items()):
            label = f"{KIT}/features/{name}.md"
            problems.extend(at(label, finding) for finding in item["problems"] + item["format"] + plain(item["text"]))
            if not item["problems"] and item["checked"] is None:
                problems.append(label + ": never driven and stamped (`stamp` writes its `checked:` line after a drive)")
    evidence = kit_dir / "evidence"
    if (cards.there(evidence) or cards.linked(evidence)) and not folder(evidence, repo):
        problems.append(KIT + "/evidence: must be a folder of the kit's own, not a link")
    problems.extend(git_findings(repo, kit_dir, kit, committed(repo)))
    problems.extend(pointer_findings(repo))
    problems.extend(skill_findings(repo, app))
    return problems


def evidence_problem(repo, written, paths, files):
    """Why an evidence file cannot back a stamp, or None. It must be a regular file with something in it, inside
    the kit's evidence folder, not a link and with no second name elsewhere, and newer than every covered file as
    it lies on disk. For a journey that covers nothing there is no code to compare it with, so it must have been
    written within the last day. A path that is not absolute is read from the current folder, then from REPO."""
    place = repo / KIT / "evidence"
    if not folder(place, repo):
        return f"{KIT}/evidence is missing, or not a folder of the kit's own"
    bases = [repo]
    try:
        bases.insert(0, Path.cwd())
    except OSError:  # the current folder was removed; a path written from REPO still names its file
        pass
    entry, elsewhere = None, False
    for base in bases:
        try:
            given = base / Path(written).expanduser()
            found = os.lstat(given)
        except (OSError, ValueError, RuntimeError):
            continue
        if cards.within(place, given):
            entry = found
            break
        elsewhere = True
    if entry is None:
        return f"the evidence must lie inside {KIT}/evidence" if elsewhere else "the evidence file is missing or cannot be read"
    if not stat.S_ISREG(entry.st_mode) or entry.st_size == 0:
        return "the evidence must be a regular file with something in it, not a link, a folder or an empty file"
    if entry.st_nlink != 1:
        return "the evidence has a second name somewhere (a hard link); it must be a file of its own"
    if not paths and time.time() - entry.st_mtime > DAY:
        return "the evidence was written more than a day ago, and this journey covers no code to compare it with: drive it again"
    for path in paths:
        if files[path][1] != "blob":
            continue
        try:
            covered_file = os.lstat(repo / path)
        except (OSError, ValueError):
            return cards.shown(path) + " is not on disk as committed"
        if covered_file.st_mtime_ns >= entry.st_mtime_ns:
            return ("the evidence is older than " + cards.shown(path) + " on disk: drive the journey again against "
                    "this code, then stamp")
    return None


def clear_drafts(held, name):
    """Remove what an earlier stamp of this journey left when it was killed outright: a plain file of its draft's
    own shape, `.<journey>.md.<number>.draft`, once it is a minute old. A stamp that is running now has a younger
    one, and nothing else in the folder is touched, whatever it is called."""
    inside = {"dir_fd": held} if isinstance(held, int) else {}
    place = (lambda entry: entry) if isinstance(held, int) else (lambda entry: os.path.join(held, entry))
    try:
        entries = os.listdir(held)
    except (OSError, ValueError):
        return
    for entry in entries:
        shape = DRAFT.fullmatch(entry)
        if shape and shape.group(1) == name:
            try:
                found = os.stat(place(entry), follow_symlinks=False, **inside)
                if stat.S_ISREG(found.st_mode) and time.time() - found.st_mtime > 60:
                    os.unlink(place(entry), **inside)
            except (OSError, ValueError):
                pass


def stamp(repo, name, written):
    """Date one journey. (True, what was written) or (False, why not). The file is read, judged and written
    through one hold on `.verify/features`, which must still be the folder that was listed: its bytes as read are
    what is judged, the stamp goes into the block of keys those bytes open with, and nothing is written if the
    file is read-only, would grow past what is read, or no longer holds those bytes just before it is replaced."""
    kit = read_kit(repo)
    if name not in kit["features"]:
        return False, "no journey of that name under " + KIT + "/features"
    held = workspace.open_folder(kit["features_dir"], kit["features_id"])
    if held is None:
        return False, KIT + "/features cannot be written to: it is a link, or was replaced while this ran"
    try:
        clear_drafts(held, name)
        raw, mode = workspace.card_bytes(held, name + ".md", FILE_BYTES)
        if raw is None:
            return False, "its file cannot be read: it is a link, not a regular file, or too large"
        text = decode(raw)
        item = feature(text, name)
        tree = committed(repo)
        result = judge(repo, item, tree, strict=True)
        if result["state"] != "ready":
            return False, result["why"]
        if plain(text):
            return False, "its file still holds a template's marker or a secret-shaped string; the check command says where"
        wrong = evidence_problem(repo, written, result["files"], tree[0])
        if wrong:
            return False, wrong
        if not mode & 0o200:
            return False, "its file is read-only"
        day, commit = date.today().isoformat(), tree[2][:12]
        new = with_stamp(raw, f"{day} {commit} sha256:{fingerprint(name, day, commit, result['files'], tree[0])}")
        if new is not None and len(new) > FILE_BYTES:
            return False, f"its file would pass {FILE_BYTES:,} bytes with the stamp, and would no longer be read: shorten it"
        if new is None or workspace.put(held, name + ".md", new, mode, was=raw) is None:
            return False, "its file could not be written, or changed while this ran"
    finally:
        if isinstance(held, int):
            os.close(held)
    return True, f"at {commit}, {len(result['files'])} covered file(s)"


def run(args, repo):
    """(exit code, the lines to print) of one command."""
    if args.command == "check":
        problems = check(repo)
        shown = problems[:PRINTED] + ([f"and {len(problems) - PRINTED} more finding(s)"] if len(problems) > PRINTED else [])
        return (1 if problems else 0), [*shown, f"{len(read_kit(repo)['features'])} journey(s) mapped", f"{len(problems)} finding(s)"]
    if args.command == "stale":
        result, kit = stand(repo, tuple(dict.fromkeys(args.features)))
        if not cards.there(kit["dir"]) and not cards.linked(kit["dir"]):
            return 1, [KIT + ": no kit here"]
        if not kit["usable"]:
            return 1, [KIT + "/features: missing, unreadable, or not a folder of the kit's own, so no journey can be read"]
        lines = [f"{item['state']:9} {name}" + (f": {item['why']}" if item["why"] else "") for name, item in sorted(result.items())]
        lines = lines[:PRINTED] + ([f"and {len(lines) - PRINTED} more journey(s)"] if len(lines) > PRINTED else [])
        if kit["over"]:
            lines.append(f"{KIT}/features holds more than {FEATURES} journeys or {ENTRIES} files; the rest are not read")
        if not args.features:
            due, oldest = audit_list(result, kit)
            first = ", ".join(due[:PRINTED]) if due else "nothing is due"
            rest = "; and the oldest stamps: " + ", ".join(oldest) if oldest else ""
            lines.append("Drive in an audit: " + first + rest)
        lines.append(f"{len(result)} journey(s)")
        states = {item["state"] for item in result.values()}
        code = 1 if states & {"stale", "unstamped", "broken", "no file"} or kit["over"] else 3 if "unknown" in states else 0
        return code, lines
    done, said = stamp(repo, args.feature, args.evidence)
    name = cards.shown(args.feature)
    if done:
        return 0, [f"stamped  {name} {said}"]
    return 1, [f"refused  {name}: {said}"]


class Parser(argparse.ArgumentParser):
    """A parser whose error line repeats nothing that is not printable: what was typed may hold anything."""

    def error(self, message):
        super().error("".join(sign if sign.isprintable() else "?" for sign in message)[:500])


def main(argv=None):
    parser = Parser(prog="check_kit.py", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "stale", "stamp"):
        sub = commands.add_parser(name)
        sub.add_argument("repo")
        if name == "stale":
            sub.add_argument("features", nargs="*")
        if name == "stamp":
            sub.add_argument("feature")
            sub.add_argument("--evidence", required=True)
    args = parser.parse_args(argv)
    try:
        repo = cards.real(Path(args.repo).expanduser()) if "\0" not in args.repo else None
    except (RuntimeError, OSError, ValueError):  # `~nobody/x` names no home folder
        repo = None
    if repo is None or not cards.there(repo, "dir"):
        parser.error(f"not a directory: {args.repo[:200]!r}")
    fetch = os.environ.get("GIT_NO_LAZY_FETCH")
    os.environ["GIT_NO_LAZY_FETCH"] = "1"  # in a partial clone, git fetches what it lacks unless told not to
    try:
        with cards.budget(BUDGET):
            code, lines = run(args, repo)
    except Exception as error:  # a kit was written by others: say what stopped this, without a trace
        if sys.stderr is not None:
            said = "".join(sign if sign.isprintable() else "?" for sign in str(error)[:300])
            sys.stderr.write(f"check_kit.py: could not finish {args.command}: {type(error).__name__}: {said}\n")
        return 2
    finally:
        if fetch is None:
            os.environ.pop("GIT_NO_LAZY_FETCH", None)
        else:
            os.environ["GIT_NO_LAZY_FETCH"] = fetch
    if sys.stdout is not None:  # a command started with its output closed has nowhere to print, and still an exit code
        try:
            sys.stdout.write("".join(line + "\n" for line in lines))
            sys.stdout.flush()
        except BrokenPipeError:  # the reader went away (`| head`): not this command's failure, and Python must not say so
            try:
                os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
            except (OSError, ValueError):
                pass
    return code


if __name__ == "__main__":
    raise SystemExit(workspace.entry(main))
