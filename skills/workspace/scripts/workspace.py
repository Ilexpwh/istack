#!/usr/bin/env python3
"""Inventory a multi-repository workspace, find the edges between its repositories, and check its index and map.

    python3 -I workspace.py inventory ROOT [--depth 3] [--json]   what is on disk, against the index
    python3 -I workspace.py edges ROOT [NAME ...] [--json]         candidate edges, decided or not
    python3 -I workspace.py check ROOT                             the index and the map against their formats
    python3 -I workspace.py stale ROOT [NAME ...] [--fast]         which cards still match the code
    python3 -I workspace.py stamp ROOT NAME [NAME ...]             date cards whose citations hold

NAME is a repository as the index names it; it limits a command to that repository's own card and candidates.

Only `stamp` writes: a card's `checked:` line and the generated "Used by" block of the cards of listed
repositories, all in the map folder, which must lie inside the workspace and outside every listed repository. It
never writes through a symbolic link. The rest only read, and write nothing, not even bytecode.

Git runs inside each repository (`git -C`), never at the root. From a repository's working tree this script reads
only AGENTS.md, CLAUDE.md and the README's first line, and only when they are regular files. Manifests, cited
lines and every search come from git at HEAD, so uncommitted work is never part of the map. It prints places and
tokens, never the text of a matched line, and a token is only ever a sibling's own name as the line writes it. It
leaves out env files that are not examples, keys, files named secret or credential, and any line that looks like
it sets a credential; and it strips credentials from remotes.

Exit codes. inventory, edges: 0. check: 0 clean, 1 findings. stale: 0 every card fresh; 1 a card is stale, broken
or unstamped, or a named repository has no card; 3 nothing worse than unknown. stamp: 0 written, 1 refused.
Usage errors and a failure to run: 2. Python 3.10+, standard library only.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # this script only reads: it leaves no bytecode beside the scripts it loads

import argparse
from datetime import date
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import stat
import tempfile

HERE = Path(__file__).resolve().parent


def load(name, *parts):
    """A sibling skill's script, loaded by path: `python3 -I` keeps script folders off the import path."""
    path = HERE.parent.parent.joinpath(*parts)
    if not path.is_file():
        sys.stderr.write(f"workspace.py needs {'/'.join(parts)} beside the workspace skill: install the {parts[0]} skill too\n")
        raise SystemExit(2)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cards = load("istack_cards", "ledger", "scripts", "cards.py")
# A word this common would match everywhere: a name that is only such a word is reported, never searched for.
GENERIC = {"api", "app", "apps", "web", "core", "common", "shared", "utils", "util", "lib", "libs", "docs", "doc",
           "test", "tests", "main", "server", "client", "service", "services", "data", "config", "infra", "tools",
           "scripts", "src", "site", "admin", "auth", "base", "internal", "public", "backend", "frontend", "worker",
           "svc", "pkg", "cmd", "www", "com", "org", "net", "dev", "prod", "staging", "github", "gitlab", "http",
           "https", "node", "python", "java", "example", "sdk", "cli", "types", "models", "proto", "schema"}
# Left out of a search by git itself, for size: what package managers fetch and what they lock.
LOCKFILES = ("package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "packages.lock.json", "go.sum", "bun.lockb",
             "gradle.lockfile")
QUIET = (":(exclude,glob)**/node_modules/**", ":(exclude,glob)**/vendor/**", ":(exclude)*.lock",
         *(":(exclude,glob)**/" + name for name in LOCKFILES))
# Left out by name once the search has run: documentation, and what a build or a test run writes.
NOT_SOURCE = re.compile(r"\.(md|mdx|rst)$|^docs/|\.min\.(js|css)$|\.(js|css)\.map$|\.snap$", re.I)
# Tests. A `spec/` folder holds tests in some projects and interface descriptions in others, so there only a file
# named as a test is one.
TESTS = re.compile(r"(^|/)(tests?|__tests__|e2e)/|(^|/)test_[^/]+\.py$|_test\.(py|go)$|\.(test|spec)\.[jt]sx?$|"
                   r"Tests?\.(java|kt|cs|swift)$|(^|/)specs?/(.*/)?[^/]*_spec\.[A-Za-z0-9]+$")
CONFIG_FILE = re.compile(r"\.(ya?ml|toml|json|tf|hcl|properties|ini|conf|env\.[a-z]+)$|(^|/)(Dockerfile|docker-compose)[^/]*$", re.I)
DEPLOY_PATH = re.compile(r"(^|/)(helm|charts?|k8s|kubernetes|deploy|terraform|infra)(/|$)|(^|/)(Dockerfile|docker-compose)[^/]*$", re.I)
SETS_A_CREDENTIAL = re.compile(r"(?i)(api[_-]?key|secret|token|passw(or)?d|credential|private[_-]?key)s?[\"']?\s*[:=]")
PLACES, LINE_CHARS, DRIFT_SHOWN, MANIFESTS, MAP_FILES, LEFT_OUT, NEAR, PER_LINE = 5, 400, 6, 2000, 300, 1500, 120, 2000
SEARCH = ("grep", "--no-color", "--no-column", "--no-heading", "--no-break", "--no-textconv", "--no-recurse-submodules",
          "--full-name", "-n", "-z", "-a", "-i")  # every switch spelled out: the user's git configuration decides nothing
# What may stand between two letters of a name, for git: at most two marks, no blank. Git is asked to read bytes
# (`LC_ALL=C`), where a mark may be as many as four, so the pattern lets eight through and `match_line`, which
# reads characters, has the last word.
BETWEEN = r"[^a-z0-9\s]{0,8}"
PATTERN_CHARS = 4000  # the names are searched for a few at a time: a pattern has a size git will not go beyond
PERL = {}  # whether this git can search by a Perl pattern, asked once
WRITES_INSIDE = {os.open, os.rename, os.unlink} <= os.supports_dir_fd  # can write into a folder held open
SEGMENT = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|[0-9]+")
KIND_HINTS = (("event", re.compile(r"topic|queue|publish|subscribe|consumer|producer|event|kafka|sqs|sns|amqp", re.I)),
              ("data", re.compile(r"database|_db\b|dsn|schema|bucket|table|redis|postgres|mysql|mongo", re.I)),
              ("rpc", re.compile(r"grpc|proto|rpc", re.I)),
              ("deploy", re.compile(r"image:|helm|chart|terraform|kustom|depends_on", re.I)),
              ("http", re.compile(r"https?|_url\b|_host\b|endpoint|base_?url|fetch\(|requests\.|axios", re.I)))


def out(text=""):
    if sys.stdout is not None:  # a command line started with its output closed has nowhere to print
        sys.stdout.write(text + "\n")


def text_of(raw):
    return (raw or b"").decode("utf-8", errors="replace")


def git_marker(directory):
    """What the .git entry of a folder says it is: (repository | worktree | submodule | None, the owning checkout)."""
    marker = directory / ".git"
    if cards.there(marker, "dir"):
        return "repository", None
    if not cards.there(marker, "file"):
        return None, None
    pointer = re.match(r"gitdir:[ \t]*(.+)", cards.read(marker, 4096) or "")
    if not pointer:
        return None, None
    parts = Path(pointer.group(1).strip()).parts
    if "worktrees" in parts[:-1]:
        index = len(parts) - 1 - parts[::-1].index("worktrees")
        owner = Path(*parts[:index - 1]) if index > 1 else None
        return "worktree", owner if owner is None or owner.is_absolute() else cards.real(directory / owner)
    return ("submodule" if "modules" in parts else "repository"), None


def claude_state(directory):
    path = directory / "CLAUDE.md"
    try:
        if path.is_symlink():
            target, agents = cards.real(path), cards.real(directory / "AGENTS.md")
            return "broken symlink" if target is None else "symlink to AGENTS.md" if target == agents else "symlink elsewhere"
        if not path.is_file():
            return "missing"
        size = path.stat().st_size
    except (OSError, ValueError):
        return "missing"
    text = (cards.read(path, 50000) or "").strip()
    return "pointer" if text in ("@AGENTS.md", "@./AGENTS.md") else f"content ({size} bytes)"


def twins(directory):
    """File names in a folder that differ from AGENTS.md or CLAUDE.md only by case."""
    try:
        entries = [entry.name for entry in directory.iterdir()]
    except (OSError, ValueError):
        return []
    return sorted(name for name in entries for wanted in ("AGENTS.md", "CLAUDE.md")
                  if name.lower() == wanted.lower() and name != wanted)


def audit(directory, agents_bytes, claude):
    """The verdicts a script can give on a repository's own agent files. `manual`, `repeats policy` and `thin` need
    a reader."""
    found = []
    if agents_bytes is None:
        found.append("missing")
    elif agents_bytes > cards.INDEX_BYTES:
        found.append("too big")
    if claude not in ("pointer", "symlink to AGENTS.md") and (agents_bytes is not None or claude != "missing"):
        found.append("unlinked")
    if twins(directory):
        found.append("case twin")
    return found


def checkouts(root, depth=3):
    """[(folder, kind, owner)] for every git checkout within `depth` folders of the root. No git process runs.
    The walk does not look inside a checkout other than the root itself, inside a dot-folder, or inside
    `node_modules`."""
    found = []
    for directory, dirs, _ in os.walk(root, onerror=lambda error: None):
        here = Path(directory)
        try:
            level = len(here.relative_to(root).parts)
        except ValueError:
            dirs[:] = []
            continue
        kind, owner = git_marker(here)
        if kind is not None:
            found.append((here, "home" if here == root else kind, owner))
        inside_checkout = kind is not None and here != root
        dirs[:] = [] if inside_checkout or level >= depth else sorted(
            d for d in dirs if d != "node_modules" and not d.startswith("."))
    return found


def checkout(folder):
    """Whether git itself takes a folder for the top of a checkout. A folder with something named `.git` in it is
    not one for that alone: asked about it, git may answer for the repository around it."""
    top = cards.git(folder, "rev-parse", "--show-toplevel")
    return top is not None and cards.real(text_of(top).strip()) == cards.real(folder)


def by_folder(listed):
    """{what a folder is on disk: the index's name for it}. Folders are matched by what they are, not by how the
    index spells them: on a disk that ignores case `API` and `api` are one folder."""
    known = {}
    for name, repo in listed["repos"].items():
        folder = cards.ident(repo["dir"])
        if folder is not None:
            known[folder] = name
    return known


def size_of(path):
    try:
        return path.stat().st_size if path.is_file() else None
    except (OSError, ValueError):
        return None


def inventory(root, depth=3):
    """Every git checkout within `depth` folders of the root, and every index entry that is not on disk. It reports
    what git and the file system say, and repeats no text from any file."""
    listed = cards.index(root)
    known = by_folder(listed)
    rows = []
    for here, kind, owner in checkouts(root, depth):
        agents = here / "AGENTS.md"
        remote = cards.git(here, "remote", "get-url", "origin")
        last = cards.git(here, "log", "-1", "--format=%cs %h")
        branch = cards.git(here, "branch", "--show-current")
        name = known.get(cards.ident(here))
        if name is None and kind == "repository" and not checkout(here):
            continue  # something named `.git` in a folder does not make it a repository
        row = {
            "name": name or ("(root)" if kind == "home" else here.name),
            "path": "." if kind == "home" else here.relative_to(root).as_posix(),
            "kind": kind,
            "of": owner.name if owner else None,
            "remote": cards.remote(text_of(remote)),
            "last": text_of(last).strip(),
            "branch": text_of(branch).strip(),
            "agents_bytes": size_of(agents),
            "claude": claude_state(here),
            "index": "listed" if name else kind if kind in ("home", "worktree", "submodule") else "new",
        }
        row["audit"] = audit(here, row["agents_bytes"], row["claude"]) if kind == "repository" else None
        rows.append(row)
    seen = {row["name"] for row in rows if row["index"] == "listed"}
    for name, repo in sorted(listed["repos"].items()):
        if name not in seen:
            rows.append({"name": name, "path": cards.shown(repo["path"]), "kind": "repository", "of": None,
                         "remote": cards.remote(repo.get("remote") or ""), "last": "", "branch": "", "agents_bytes": None,
                         "claude": "", "audit": None, "index": "listed" if cards.there(repo["dir"]) else "missing"})
    return rows, listed


def repositories(root, depth=3):
    """{name: folder} for what the index lists and is on disk, then every other repository on disk under its
    folder name, so candidate edges can be shown before an index exists. Worktrees and submodules are left out."""
    listed = cards.index(root)
    known = by_folder(listed)
    found = {name: repo["dir"] for name, repo in listed["repos"].items() if cards.there(repo["dir"], "dir")}
    for here, kind, _ in checkouts(root, depth):
        if kind == "repository" and cards.ident(here) not in known:
            name = here.name if here.name not in found else here.relative_to(root).as_posix()
            found.setdefault(name, here)
    return found, listed


def segments(text):
    """[(word, start, end)] in lower case, split at case changes, digits and every other character, so that
    BILLING_URL, billingUrl and billing-url all hold the word `billing`."""
    return [(match.group().lower(), match.start(), match.end()) for match in SEGMENT.finditer(text)]


def words(text):
    return [word for word, _, _ in segments(text)]


def holds(outer, inner):
    """Whether the words of `inner` appear, in order and side by side, among the words of `outer`."""
    size = len(inner)
    return bool(size) and any(outer[start:start + size] == inner for start in range(len(outer) - size + 1))


def searchable(name):
    """Whether a name is specific enough to search other repositories for: one word that is not a common one, or
    several words together (`auth-svc` says more than `auth` or `svc` does)."""
    parts = words(name)
    if len(parts) > 1:
        return sum(len(part) for part in parts) >= 5
    return len(parts) == 1 and len(parts[0]) >= 4 and parts[0] not in GENERIC


def matcher(wanted):
    """What a search for a set of names needs: each name with its letters run together (`billingsvc`), filed
    under the first of them, for `match_line`; and patterns that between them find every way of writing any of
    the names, the letters in order with a few marks at most between each pair, so `orderhub` is found in
    ORDER_HUB_URL. A pattern only narrows the lines: `match_line` says whether the letters stand as whole words."""
    starts, loose, patterns, size = {}, [], [], 0
    for name in sorted(wanted, key=lambda name: (-len(name), name)):
        letters = "".join(words(name))
        starts.setdefault(letters[0], []).append((name, letters))
        loose.append(BETWEEN.join(letters))
    for piece in dict.fromkeys(loose):
        if patterns and size + len(piece) < PATTERN_CHARS:
            patterns[-1].append(piece)
        else:
            patterns.append([piece])
            size = 0
        size += len(piece) + 1
    return starts, ["(" + "|".join(pieces) + ")" for pieces in patterns]


def search(folder, patterns, revision, left_out):
    """The lines of a repository's committed files that match any of some patterns, as `git grep -z` prints them,
    or None when git cannot say. A Perl pattern is asked for, because git runs one about as fast as a plain word;
    where git was built without them, the same pattern is asked for the slower way."""
    if "can" not in PERL:
        PERL["can"] = cards.git(folder, *SEARCH, "-P", "-e", "(x)", revision, "--", ":(literal)no such file",
                                ok=(0, 1)) is not None
    found = []
    for pattern in patterns:
        kind = ("-P", "-e", pattern) if PERL["can"] else ("-E", "-e", pattern.replace(r"[^a-z0-9\s]", "[^[:alnum:][:space:]]"))
        raw = cards.git(folder, *SEARCH, *kind, revision, "--", ".", *QUIET, *left_out, timeout=60, ok=(0, 1), whole=True)
        if raw is None:
            return None
        found.append(raw)
    return b"".join(found)


def match_line(content, starts):
    """[(name, token)] for the names on one line. A name is matched by its letters, read off whole words that sit
    together: `billing` is found in BILLING_URL, billingClient and billing-svc but not in rebilling, and
    `PayPalGateway` is found in PAYPAL_GATEWAY_URL and paypal_gateway. The longest name wins, and the words it
    used are not offered to a shorter one. The token is the name's own words as the line writes them
    (`BILLING_SVC` in BILLING_SVC_URL) and nothing around them: what is glued to a name may be a value nobody
    should print."""
    content = content[:LINE_CHARS]
    line = segments(content)
    hits = []
    for position, (word, _, _) in enumerate(line):
        for name, letters in starts.get(word[0], ()):
            built, end = "", position
            while end < len(line) and len(built) < len(letters) and letters.startswith(built + line[end][0]):
                if end > position and (line[end][1] - line[end - 1][2] > 2 or re.search(r"\s", content[line[end - 1][2]:line[end][1]])):
                    break  # the words of one name sit together: two marks at most between them, and no blank of any kind
                built += line[end][0]
                end += 1
            if built == letters:
                hits.append((len(letters), position, end, name))
    used, found = [False] * len(line), []
    for _, position, end, name in sorted(hits, key=lambda hit: (-hit[0], hit[1], hit[3])):
        if any(used[position:end]):
            continue
        used[position:end] = [True] * (end - position)
        found.append((name, content[line[position][1]:line[end - 1][2]].replace("`", "")[:120]))
    return found


def line_hits(content, starts, telling):
    """`match_line` over a line of any length, or None when a line names siblings in more places than this reads.
    A long line is matched around each place the search pattern fits, widened to the whole run of name
    characters there, so a name far along a one-line file is found and no word is cut in two."""
    if len(content) <= LINE_CHARS:
        return match_line(content, starts)
    hits, places = {}, 0
    for match in telling.finditer(content):
        places += 1
        if places > PER_LINE:
            return None
        left, right = match.start(), match.end()
        while left > 0 and match.start() - left < NEAR and (content[left - 1].isalnum() or content[left - 1] in "_-./@"):
            left -= 1
        while right < len(content) and right - match.end() < NEAR and (content[right].isalnum() or content[right] in "_-./@"):
            right += 1
        for hit in match_line(content[left:right], starts):
            hits.setdefault(hit, None)
    return list(hits)


def records(raw, prefix):
    """[(path, line number, text)] for each match `git grep -z` printed: `<revision>:<path>` NUL `<line>` NUL `<text>`
    and a line feed. A path may hold a line feed and the text of a binary file a NUL, so the stream is read field
    by field and never split at line feeds. ValueError when it is not in that form: an answer that cannot be read
    is not "no match"."""
    found, position, size = [], 0, len(raw)
    while position < size:
        first = raw.find(b"\0", position)
        second = raw.find(b"\0", first + 1) if first != -1 else -1
        if second == -1 or not raw[first + 1:second].isdigit():
            raise ValueError("not the output of a search")
        end = raw.find(b"\n", second + 1)
        end = size if end == -1 else end
        found.append((raw[position + prefix:first], int(raw[first + 1:second]), raw[second + 1:end]))
        position = end + 1
    return found


def cards_by_name(listed):
    """{repository name: parsed card} for every `.md` file in the map folder except its README."""
    parsed = {}
    chart = listed.get("map")
    if chart is not None and cards.there(chart, "dir"):
        try:
            paths = sorted(chart.glob("*.md"))[:MAP_FILES]
        except (OSError, ValueError):
            paths = []
        for path in paths:
            if path.name != "README.md":
                parsed[path.stem] = cards.load(path)
    return parsed


def aliases(listed, parsed):
    """{name as a card may write it: repository}: index names, then the `names:` of each listed repository's card."""
    known = {name: name for name in listed["repos"]}
    for stem, card in parsed.items():
        if stem in listed["repos"]:
            for alias in card["names"]:
                known.setdefault(alias, stem)
    return known


def all_names(repos, parsed, inv, listed=()):
    """What each repository may be called by the others, each name with how sure its source is: 0 the name the
    index or the folder gives it, 1 a name in one of its own manifests, 2 a name its card claims. A repository
    the index lists is called by its name, and by its card's names, whether or not it is cloned: what the others
    say of it can be read without it.

    Returns (claims {name: {repository: rank}}, manifests, files to leave out of every search, failed). The files
    left out are the committed env, key and secret files, by their exact paths. `failed` holds each repository
    git could not list or read, or that has more such files than can be left out: its candidates are then
    unknown, never "none"."""
    claims, manifests, left_out, failed = {}, {}, {}, {}
    for name in listed:
        claims.setdefault(name, {})[name] = 0
    for name, folder in repos.items():
        manifests[name], left_out[name], wanted = [], [], []
        claims.setdefault(name, {})[name] = 0
        tracked = cards.git(folder, "ls-tree", "-r", "--name-only", "-z", "HEAD", timeout=30, whole=True)
        if tracked is None:
            failed[name] = "git could not list its files at HEAD"
        for path in (p for p in text_of(tracked).split("\0") if p):
            if cards.private_file(path):
                left_out[name].append(":(exclude,literal)" + path)
            elif Path(path).name in inv.MANIFESTS and not set(Path(path).parts[:-1]) & inv.SKIP_DIRS:
                wanted.append(path)
        if len(left_out[name]) > LEFT_OUT:
            failed[name] = f"it tracks over {LEFT_OUT} env, key or secret files, more than a search can leave out"
        if len(wanted) > MANIFESTS:
            failed[name] = f"it has over {MANIFESTS} dependency manifests, more than this reads"
            wanted = []
        for start in range(0, len(wanted), 200):
            answer = cards.at_head(folder, wanted[start:start + 200])
            if answer is None:
                failed[name] = "git could not read its manifests at HEAD"
                break
            for path, body in sorted(answer[1].items()):
                if body is None or len(body) > 400_000:
                    continue
                info = inv.manifest_info(path, body)
                manifests[name].append((path, body, info))
                if info.get("name") and cards.ALIAS.fullmatch(str(info["name"])):  # a name, not whatever a manifest holds
                    claims.setdefault(str(info["name"]), {}).setdefault(name, 1)
    for name, card in parsed.items():
        if name in repos or name in listed:
            for alias in card["names"]:
                claims.setdefault(alias, {}).setdefault(name, 2)
    return claims, manifests, left_out, failed


def owners_of(claims):
    """({name: the one repository it belongs to}, {name: the repositories that share it}, {repository: [conflicts]}).

    The strongest source wins: the index's name for a repository beats a name in a manifest, which beats a name a
    card claims. So a card cannot take a sibling's name, and with it the search for that sibling, by listing it."""
    owner, shared, conflicts = {}, {}, {}
    for word, who in claims.items():
        best = min(who.values())
        top = sorted(name for name, rank in who.items() if rank == best)
        if len(top) == 1:
            owner[word] = top[0]
        else:
            shared[word] = top
        for name, rank in sorted(who.items()):
            if rank > best and rank == 2:
                conflicts.setdefault(name, []).append(
                    f"names: claims `{word}`, which belongs to {' and '.join(top)}; take it off this card")
        if len(top) > 1 and best == 2:
            for name in top:
                conflicts.setdefault(name, []).append(
                    f"names: claims `{word}`, and so does the card of {' and '.join(other for other in top if other != name)}; "
                    "one name belongs to one repository")
    return owner, shared, conflicts


def dev_only(path, body, dependency):
    if not path.endswith("package.json"):
        return False
    try:
        data = json.loads(body)
    except ValueError:
        return False
    holds_it = [key for key in ("dependencies", "peerDependencies", "devDependencies")
                if isinstance(data, dict) and isinstance(data.get(key), dict) and dependency in data[key]]
    return holds_it == ["devDependencies"]


def line_of(body, word):
    """The first line that holds `word` as a whole name, not as part of a longer one."""
    pattern = re.compile(r"(?<![A-Za-z0-9_@/.-])" + re.escape(word) + r"(?![A-Za-z0-9_/.-])")
    return next((number for number, row in enumerate(cards.lines(body), 1) if pattern.search(row[:2000])), None)


def kind_hint(path, content):
    if DEPLOY_PATH.search(path):
        return "deploy"
    return next((label for label, pattern in KIND_HINTS if pattern.search(content)), "")


def searched(path, inv):
    """Whether a file is one where a sibling's name may mean a dependency: not a test, not a manifest, not
    documentation or something a build wrote, and not a file that may hold secrets."""
    return (not TESTS.search(path) and Path(path).name not in inv.MANIFESTS and not NOT_SOURCE.search(path)
            and not cards.private_file(path))


def citable(path):
    """Whether a card can cite a path: it has no backtick, line feed or other control character, and it survived
    the trip from bytes to text."""
    return not re.search(r"[`\x00-\x1f\x7f\ufffd]", path) and len(path) <= 380


def mentions(folder, wanted, packaged, left_out, inv, revision="HEAD"):
    """{sibling: {path: (letters in the name, line, token, text)}}: the files of this repository, as committed at
    `revision`, that name each sibling, with the most specific place in each file. One `git grep` narrows the
    lines. It reads every file as text, because a repository can mark a text file as binary and a search that
    skipped it would call the card whole. A package's scoped name (`@acme/billing-client`) that the manifest
    already lists says nothing new, for no service is called that, and neither does the rest of a short line
    that spells it, which is an import. A package with a plain name is passed over nowhere: a service may be
    called the same. A line that looks like it sets a credential is never a place.

    A sentence, not a dict, when the answer cannot be had: git could not run the search, its answer is not in
    the form asked for, a line names siblings in more places than this reads, or a file whose name a card
    cannot cite names a sibling. The candidates are then unknown, never "none"."""
    starts, patterns = matcher(wanted)
    telling = re.compile("|".join(patterns), re.I)
    scoped = {name for name in packaged if "/" in name or "@" in name}
    raw = search(folder, patterns, revision, left_out)
    if raw is None:
        return "git could not search its files at " + ("HEAD" if revision == "HEAD" else "the stamp's commit")
    try:
        rows = records(raw, len(revision.encode()) + 1)
    except ValueError:
        return "git's answer to the search was not in the form asked for"
    found = {}
    for where, number, body in rows:
        path, content = text_of(where), text_of(body)
        if not searched(path, inv):
            continue
        hits = line_hits(content, starts, telling)
        if hits is None:
            return "a line names siblings in more places than this reads"
        # An import: a short line that spells a scoped package the manifest lists says nothing more of that sibling.
        # On a long line, a bundle's for one, only the package's own name is passed over.
        covered = {wanted[name] for name, _ in hits if name in scoped} if len(content) <= LINE_CHARS else set()
        hits = [(name, token) for name, token in hits if name not in scoped and wanted[name] not in covered]
        if not hits:
            continue
        if not citable(path):
            return "a file whose name a card cannot cite names a sibling"
        if SETS_A_CREDENTIAL.search(content[:2000]) or cards.private(content) == "a secret-shaped string":
            continue
        for name, token in hits:
            files, weight = found.setdefault(wanted[name], {}), len("".join(words(name)))
            if path not in files or weight > files[path][0]:
                files[path] = (weight, number, token, content[:LINE_CHARS])
    return found


def names_digest(searched_by):
    """A short digest of the names each ruled-out sibling is searched by, or None when nothing is ruled out. A
    stamp carries it, so a name a sibling gains later reopens what a card ruled out under the old ones."""
    if not searched_by:
        return None
    text = "\n".join(target + "=" + ",".join(names) for target, names in sorted(searched_by.items()))
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()[:12]


def survey(root, only=(), depth=3, since=False):
    """Edges the code suggests, for a person or an agent to confirm at a cited line.

    Two kinds of candidate, both from one repository to a sibling. A dependency: a manifest names a package the
    sibling publishes. A mention: committed code or configuration uses one of the sibling's names; it lists up to
    five files, configuration first. A dependency is decided when this repository's card files a line for that
    sibling, under Depends on or Ruled out, that cites the manifest with the package's whole name. A mention is
    decided when the card files a line for that sibling that cites one of the files naming it. Names too short or
    too common to search for, or shared by two repositories, are reported and never matched.

    Ruled out covers the files that named the sibling when the card was stamped. With `since`, each stamped card
    gets the files that name a ruled-out sibling now and did not at the stamp's commit: they reopen the question.

    Returns {"found", "skipped", "listed", "added", "failed", "conflicts", "searched"}. `failed` names each
    repository whose search could not run, with the reason: its candidates are unknown. `added` holds None for a
    card whose stamp names a commit the repository does not have. `searched` gives, for each card, the names
    each sibling it rules out is searched by."""
    repos, listed = repositories(root, depth)
    inv = load("istack_inventory", "systemview", "scripts", "inventory.py")
    parsed = {name: card for name, card in cards_by_name(listed).items() if name in listed["repos"]}
    claims, manifests, left_out, failed = all_names(repos, parsed, inv, listed["repos"])
    owner, shared, conflicts = owners_of(claims)
    known = aliases(listed, parsed)
    found, added, searched_by = [], {}, {}
    names = {name: sorted(word for word, who in owner.items() if who == name) for name in {*repos, *listed["repos"]}}
    found_by = {name for name, theirs in names.items() if any(searchable(word) for word in theirs)}
    skipped = [{"repo": " and ".join(who), "name": word,
                "why": "a name of more than one repository, so a match would not say which"}
               for word, who in sorted(shared.items())]
    skipped += [{"repo": who, "name": word,
                 "why": "too short or too common a word to search for, and the repository has no other name"}
                for word, who in sorted(owner.items()) if not searchable(word) and who not in found_by]
    for name, folder in sorted(repos.items()):
        if only and name not in only:
            continue
        card = parsed.get(name)
        needs = [(known.get(edge["target"]), edge["path"], words(edge["token"])) for edge in card["depends"]] if card else []
        ruled = [(known.get(edge["target"]), edge["path"], words(edge["token"])) for edge in card["ruled_out"]] if card else []
        mine, packaged = [], set()
        for path, body, info in manifests[name]:
            for dependency in dict.fromkeys(str(item) for item in info.get("_deps", [])):
                target = owner.get(dependency)
                if target is None or target == name:
                    continue
                parts = words(dependency)
                packaged.add(dependency)
                mine.append({"from": name, "to": target, "kind": "package", "names": [dependency], "files": 1,
                             "places": [{"path": path, "line": line_of(body, dependency) or 1, "token": dependency}],
                             "note": "dev dependency" if dev_only(path, body, dependency) else "",
                             "decided": any(to == target and cited == path and holds(token, parts)
                                            for to, cited, token in needs + ruled)})
        wanted = {word: target for word, target in owner.items() if target != name and searchable(word)}
        searched_by[name] = {target: sorted(word for word, who in wanted.items() if who == target)
                             for target in {to for to, _, _ in ruled if to}}
        now = mentions(folder, wanted, packaged, left_out[name], inv) if wanted and name not in failed else {}
        if isinstance(now, str):
            failed[name], now = now, {}
        for target, files in sorted(now.items()):
            ranked = sorted(files.items(), key=lambda item: (not CONFIG_FILE.search(item[0]), -item[1][0], item[0]))
            hint = kind_hint(ranked[0][0], ranked[0][1][3])
            mine.append({"from": name, "to": target, "kind": hint + "?" if hint else "?", "files": len(files),
                         "names": sorted({token for _, (_, _, token, _) in ranked})[:8], "note": "",
                         "places": [{"path": path, "line": line, "token": token}
                                    for path, (_, line, token, _) in ranked[:PLACES]],
                         "decided": any(to == target and cited in files for to, cited, _ in needs + ruled)})
        if since and card and card["checked"] and name not in failed:
            judged = ({to for to, cited, _ in ruled if to in now and cited in now[to]}
                      - {to for to, cited, _ in needs if to in now and cited in now[to]})
            head = cards.git(folder, "rev-parse", "HEAD") if judged else None
            if judged and not text_of(head).strip().startswith(card["checked"]["commit"]):
                then = mentions(folder, wanted, packaged, left_out[name], inv, card["checked"]["commit"])
                added[name] = None if isinstance(then, str) else [
                    {"to": target, "path": path, "line": now[target][path][1], "token": now[target][path][2]}
                    for target in sorted(judged) for path in sorted(set(now[target]) - set(then.get(target, {})))]
        found += sorted(mine, key=lambda item: (item["to"], item["kind"] != "package", item["names"]))
    return {"found": found, "skipped": skipped, "listed": listed, "added": added, "searched": searched_by,
            "failed": {name: why for name, why in failed.items() if not only or name in only}, "conflicts": conflicts}


def undecided(found):
    """{repository: [one line per undecided candidate]}."""
    waiting = {}
    for item in found:
        if not item["decided"]:
            place = item["places"][0]
            what = (f"the dependency `{item['names'][0]}` at {place['path']}:{place['line']}" if item["kind"] == "package"
                    else f"named at {place['path']}:{place['line']} (`{place['token']}`)"
                         + (f" and in {item['files'] - 1} more file(s)" if item["files"] > 1 else ""))
            waiting.setdefault(item["from"], []).append(f"{item['to']}, {what}")
    return waiting


def added_lines(items):
    """The files that newly name a ruled-out sibling, as one phrase."""
    shown = [item["to"] + " at " + item["path"] + ":" + str(item["line"]) + " (`" + item["token"] + "`)" for item in items[:DRIFT_SHOWN]]
    more = "; and " + str(len(items) - DRIFT_SHOWN) + " more" if len(items) > DRIFT_SHOWN else ""
    return "; ".join(shown) + more


def label(root, path):
    try:
        return Path(path).relative_to(root).as_posix()
    except ValueError:
        return str(path)


def used_by(listed, parsed=None):
    """{name: [lines]} for the generated block of each listed repository's card: who depends on it, from the Depends
    on lines of the others, and a last line naming the listed repositories that have no card yet. Without that
    line a reader could not tell "nothing else depends on this" from "the rest was never examined". A file in
    the map folder that is not a listed repository's card gets no block and is never written."""
    parsed = cards_by_name(listed) if parsed is None else parsed
    parsed = {name: card for name, card in parsed.items() if name in listed["repos"]}
    known = aliases(listed, parsed)
    incoming = {name: [] for name in parsed}
    folder = label(listed["root"], listed["map"]) if listed.get("map") is not None else "map"
    for name, card in parsed.items():
        for edge in card["depends"]:
            target = known.get(edge["target"])
            if target in incoming and target != name:
                incoming[target].append("- " + name + " (" + edge["kind"] + "): " + edge["phrase"] + ". From `"
                                        + folder + "/" + name + ".md`.")
    missing = sorted(name for name in listed["repos"] if name not in parsed)
    note = (["- No card yet for: " + ", ".join(missing[:20]) + (" and " + str(len(missing) - 20) + " more" if len(missing) > 20 else "")
             + ". They have not been examined."] if missing else [])
    return {name: (sorted(set(lines)) or ["- None."]) + note for name, lines in incoming.items()}


def card_findings(stem, card, listed, known, conflicts):
    """What is wrong with one card beyond its own format: its place in the index, its title, the repositories it
    names, and the names it claims. `check` reports these, `stale` calls such a card broken, `stamp` refuses it."""
    found = [] if stem in listed["repos"] else [f"no repository named {stem} in the index"]
    found += card["problems"]
    if card["title"] and card["title"] != stem:
        found.append("the title is not the file's name")
    for edge in card["depends"] + card["ruled_out"]:
        if known.get(edge["target"]) is None:
            found.append(f"line {edge['at']}: names something that is not a repository in the index or a name on a "
                         "card. Depends on and Ruled out are between repositories of this workspace; anything outside "
                         "goes under Told by owner")
        elif known[edge["target"]] == stem:
            found.append(f"line {edge['at']}: a card does not list its own repository")
    return found + conflicts.get(stem, [])


def name_conflicts(listed, parsed):
    """{repository: [conflicts]} among the names cards claim, read against index names and manifest names."""
    inv = load("istack_inventory", "systemview", "scripts", "inventory.py")
    repos = {name: repo["dir"] for name, repo in listed["repos"].items() if cards.there(repo["dir"], "dir")}
    listed_cards = {name: card for name, card in parsed.items() if name in listed["repos"]}
    return owners_of(all_names(repos, listed_cards, inv, listed["repos"])[0])[2]


def totals(root):
    """What the index and the map hold, in one line."""
    listed = cards.index(root)
    parsed = cards_by_name(listed)
    count = lambda key: sum(len(card[key]) for card in parsed.values())
    return (f"Index: {len(listed['repos'])} repositories. Map: {len(parsed)} cards, {count('depends')} edges, "
            f"{count('ruled_out')} ruled out, {count('told')} told by owner.")


def index_findings(root, listed):
    """What is wrong with the repositories an index lists, beyond its lines: two names for one folder, names that
    differ only by case, a listed path that is not a checkout, and a repository listed inside another."""
    found, on_disk, spelled = [], {}, {}
    for name, repo in sorted(listed["repos"].items()):
        spelled.setdefault(name.lower(), []).append(name)
        folder = repo["dir"]
        if not cards.there(folder):
            continue
        if git_marker(Path(folder))[0] is None or not checkout(folder):
            found.append(f"{name}: listed at {cards.shown(repo['path'])}, which is not a git checkout")
            continue
        on_disk.setdefault(cards.ident(folder), []).append(name)
    for names in spelled.values():
        if len(names) > 1:
            found.append(f"{' and '.join(names)} differ only by case; on a disk that ignores case their cards are one file")
    for names in on_disk.values():
        if len(names) > 1:
            found.append(f"{' and '.join(names)} name one folder; a repository has one name")
    tops = {names[0]: cards.real(listed["repos"][names[0]]["dir"]) for names in on_disk.values()}
    for name, here in sorted(tops.items()):
        outer = sorted(other for other, there in tops.items() if other != name and here and there and there in here.parents)
        if outer:
            found.append(f"{name}: lies inside {outer[0]}, another listed repository; a submodule or a folder of a "
                         "repository is not listed")
    return found


def check(root):
    """Everything wrong with the index and the map, as lines. Empty means clean. A repository's own AGENTS.md and
    CLAUDE.md are not judged here: `inventory` gives their audit, and fixing them is the owner's choice. A finding
    repeats a path someone wrote only when it reads as a plain path; otherwise it gives the line's number."""
    rows, listed = inventory(root)
    problems = list(listed["problems"])
    for path in listed["files"]:
        size = size_of(path) or 0
        if size > cards.INDEX_BYTES:
            problems.append(f"{label(root, path)}: {size} bytes; an index file holds at most {cards.INDEX_BYTES}")
            continue
        for number, line in enumerate(cards.lines(cards.read(path) or ""), 1):
            for token in line.split("`")[1::2]:  # what sits between backticks, read in one pass
                if (("/" in token or token.endswith(".md")) and not re.search(r"\s", token) and len(token) <= 300
                        and not re.match(r"[A-Za-z][A-Za-z0-9+.-]*:|\$|~|@", token) and not set("*<>") & set(token)
                        and cards.inside(root, token) is not None and not cards.there(root / token)):
                    named = "`" + token + "`" if cards.shown(token) == token else "a path in backticks"
                    problems.append(f"{label(root, path)}:{number}: names {named}, which does not exist")
    for name in twins(root):
        problems.append(f"{name} at the root differs from {name.upper()[:-3]}.md only by case; on macOS and Windows one "
                        "silently replaces the other")
    if claude_state(root) not in ("pointer", "symlink to AGENTS.md", "missing"):
        problems.append("CLAUDE.md at the root holds content; merge it into AGENTS.md and leave a one-line @AGENTS.md")
    nested = cards.read(root / ".claude" / "CLAUDE.md", 50000)
    if nested is not None and nested.strip() not in ("@../AGENTS.md", ""):
        problems.append(".claude/CLAUDE.md at the root holds content; merge it into AGENTS.md and leave a one-line "
                        "@../AGENTS.md")
    problems += index_findings(root, listed)
    for row in rows:
        if row["index"] == "new":
            problems.append(f"{row['path']}: a repository on disk that the index does not list")
        elif row["index"] == "missing" and not listed["repos"][row["name"]].get("remote"):
            problems.append(f"{row['name']}: listed at {row['path']}, which does not exist, and the line gives no remote")
    chart = listed["map"]
    if chart is not None and not cards.there(chart, "dir"):
        if cards.there(chart) or cards.linked(chart):
            problems.append(f"{label(root, chart)}: the map folder is not a folder")
        elif listed["map_line"]:
            problems.append(f"{label(root, chart)}: the Map line names a folder that does not exist")
    if chart is not None and cards.there(chart, "dir"):
        parsed = cards_by_name(listed)
        known = aliases(listed, parsed)
        generated = used_by(listed, parsed)
        conflicts = name_conflicts(listed, parsed)
        readme = None if cards.linked(chart / "README.md") else cards.read(chart / "README.md")
        if readme is None or not readme.startswith(cards.MARKER):
            problems.append(f"{label(root, chart)}/README.md: missing, a link, or does not start with {cards.MARKER}")
        for stem, card in parsed.items():
            where = f"{label(root, chart)}/{stem}.md"
            problems += [f"{where}: {finding}" for finding in card_findings(stem, card, listed, known, conflicts)]
            if stem in generated:
                body = cards.read(chart / f"{stem}.md", cards.CARD_BYTES * 4) or ""
                block = body.split("## Used by", 1)[1].split("\n## ", 1)[0] if "## Used by" in body else ""
                have = [row.strip() for row in cards.lines(block) if row.strip() and row.strip() != cards.GENERATED]
                if have != generated[stem]:
                    problems.append(f"{where}: Used by does not match the other cards' Depends on lines. It is "
                                    "generated: run `stamp`, never edit it by hand")
        try:
            others = sorted(path for path in chart.rglob("*") if path.is_file() or path.is_symlink())[:MAP_FILES]
        except (OSError, ValueError):
            others = []
        for path in others:
            is_card = path.parent == chart and path.suffix == ".md" and path.stem in parsed
            if is_card:
                continue  # parsed and judged above
            if not (path.parent == chart and path.name == "README.md"):
                problems.append(f"{label(root, path)}: the map folder holds README.md and one card per listed "
                                "repository, nothing else")
            if path.is_symlink():
                continue
            for number, line in enumerate(cards.lines(cards.read(path, 64000) or ""), 1):
                found = cards.private(line)
                if found:
                    problems.append(f"{label(root, path)}: line {number} holds {found}; name the thing, not where it runs")
                    break
    return problems


def stand(root, only=(), fast=False):
    """({name: state dict}, index, listed repositories without a card). A card `check` would refuse is broken, and a
    named repository without a card is `no card`. Unless fast, a card whose cited lines hold is unknown when its
    repository could not be searched, and stale while it has an undecided candidate or a file newly names a
    sibling the card rules out."""
    listed = cards.index(root)
    parsed = cards_by_name(listed)
    known = aliases(listed, parsed)
    blank = {"head": None, "digest": None, "moved": [], "code": ""}
    conflicts = name_conflicts(listed, parsed) if parsed and not fast else {}
    result = {}
    for name, card in parsed.items():
        if only and name not in only:
            continue
        findings = card_findings(name, card, listed, known, conflicts)
        result[name] = ({**blank, "state": "broken", "why": findings[0]} if findings
                        else cards.state(listed["repos"][name]["dir"], card))
    for name in only:
        if name not in result:
            result[name] = {**blank, "state": "no card", "why": "not examined: the map holds no card for it"
                            if name in listed["repos"] else "the index lists no repository of this name"}
    if not fast:
        seen = survey(root, only, since=True)
        waiting = undecided(seen["found"])
        for name, item in result.items():
            if item["state"] != "fresh":
                continue
            lines, added = waiting.get(name), seen["added"].get(name, [])
            if name in seen["failed"]:
                result[name] = {**item, "state": "unknown", "why": f"its candidates could not be read: {seen['failed'][name]}"}
                continue
            if lines:
                why = "a candidate edge is not on the card: " + "; ".join(lines[:3]) + (
                    f"; and {len(lines) - 3} more" if len(lines) > 3 else "")
            elif added is None:
                why = ("the stamp's commit is not in the repository, so the files that newly name a ruled-out "
                       "sibling cannot be listed")
            elif added:
                why = f"{len(added)} file(s) name a ruled-out sibling now and did not at the stamp: " + added_lines(added)
            elif renamed(parsed[name], seen["searched"].get(name)):
                why = ("a sibling this card rules out goes by other names than when the card was stamped: run `edges`, "
                       "read where it is named now, then `stamp`")
            else:
                continue
            result[name] = {**item, "state": "stale", "why": why}
    return result, listed, sorted(name for name in listed["repos"] if name not in parsed)


def renamed(card, searched_by):
    """Whether the siblings a card rules out are searched by other names now than its stamp records."""
    stamped = (card["checked"] or {}).get("names")
    return bool(stamped) and names_digest(searched_by or {}) not in (None, stamped)


def open_folder(folder, judged):
    """A folder, held open, or None. What comes back stays with the folder itself whatever happens to its name
    afterwards, and it is given only when the folder is, on disk, the very one that was judged (`judged` is what
    `cards.ident` said of it then): not a link, and not another folder put in its place since. Where a system
    cannot write into a folder it holds open, the folder's path comes back after the same check. The kit checker
    of the verify-kit skill writes its stamps through this too."""
    if folder is None or judged is None or cards.linked(folder):
        return None
    if not WRITES_INSIDE:
        return folder if cards.ident(folder) == judged else None
    try:
        handle = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except (OSError, ValueError):
        return None
    entry = os.fstat(handle)
    if (entry.st_dev, entry.st_ino) != judged:
        os.close(handle)
        return None
    return handle


def open_map(listed):
    """The map folder, held open, or None: the folder the index was judged to name, and no other put in its place
    while the search ran."""
    return open_folder(listed.get("map"), listed.get("map_id"))


def card_bytes(folder, name, limit=None):
    """(bytes, mode) of a card inside the map folder, never through a link and never from a pipe, or (None, None).
    A file over `limit` bytes (four cards' worth unless given) is not read."""
    inside = {"dir_fd": folder} if isinstance(folder, int) else {}
    where = name if isinstance(folder, int) else os.path.join(folder, name)
    try:
        handle = os.open(where, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0), **inside)
    except (OSError, ValueError):
        return None, None
    try:
        entry, chunks = os.fstat(handle), []
        if not stat.S_ISREG(entry.st_mode) or entry.st_size > (limit or cards.CARD_BYTES * 4):
            return None, None
        while True:
            chunk = os.read(handle, 65536)
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks), stat.S_IMODE(entry.st_mode)
    except OSError:
        return None, None
    finally:
        os.close(handle)


def rewrite(folder, name, checked=None, block=None, limit=None):
    """Write a card's stamp line and its generated block, and nothing else: every other line, the file's mode, its
    line endings and a byte-order mark stay as they were. The card is read and replaced inside the folder
    `open_folder` gave, in one step, and never through a link. True when it was written, False when nothing had
    to change, None when it could not be done."""
    raw, mode = card_bytes(folder, name, limit)
    if raw is None:
        return None
    mark = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    lines = raw[len(mark):].decode("utf-8", errors="surrogateescape").split("\n")  # each line keeps its own "\r"
    tail = "\r" if any(line.endswith("\r") for line in lines) else ""
    bare = lambda line: line[:-1] if line.endswith("\r") else line
    if checked is not None and lines and bare(lines[0]).strip() == "---":
        close = next((index for index in range(1, len(lines)) if bare(lines[index]) == "---"), None)
        if close is not None:
            head = [line for line in lines[1:close] if bare(line).partition(":")[0].strip() != "checked"]
            lines = [lines[0], *head, "checked: " + checked + tail, *lines[close:]]
    if block is not None:
        start = next((index for index, line in enumerate(lines) if bare(line).strip() == "## Used by"), None)
        if start is not None:
            stop = next((index for index in range(start + 1, len(lines)) if bare(lines[index]).startswith("## ")), len(lines))
            rest = [tail, *lines[stop:]] if stop < len(lines) else [""]
            lines = lines[:start + 1] + [row + tail for row in (cards.GENERATED, *block)] + rest
    new = mark + "\n".join(lines).encode("utf-8", errors="surrogateescape")
    if new == raw:
        return False
    return put(folder, name, new, mode, was=raw)


def put(folder, name, new, mode, was=None):
    """Replace one file inside a folder `open_folder` gave: written beside it as a draft and renamed over it in
    one step, never through a link, with `mode` kept. With `was`, only while the file still holds those bytes: it
    is read once more just before the rename, so an edit made since it was first read is not written over. An
    edit that lands in the instant between that last look and the rename is lost, as it would be to any other
    program that saves the file then. True when written, None when it could not be."""
    inside = {"dir_fd": folder} if isinstance(folder, int) else {}
    both = {"src_dir_fd": folder, "dst_dir_fd": folder} if isinstance(folder, int) else {}
    place = (lambda entry: entry) if isinstance(folder, int) else (lambda entry: os.path.join(folder, entry))
    draft, left = f".{name}.{os.getpid()}.draft", True  # a draft may lie there from here on, until it is known not to
    try:
        try:
            handle = os.open(place(draft), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600, **inside)
        except (OSError, ValueError):
            left = False  # none was made: a file of that name is someone else's, and stays
            return None
        with os.fdopen(handle, "wb") as out_file:
            out_file.write(new)
            out_file.flush()
            if hasattr(os, "fchmod"):
                os.fchmod(out_file.fileno(), mode)
        if was is not None and card_bytes(folder, name, max(len(was), 1))[0] != was:
            return None  # the file changed after it was read
        os.replace(place(draft), place(name), **both)
        left = False
    except OSError:
        return None
    finally:  # whatever stopped this, at whatever moment, a request to end included: no draft is left behind
        if left:
            try:
                os.unlink(place(draft), **inside)
            except OSError:
                pass
    return True


def stamp(root, wanted):
    """Date the named cards. Returns (written, refused, notes). A card is refused unless `check` would pass it,
    every token sits on the exact line it cites at HEAD, no cited file has uncommitted edits or is hidden from
    git status, the search for candidates ran, and no candidate is undecided. A note lists what stamping takes
    as read: the files that name a ruled-out sibling now and did not at the card's last stamp, and a ruled-out
    sibling that goes by other names than it did then. Then the generated block of every listed repository's
    card is written again. Nothing is written unless the map folder is still the one the index was judged to
    name when the search began."""
    seen = survey(root, wanted, since=True)
    listed, waiting = seen["listed"], undecided(seen["found"])
    folder = open_map(listed)
    if folder is None:
        return [], [f"{name}: the map folder cannot be used: it is a link, was replaced while this ran, or lies outside "
                    "the workspace or inside a repository below it (`check` says which)" for name in wanted], []
    try:
        parsed = cards_by_name(listed)
        known = aliases(listed, parsed)
        written, refused, notes = [], [], []
        for name in wanted:
            if name not in parsed or name not in listed["repos"]:
                refused.append(f"{name}: no card for it in the map folder, or no repository of that name in the index")
                continue
            findings = card_findings(name, parsed[name], listed, known, seen["conflicts"])
            if findings:
                refused.append(f"{name}: {findings[0]}" + (f" (and {len(findings) - 1} more: run `check`)" if len(findings) > 1 else ""))
                continue
            result = cards.state(listed["repos"][name]["dir"], parsed[name], strict=True)
            if result["state"] in ("broken", "unknown"):
                refused.append(f"{name}: {result['why']}")
            elif name in seen["failed"]:
                refused.append(f"{name}: its candidates could not be read ({seen['failed'][name]}), so nothing says the card is whole")
            elif waiting.get(name):
                refused.append(f"{name}: {len(waiting[name])} candidate edge(s) not yet filed under Depends on or Ruled out: "
                               + "; ".join(waiting[name][:5]))
            else:
                added = seen["added"].get(name, [])
                if added:
                    notes.append(f"{name}: {len(added)} file(s) name a ruled-out sibling now and did not at its last "
                                 f"stamp: {added_lines(added)}")
                if renamed(parsed[name], seen["searched"].get(name)):
                    notes.append(f"{name}: a sibling it rules out goes by other names than at its last stamp; `edges {name}` "
                                 "shows where it is named now")
                names = names_digest(seen["searched"].get(name) or {})
                done = rewrite(folder, f"{name}.md", checked=f"{date.today().isoformat()} {result['head'][:12]} "
                                                             f"sha256:{result['digest']}" + (f" names:{names}" if names else ""))
                if done is None:
                    refused.append(f"{name}: its card could not be written in the map folder")
                else:
                    written.append(name)
        if written:
            for name, lines in used_by(listed).items():
                if not parsed[name]["problems"]:  # where a refused card's block begins and ends is not certain
                    rewrite(folder, f"{name}.md", block=lines)
        return written, refused, notes
    finally:
        if isinstance(folder, int):
            os.close(folder)


def cited(place):
    return "At `" + place["path"] + ":" + str(place["line"]) + "` has `" + place["token"] + "`."


def candidate_line(item):
    """One candidate as `edges` prints it: where it runs from and to, its kind, and the places to read."""
    state = "decided  " if item["decided"] else "undecided"
    note = " [" + item["note"] + "]" if item["note"] else ""
    what = "`" + item["names"][0] + "`" if item["kind"] == "package" else "named in " + str(item["files"]) + " file(s)"
    places = " ".join(cited(place) for place in item["places"])
    return state + " " + item["from"] + " -> " + item["to"] + " (" + item["kind"] + ")" + note + ": " + what + ". " + places


def run(args, root):
    if args.command == "inventory":
        rows, _ = inventory(root, max(0, min(args.depth, 6)))
        if args.json:
            out(json.dumps(rows, indent=2))
            return 0
        out("| Name | Path | Kind | Remote | Last commit | Branch | AGENTS.md | CLAUDE.md | Audit | Index |")
        out("|---|---|---|---|---|---|---|---|---|---|")
        for row in rows:
            kind = row["kind"] + (f" of {row['of']}" if row["of"] else "")
            size = "missing" if row["agents_bytes"] is None else f"{row['agents_bytes']} bytes"
            verdict = "-" if row["audit"] is None else ", ".join(row["audit"]) or "ok"
            out(f"| {row['name']} | {row['path']} | {kind} | {row['remote'] or '-'} | {row['last'] or '-'} | "
                f"{row['branch'] or '-'} | {size} | {row['claude'] or '-'} | {verdict} | {row['index']} |")
        return 0
    if args.command == "edges":
        seen = survey(root, tuple(args.names), max(0, min(args.depth, 6)))
        found, skipped = seen["found"], seen["skipped"]
        if args.json:
            out(json.dumps({"candidates": found, "skipped": skipped, "failed": seen["failed"]}, indent=2))
            return 0
        for item in found:
            out(candidate_line(item))
        for name, why in sorted(seen["failed"].items()):
            out(f"unknown   {name}: {why}, so its candidates are not known")
        for item in skipped:
            out(f"skipped   `{item['name']}`, a name of {item['repo']}: {item['why']}. If other repositories call it "
                "something more specific, put that under `names:` on its card; either way ask the owner what depends on it")
        out(f"{len(found)} candidate(s), {sum(1 for item in found if not item['decided'])} undecided, "
            f"{len(skipped)} name(s) skipped" + (f", {len(seen['failed'])} repositories not searched" if seen["failed"] else ""))
        return 0
    if args.command == "check":
        problems = check(root)
        for problem in problems:
            out(problem)
        out(totals(root))
        out(f"{len(problems)} finding(s)")
        return 1 if problems else 0
    if args.command == "stale":
        result, _, uncarded = stand(root, tuple(dict.fromkeys(args.names)), args.fast)
        for name, item in sorted(result.items()):
            moved = f" [{'; '.join(item['moved'])}]" if item["moved"] else ""
            out(f"{item['state']:9} {name}" + (f": {item['why']}" if item["why"] else "") + moved)
        states = {item["state"] for item in result.values()}
        cards_seen = sum(1 for item in result.values() if item["state"] != "no card")
        out(f"{cards_seen} card(s)" + (" (cited lines only; candidates and new files not looked at)" if args.fast else "")
            + (f"; no card yet for: {', '.join(uncarded[:12])}{' and more' if len(uncarded) > 12 else ''}"
               if uncarded and not args.names else ""))
        return 1 if states & {"stale", "broken", "unstamped", "no card"} else 3 if "unknown" in states else 0
    written, refused, notes = stamp(root, list(dict.fromkeys(args.names)))
    for line in notes:
        out(f"read     {line}")
    for name in written:
        out(f"stamped  {name}")
    for line in refused:
        out(f"refused  {line}")
    return 1 if refused else 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="workspace.py", description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("inventory", "edges", "check", "stale", "stamp"):
        sub = commands.add_parser(name)
        sub.add_argument("root")
        if name in ("edges", "stale"):
            sub.add_argument("names", nargs="*")
        if name == "stamp":
            sub.add_argument("names", nargs="+")
        if name in ("inventory", "edges"):
            sub.add_argument("--depth", type=int, default=3)
            sub.add_argument("--json", action="store_true")
        if name == "stale":
            sub.add_argument("--fast", action="store_true")
    args = parser.parse_args(argv)
    try:
        root = cards.real(Path(args.root).expanduser()) if "\0" not in args.root else None
    except (RuntimeError, OSError, ValueError):  # `~nobody/x` names no home folder
        root = None
    if root is None or not cards.there(root, "dir"):
        parser.error(f"not a directory: {args.root[:200]!r}")
    try:
        return run(args, root)
    except BrokenPipeError:  # the reader went away: `entry` deals with that
        raise
    except Exception as error:  # what a workspace holds was written by others: say what stopped this, without a trace
        sys.stderr.write(f"workspace.py: could not finish {args.command}: {type(error).__name__}: {str(error)[:300]}\n")
        return 2


ENDING = []  # the requests to end this command that were heard, in the order they came


def ended(number, frame):
    """A request to end the command (an interrupt, SIGTERM, SIGHUP) ends it as an exception, so that what a write
    began is put away first and nothing is printed of it. Only the first is heard: a second must not cut the
    putting away short."""
    ENDING.append(number)
    if len(ENDING) == 1:
        raise SystemExit(128 + number)


def entry(command=None):
    """The command line. A reader that goes away before everything is printed (`| head`) is not this command's
    failure: nothing is said of it when Python exits, and the exit code stays the command's own. Told to end, the
    command exits with 128 plus the signal's number; a signal its caller told it to ignore stays ignored. The kit
    checker of the verify-kit skill ends through this too, with its own `main`."""
    code = 1
    for name in ("SIGINT", "SIGTERM", "SIGHUP"):
        try:
            if signal.getsignal(getattr(signal, name)) is not signal.SIG_IGN:
                signal.signal(getattr(signal, name), ended)
        except (AttributeError, ValueError, OSError):  # no such signal here, or this is not the main thread
            pass
    try:
        try:
            code = (command or main)()
        except SystemExit as stop:  # how argparse leaves after --help, --version or a usage error
            code = stop.code
        if sys.stdout is not None:
            sys.stdout.flush()
    except BrokenPipeError:
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError):
            pass
    return code


if __name__ == "__main__":
    raise SystemExit(entry())
