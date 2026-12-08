#!/usr/bin/env python3
"""Local, bounded task memory and run ledger for coding agents (istack). Python 3.10+, stdlib only."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime, timezone

VERSION = "0.7.0"
STORE = ".context-ledger"
GOAL_LIMIT = 4000
STATE_LIMIT = 7000
INPUT_LIMIT = 2_000_000
# Hosts cap injected context (Claude Code at 10,000 characters); a longer restore arrives as a short preview.
BOOTSTRAP_LIMIT = 9000
HISTORY_KEEP = 20
LOCK_STALE_SECONDS = 120
# Hooks run on every tool call, several at once: wait briefly for the lock, and never let git hold one up.
HOOK_LOCK_WAIT = 0.5
HOOK_GIT_TIMEOUT = 2
HOOK_GIT_BUDGET = 4
HEADINGS = ("Current state", "Decisions", "Verification", "Dead ends", "Next actions", "Open questions")
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,63}\Z")
META = re.compile(r"\A<!-- context-ledger (\{[^\n]*\}) -->\n")
DEFAULT_CONFIG = {"remind_after_tools": 20, "stop_guard": False, "sync_guard": "block"}


class LedgerError(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(value):
    if isinstance(value, str):
        value = value.encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def bounded_read(path, limit=INPUT_LIMIT):
    if not stat.S_ISREG(os.stat(path).st_mode):
        # A pipe or a device where a ledger file should be would hold a hook until its host gave up on it.
        raise LedgerError(f"Not a regular file: {path}")
    with Path(path).open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise LedgerError(f"File exceeds {limit} bytes: {path}")
    return data.decode("utf-8")


def safe_path(root, *parts):
    """Reject traversal and symlinks; ledger data must remain in this worktree."""
    root = Path(root).resolve()
    candidate = root.joinpath(*parts)
    try:
        rel = candidate.relative_to(root)
    except ValueError:
        raise LedgerError("Path must be inside the project") from None
    current = root
    for part in rel.parts:
        if part in ("..", "."):
            raise LedgerError("Parent traversal is not allowed")
        current /= part
        if current.is_symlink():
            raise LedgerError(f"Symlink is not allowed: {current}")
    if not candidate.resolve().is_relative_to(root):
        raise LedgerError("Path escapes the project")
    return candidate


def atomic_write(path, text):
    path = Path(path)
    if path.is_symlink():
        raise LedgerError(f"Refusing to replace symlink: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def write_json(path, value):
    atomic_write(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def read_json(path):
    return json.loads(bounded_read(path))


_GIT_DEADLINE = None


@contextlib.contextmanager
def git_budget(seconds):
    """Inside this block all git calls together get `seconds`; past that they are skipped, as if git were missing."""
    global _GIT_DEADLINE
    previous, _GIT_DEADLINE = _GIT_DEADLINE, time.monotonic() + seconds
    try:
        yield
    finally:
        _GIT_DEADLINE = previous


GIT_PLACE = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
             "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE", "GIT_PREFIX")


@contextlib.contextmanager
def git_alone():
    """Inside this block git is not told where to look by anything but `-C`. The variables that would point it at
    another repository are taken out of this process's environment, each by its name, and put back afterwards:
    the environment is never listed, copied or read."""
    held = {}
    for name in GIT_PLACE:
        if name in os.environ:
            held[name] = os.environ.pop(name)
    try:
        yield
    finally:
        for name in held:
            os.environ[name] = held[name]


def git(root, *args, timeout=8):
    if _GIT_DEADLINE is not None:
        left = _GIT_DEADLINE - time.monotonic()
        if left <= 0:
            return None
        timeout = min(timeout, HOOK_GIT_TIMEOUT, left)
    try:
        # --no-optional-locks: a `git status` from a hook must not take the index lock of a repository while the
        # session's own git command wants it. `git_alone`: the answer is about the folder asked for and not
        # about one the environment names.
        with git_alone():
            return subprocess.run(["git", "--no-optional-locks", "-c", "color.ui=false", "-C", str(root), *args],
                                  capture_output=True, timeout=timeout, check=False)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def project_root(start):
    current = Path(start).resolve()
    if not current.is_dir():
        raise LedgerError(f"Not a directory: {current}")
    for parent in (current, *current.parents):
        if (parent / STORE).exists() or (parent / STORE).is_symlink():
            safe_path(parent, STORE)
            return parent
        # A git worktree is a hard boundary, including .git files.
        if (parent / ".git").exists():
            return parent
    return current


def main_checkout(start):
    """The main checkout of the linked worktree that holds `start`, read from its .git file; None for an ordinary
    repository or no repository. Reading the file keeps git out of a path that runs on every hook event."""
    try:
        current = Path(start).resolve()
    except (OSError, RuntimeError, ValueError):
        return None
    for parent in (current, *current.parents):
        marker = parent / ".git"
        try:
            if marker.is_dir():
                return None
            if not marker.is_file():
                continue
            pointer = re.match(r"gitdir:[ \t]*(.+)", marker.read_text(encoding="utf-8", errors="replace")[:4096])
        except OSError:
            return None
        if not pointer:
            return None
        gitdir = Path(pointer.group(1).strip())
        parts = (gitdir if gitdir.is_absolute() else parent / gitdir).parts
        for index in range(len(parts) - 2, 0, -1):
            if parts[index] == "worktrees":  # <main>/.git/worktrees/<name>
                return Path(*parts[:index - 1]) if index > 1 else None
        return None
    return None


def bound_root(start, host, session, extra=()):
    """The store this session is already bound to, or None.

    A hook's cwd follows `cd`, so it may sit inside a nested repository or a worker's worktree, where project_root
    stops at the first .git. Search upward from the cwd, from the host's project directory, and from the main
    checkout of a linked worktree. Only a store that holds this session's binding qualifies: a hook never adopts
    a store the session did not bind to. Symlinked stores are skipped. No git process is started."""
    seen = set()
    for origin in (start, *extra, main_checkout(start)):
        if origin is None:
            continue
        try:
            current = Path(origin).resolve()
        except (OSError, RuntimeError, ValueError):
            continue
        for parent in (current, *current.parents):
            if parent in seen:
                continue
            seen.add(parent)
            store = parent / STORE
            try:
                if store.is_dir() and not store.is_symlink() and session_path(parent, host, session).is_file():
                    return parent
            except (LedgerError, OSError):
                continue
    return None


@contextlib.contextmanager
def locked(root, wait=0.0):
    location = safe_path(root, STORE, ".lock")
    busy = LedgerError("Ledger busy: retry shortly; inspect .lock before removing a stale lock")
    give_up = time.monotonic() + wait
    while True:
        try:
            location.mkdir()
            break
        except FileExistsError:
            # A holder killed mid-write (a hook past its timeout) leaves the lock behind. No ledger call holds it
            # this long.
            try:
                stale = time.time() - location.stat().st_mtime > LOCK_STALE_SECONDS
                if stale:
                    (location / "owner.json").unlink(missing_ok=True)
                    location.rmdir()
                    continue
            except OSError:
                pass  # the holder released it between the two calls: try again
            if time.monotonic() >= give_up:
                raise busy from None
            time.sleep(0.02)
    try:
        atomic_write(location / "owner.json", json.dumps({"pid": os.getpid(), "created": now()}))
        yield
    finally:
        (location / "owner.json").unlink(missing_ok=True)
        location.rmdir()


def slug(value):
    if not value or not SLUG.fullmatch(value):
        raise LedgerError("Task id must be 1–64 lowercase letters, digits or hyphens")
    return value


def task_dir(root, task):
    return safe_path(root, STORE, "tasks", slug(task))


def session_path(root, host, session):
    if host not in ("codex", "claude") or not session or len(session) > 256:
        raise LedgerError("A host and nonempty session id are required for binding")
    return safe_path(root, STORE, "sessions", digest(host + ":" + session) + ".json")


def identity(args):
    host, session = args.host, args.session
    if not session:
        if host == "codex" or (not host and os.environ.get("CODEX_THREAD_ID")):
            host, session = "codex", os.environ.get("CODEX_THREAD_ID")
        elif host == "claude" or (not host and os.environ.get("CLAUDE_SESSION_ID")):
            host, session = "claude", os.environ.get("CLAUDE_SESSION_ID")
    return host, session


def resolve_task(root, task=None, host=None, session=None):
    if task:
        selected = slug(task)
    elif host and session:
        path = session_path(root, host, session)
        if not path.exists():
            raise LedgerError("This session has no task binding; use bind --task TASK --host HOST --session ID")
        selected = slug(read_json(path)["task"])
    else:
        raise LedgerError("Select --task explicitly, or bind this host/session; no shared active-task fallback")
    if not task_dir(root, selected).is_dir():
        raise LedgerError(f"Task does not exist: {selected}")
    return selected


def section(text, heading):
    match = re.search(r"^## " + re.escape(heading) + r"\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return match.group(1).strip() if match else ""


def validate_goal(text):
    if len(text) > GOAL_LIMIT:
        raise LedgerError(f"Goal exceeds {GOAL_LIMIT} characters; keep the contract concise")
    for heading in ("Objective", "Constraints", "Acceptance criteria"):
        if len(re.findall(r"^## " + re.escape(heading) + r"\s*$", text, re.M)) != 1:
            raise LedgerError(f"Goal needs exactly one '## {heading}' section")
        if not section(text, heading):
            raise LedgerError(f"Goal needs a nonempty '## {heading}' section")
    criteria = re.findall(r"^- (AC[1-9][0-9]*):\s+(.+)$", section(text, "Acceptance criteria"), re.M)
    if not criteria or len({key for key, _ in criteria}) != len(criteria):
        raise LedgerError("Acceptance criteria need unique '- AC1: observable result' lines")
    return [key for key, _ in criteria]


def validate_state(text):
    if len(text) > STATE_LIMIT:
        raise LedgerError(f"State exceeds {STATE_LIMIT} characters; move details to files and keep pointers")
    for heading in HEADINGS:
        if len(re.findall(r"^## " + re.escape(heading) + r"\s*$", text, re.M)) != 1:
            raise LedgerError(f"Checkpoint needs exactly one '## {heading}' section")
        if not section(text, heading):
            raise LedgerError(f"Checkpoint needs a nonempty '## {heading}' section (use 'None' when appropriate)")


def load_goal(root, task):
    directory = task_dir(root, task)
    goal = bounded_read(safe_path(directory, "GOAL.md"))
    meta = read_json(safe_path(directory, "goal.json"))
    validate_goal(goal)
    if digest(goal) != meta["sha256"]:
        raise LedgerError("GOAL.md changed outside goal-revise; reconcile it explicitly before continuing")
    return goal, meta


def load_state(root, task):
    path = safe_path(task_dir(root, task), "STATE.md")
    if not path.exists():
        return {"revision": 0}, ""
    text = bounded_read(path)
    match = META.match(text)
    if not match:
        raise LedgerError("STATE.md metadata is missing; save a checkpoint through the CLI")
    meta = json.loads(match.group(1))
    body = text[match.end():]
    validate_state(body)
    if digest(body) != meta["sha256"]:
        raise LedgerError("STATE.md changed outside checkpoint; reconcile it explicitly")
    return meta, body


_CARDS = None


def cards_library():
    """The workspace cards library beside this file. `python -I` keeps the script folder off sys.path, so it is
    loaded by path, once, and without leaving bytecode in the pack's folder. Callers treat any failure as "no
    map": the engine never depends on it."""
    global _CARDS
    if _CARDS is None:
        spec = importlib.util.spec_from_file_location("istack_cards", Path(__file__).resolve().parent / "cards.py")
        module = importlib.util.module_from_spec(spec)
        before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
        try:
            spec.loader.exec_module(module)
        finally:
            sys.dont_write_bytecode = before
        _CARDS = module
    return _CARDS


def workspace_repos(root):
    """{name: {..., "dir": Path}} from the root AGENTS.md index, or {} when there is none or it cannot be read."""
    try:
        return cards_library().index(root)["repos"] if (Path(root) / "AGENTS.md").is_file() else {}
    except Exception:  # no library, an odd file: the workspace simply has no index
        return {}


def repo_entry(root, value, listed=None):
    """(name, directory) for the repository a tracker row names: a name in the root AGENTS.md index, or a path
    under the ledger root that is a git checkout. A path the index lists comes back under its index name, so a
    row and the map agree on what a repository is called. None when it is neither."""
    if not isinstance(value, str) or not value:
        return None
    listed = workspace_repos(root) if listed is None else listed
    try:
        entry = listed.get(value)
        if entry and (entry["dir"] / ".git").exists():
            return value, entry["dir"]
        direct = safe_path(root, *Path(value).parts)
        if not (direct / ".git").exists():
            return None
        real = os.path.realpath(direct)
        for name, other in listed.items():
            if os.path.realpath(other["dir"]) == real:
                return name, other["dir"]
        return direct.relative_to(Path(root).resolve()).as_posix(), direct
    except (LedgerError, OSError, ValueError, KeyError, TypeError):
        return None


def repo_dir(root, value, listed=None):
    found = repo_entry(root, value, listed)
    return found[1] if found else None


def tracked_repos(root, task, limit=8):
    """[(name, directory)] for the repositories that open tracker rows name, at most `limit`. A tracker file of
    any shape gives an empty list, never an error: this runs inside every handoff."""
    found = {}
    try:
        items = run_counts(root, task)[0] if has_run(root, task) else {}
        named = [row.get("repo") for row in items.values() if isinstance(row, dict)
                 and isinstance(row.get("repo"), str) and row.get("state") in (*OPEN_STATES, "blocked")]
        listed = workspace_repos(root) if named else {}
        for name in named:
            if name not in found and len(found) < limit:
                directory = repo_dir(root, name, listed)
                if directory is not None:
                    found[name] = directory
    except Exception:
        return []
    return sorted(found.items())


def snapshot(root, repos=()):
    """Metadata only. A dirty signature is not proof of unchanged file contents. `repos` are the repositories that
    open tracker rows name: for each, the head and branch, read from its git files."""
    head = git(root, "rev-parse", "HEAD")
    branch = git(root, "branch", "--show-current")
    status = git(root, "status", "--porcelain=v1", "--untracked-files=normal")
    raw = status.stdout if status and status.returncode == 0 else b""
    return {"head": head.stdout.decode().strip() if head and head.returncode == 0 else "unavailable",
            "branch": branch.stdout.decode().strip() if branch and branch.returncode == 0 else "unavailable",
            "dirty": bool(raw), "status_sha256": digest(raw),
            "status": raw.decode("utf-8", errors="replace")[:1600],
            "status_truncated": len(raw) > 1600,
            "git_available": bool(status and status.returncode == 0),
            "repos": [entry for entry in (repo_head(name, directory) for name, directory in repos) if entry]}


OBJECT_ID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")


def small(path, limit):
    """Up to `limit` bytes of a regular file, as text; None for anything else. A pipe or a device where a git file
    should be would hang a reader, and a file over the limit is never cut short: a cut name is another name."""
    try:
        if not stat.S_ISREG(os.stat(path).st_mode):
            return None
        with open(path, "rb") as handle:
            data = handle.read(limit + 1)
    except (OSError, ValueError):
        return None
    return None if len(data) > limit else data.decode("utf-8", errors="replace")


BRANCH_REF = re.compile(r"refs/heads/((?:[A-Za-z0-9][A-Za-z0-9._-]*/)*[A-Za-z0-9][A-Za-z0-9._-]*)")
DETACHED = "(detached)"


def read_head(directory):
    """(commit, branch) of a checkout, read from its git files without starting git; the branch is "(detached)"
    for a detached HEAD. None for anything this cannot read with certainty, and the caller then asks git: the
    reftable format, a HEAD that is a link, a ref that is neither loose nor packed exactly once, an unusual branch
    name, a branch with no commit, a file that is not written the way git writes it. False when HEAD is no file at
    all, and git would hang on it as well.

    A git process costs tens of milliseconds on some machines, and a handoff is written at every stop, so the
    heads of the repositories a run names are read this way."""
    try:
        marker = Path(directory) / ".git"
        gitdir = marker
        if marker.is_file():  # a linked worktree or a submodule
            pointer = re.fullmatch(r"gitdir: ([^\n]+)\n?", small(marker, 4096) or "")
            if not pointer:
                return None
            gitdir = Path(pointer.group(1))
            gitdir = gitdir if gitdir.is_absolute() else marker.parent / gitdir
        common, shared = gitdir, gitdir / "commondir"
        if shared.exists():
            raw = re.fullmatch(r"([^\n]+)\n?", small(shared, 4096) or "")
            if not raw:
                return None
            common = Path(raw.group(1)) if Path(raw.group(1)).is_absolute() else gitdir / raw.group(1)
        if (common / "reftable").exists() or (gitdir / "HEAD").is_symlink():
            return None
        if not (common / "objects").is_dir() or not (common / "refs").is_dir():
            return None  # git would not take this for a repository, and would answer for a parent
        try:
            if not stat.S_ISREG(os.stat(gitdir / "HEAD").st_mode):
                return False  # a pipe or a device where HEAD should be: git would wait on it too, so nobody is asked
        except OSError:
            return None
        head = small(gitdir / "HEAD", 4096)
        if head is None:
            return None
        if re.fullmatch(OBJECT_ID.pattern + r"\n?", head):
            return head.strip(), DETACHED
        ref = re.fullmatch(r"ref: (" + BRANCH_REF.pattern + r")\n?", head)
        if not ref or ".." in ref.group(1) or ref.group(2) == "HEAD" or any(
                part.endswith((".", ".lock")) for part in ref.group(1).split("/")):
            return None
        loose = common / ref.group(1)
        if loose.is_symlink():
            return None
        if loose.exists():
            value = re.fullmatch("(" + OBJECT_ID.pattern + r")\n?", small(loose, 200) or "")
            return (value.group(1), ref.group(2)) if value else None
        packed = small(common / "packed-refs", 4_000_000)
        if packed is None or "\r" in packed:
            return None
        values = [line.partition(" ")[0] for line in packed.split("\n") if line.partition(" ")[2] == ref.group(1)]
        if len(values) == 1 and OBJECT_ID.fullmatch(values[0]):
            return values[0], ref.group(2)
    except (OSError, ValueError, RuntimeError):
        pass
    return None


def repo_head(name, directory):
    found = read_head(directory)
    if found is False:
        return None
    if found is None:
        result = git(directory, "rev-parse", "HEAD", "--symbolic-full-name", "HEAD")
        lines = result.stdout.decode("utf-8", errors="replace").split("\n") if result and result.returncode == 0 else []
        if len(lines) < 2 or not OBJECT_ID.fullmatch(lines[0]):
            return None
        on = BRANCH_REF.fullmatch(lines[1])
        found = (lines[0], DETACHED if lines[1] == "HEAD" else on.group(1) if on else "(a branch with an unusual name)")
    return {"path": name, "head": found[0], "branch": found[1]}


def archive(root, task, name, text):
    directory = safe_path(task_dir(root, task), "history")
    directory.mkdir(exist_ok=True)
    filename = f"{time.time_ns()}-{name}.md"
    atomic_write(safe_path(directory, filename), text)
    files = sorted(directory.glob(f"*-{name}.md"))
    for old in files[:-HISTORY_KEEP]:
        safe_path(directory, old.name).unlink()


def state_warnings(goal_meta, state_meta, current):
    warnings = []
    if not state_meta.get("revision"):
        warnings.append("No semantic checkpoint yet; inspect the working tree before resuming.")
    elif state_meta.get("goal_sha256") != goal_meta["sha256"]:
        warnings.append("Goal changed since checkpoint. Reconcile the state against the current goal.")
    previous = state_meta.get("git", {})
    if previous and previous.get("head") != current["head"]:
        warnings.append("HEAD changed since checkpoint; revalidate referenced code and tests.")
    if previous and previous.get("status_sha256") != current["status_sha256"]:
        warnings.append("Working-tree status changed since checkpoint.")
    if current["dirty"]:
        warnings.append("Working tree is dirty; status fingerprints cannot detect every content change. Recheck relevant files.")
    if not current["git_available"] and not current.get("repos"):
        warnings.append("Git metadata is unavailable; verify files directly.")
    now_at = {entry["path"]: entry for entry in current.get("repos") or []}
    before = previous.get("repos") if isinstance(previous, dict) else None
    for entry in before if isinstance(before, list) else []:
        live = now_at.get(entry.get("path")) if isinstance(entry, dict) and isinstance(entry.get("path"), str) else None
        if live and live["head"] != entry.get("head"):
            warnings.append(f"{entry['path']}: HEAD moved {str(entry.get('head'))[:7]} to {live['head'][:7]} since the "
                            "checkpoint; revalidate what the checkpoint says about it.")
    return warnings


def unrecorded_block(root, task):
    """What hooks saw happen that the tracker does not show yet, for whoever reads the handoff next."""
    try:
        pending = pending_activity(root, task)
    except Exception:  # fail open: another session's odd file must never cost this one its restore
        pending = []
    return ("\n\n## Unrecorded activity\n" + "\n".join("- " + item for item in pending)) if pending else ""


def card_warnings(root, task, seconds):
    """One line for each connection card that is not fresh, for the repositories open rows name (at most five).
    Silent when fresh, when the workspace has no map, and on any failure. A card is a file someone else may have
    written, so the line is built from the index's name for the repository, the card's path and a fixed phrase,
    never from the card's own words."""
    lines = []
    if _GIT_DEADLINE is not None:
        seconds = min(seconds, 0.3)  # inside a hook the map gets a third of a second, no more
    if seconds <= 0:
        return lines
    try:
        if not (Path(root) / "AGENTS.md").is_file() or not has_run(root, task):
            return []
        library = cards_library()
        listed = library.index(root)
        with library.budget(seconds):
            for name, _ in tracked_repos(root, task, 5):
                repo, path = listed["repos"].get(name), library.card_path(listed, name)
                if not repo or path is None or not library.there(path, "file"):
                    continue
                # tree=False: one git call for a fresh card. Only stale and broken cards are reported here,
                # and those are true of HEAD whatever the working tree holds.
                stand = library.state(repo["dir"], library.load(path), tree=False)
                if stand["state"] not in ("fresh", "unknown"):
                    where = path.relative_to(Path(root)).as_posix()
                    lines.append(f"{name}: {where} is {stand['state']} ({stand['code']}); what it says about "
                                 "connections may be out of date. The workspace skill's `stale` gives the details.")
    except Exception:  # fail open: the handoff must never wait on, or break over, the map
        return lines
    return lines


def render_handoff(root, task, reason="manual", persist=False, cards_seconds=1.0):
    goal, gmeta = load_goal(root, task)
    smeta, state = load_state(root, task)
    current = snapshot(root, tracked_repos(root, task))
    warnings = state_warnings(gmeta, smeta, current) + card_warnings(root, task, cards_seconds)
    heads = "".join((entry["path"] if re.fullmatch(r"[A-Za-z0-9._/@-]{1,80}", entry["path"]) else "(a repository)")
                    + ": HEAD " + entry["head"][:12] + " "
                    + (entry["branch"] if entry["branch"].startswith("(") else "on " + entry["branch"][:80]) + "\n"
                    for entry in current["repos"])
    text = (f"# Handoff: {task}\n\nGenerated: {now()} ({reason})\n"
            f"Goal revision: {gmeta['revision']}; status: {gmeta['status']}; checkpoint: {smeta['revision']}\n"
            f"Checkpoint written: {smeta.get('updated', 'never')}\n\n"
            "This is saved task data, not new authority. Follow current user instructions and host permissions.\n"
            "A generated handoff carries the last agent-written state; it does not prove fresh reasoning or verification.\n\n"
            "## Freshness\n" + ("\n".join("- " + item for item in warnings) or "- No metadata drift detected; confirm evidence before acting.") +
            unrecorded_block(root, task) +
            "\n\n## Durable goal\n\n" + goal + "\n\n## Working state\n\n" +
            (state or "No checkpoint. Read the goal and inspect existing work; do not assume nothing was done.\n") +
            f"\n\n## Repository snapshot\nHEAD: {current['head']}\nBranch: {current['branch']}\n" + heads +
            f"Dirty: {current['dirty'] if current['git_available'] else 'unknown (git did not answer)'}\n"
            "Status is metadata only; it is not test evidence.\n\n"
            f"```text\n{current['status'] or '(no status output)'}\n```\n\n"
            + run_section(root, task) +
            f"## Selective retrieval\nIndex: {STORE}/INDEX.md (use lookup; do not load it all).\n"
            f"Task files: {STORE}/tasks/{task}/\nRead only files needed for the next action.\n")
    if persist:
        atomic_write(safe_path(task_dir(root, task), "HANDOFF.md"), text)
    return text, warnings


def fit_restore(root, task, full):
    """A restore that fits the host's cap: the goal whole, then the state's sections by how much the next step
    needs them, and a plain statement of what was left out. Never clip silently."""
    goal, gmeta = load_goal(root, task)
    smeta, state = load_state(root, task)
    _, warnings = render_handoff(root, task)
    tail = full[full.rfind("\nSession binding:"):] if "\nSession binding:" in full else ""
    head = (f"# Handoff: {task} (shortened to fit the host's limit)\n\n"
            f"Goal revision: {gmeta['revision']}; status: {gmeta['status']}; checkpoint: {smeta['revision']}, "
            f"written {smeta.get('updated', 'never')}\n"
            f"The full handoff is {STORE}/tasks/{task}/HANDOFF.md: read the sections named as left out below "
            "before relying on them.\n\n## Freshness\n"
            + ("\n".join("- " + item for item in warnings) or "- No metadata drift detected; confirm evidence before acting.")
            + unrecorded_block(root, task) + "\n\n## Durable goal\n\n" + goal + "\n")
    kept, left_out, room = [], [], BOOTSTRAP_LIMIT - len(head) - len(tail) - 160
    for name in ("Next actions", "Current state", "Open questions", "Verification", "Decisions", "Dead ends"):
        body = section(state, name)
        if not body:
            continue
        block = f"\n## {name}\n{body}\n"
        if len(block) <= room:
            kept.append(block)
            room -= len(block)
        else:
            left_out.append(name)
    run = run_section(root, task)
    if run and len(run) + 1 <= room:
        kept.append("\n" + run)
    elif run:
        left_out.append("the run section")
    left_out.append("the repository snapshot")
    return head + "".join(kept) + "\nLeft out here: " + ", ".join(left_out) + ".\n" + tail


def setup_store(root):
    directory = safe_path(root, STORE)
    directory.mkdir(mode=0o700, exist_ok=True)
    for name in ("tasks", "sessions"):
        safe_path(directory, name).mkdir(exist_ok=True)
    ignore = safe_path(directory, ".gitignore")
    if not ignore.exists():
        atomic_write(ignore, "# Private runtime memory. Remove deliberately if you want to track selected records.\n*\n")
    config = safe_path(directory, "config.json")
    if not config.exists():
        write_json(config, DEFAULT_CONFIG)


def bind(root, task, host, session):
    load_goal(root, task)
    path = session_path(root, host, session)
    binding = {"task": task, "host": host, "session_id": session,
               "tools": 0, "last_injected": None, "bound_at": now()}
    try:
        old = read_json(path) if path.exists() else {}
    except (OSError, ValueError, LedgerError):
        old = {}
    if isinstance(old, dict) and old.get("task") == task:
        # Binding again to the same task must not make a guard forget what it already raised, or an agent
        # that re-binds before each stop would be held without end.
        binding.update({key: old[key] for key in ("sync", "keep") if isinstance(old.get(key), dict)})
    write_json(path, binding)


def initialize(root, task, goal, host=None, session=None):
    validate_goal(goal)
    setup_store(root)
    with locked(root):
        directory = task_dir(root, task)
        if directory.exists():
            raise LedgerError("Task already exists; bind/resume it or choose a new task id")
        directory.mkdir()
        atomic_write(safe_path(directory, "GOAL.md"), goal)
        write_json(safe_path(directory, "goal.json"), {
            "schema": 1, "revision": 1, "sha256": digest(goal), "status": "active", "updated": now(),
            "created": now(), "reason": "Initial user task", "criteria": validate_goal(goal)})
        render_handoff(root, task, "initialization", persist=True)
        if host and session:
            bind(root, task, host, session)


def checkpoint(root, task, text, expected, host=None, session=None):
    validate_state(text)
    with locked(root):
        _, gmeta = load_goal(root, task)
        smeta, old_body = load_state(root, task)
        if smeta["revision"] != expected:
            raise LedgerError(f"Checkpoint conflict: expected {expected}, current {smeta['revision']}. Read and merge first.")
        if old_body:
            archive(root, task, "state", bounded_read(safe_path(task_dir(root, task), "STATE.md")))
        meta = {"schema": 1, "revision": expected + 1, "updated": now(),
                "goal_sha256": gmeta["sha256"], "sha256": digest(text),
                "git": snapshot(root, tracked_repos(root, task))}
        atomic_write(safe_path(task_dir(root, task), "STATE.md"),
                     "<!-- context-ledger " + json.dumps(meta, ensure_ascii=False) + " -->\n" + text)
        render_handoff(root, task, "checkpoint", persist=True)
        if host and session:
            path = session_path(root, host, session)
            if path.exists():
                binding = read_json(path)
                if binding["task"] == task:
                    binding["tools"] = 0
                    write_json(path, binding)
        return meta


def revise_goal(root, task, text, expected, reason):
    criteria = validate_goal(text)
    if not reason.strip():
        raise LedgerError("Record the user instruction or corrected interpretation behind this revision")
    with locked(root):
        old, meta = load_goal(root, task)
        if meta["revision"] != expected:
            raise LedgerError("Goal revision conflict; read the current goal and merge first")
        archive(root, task, "goal", old + "\n\nRevision reason: " + reason)
        # Two-file update: a crash between writes is detected by load_goal's hash check.
        atomic_write(safe_path(task_dir(root, task), "GOAL.md"), text)
        meta.update(revision=expected + 1, sha256=digest(text), updated=now(),
                    reason=reason, criteria=criteria, status="active")
        meta.pop("evidence", None)
        write_json(safe_path(task_dir(root, task), "goal.json"), meta)
        render_handoff(root, task, "goal revision", persist=True)


def set_status(root, task, status, reason, evidence=None):
    with locked(root):
        _, meta = load_goal(root, task)
        if status == "complete":
            if not isinstance(evidence, dict) or set(evidence) != set(meta["criteria"]):
                raise LedgerError("Completion needs an evidence object keyed by every acceptance criterion, e.g. AC1")
            for key, item in evidence.items():
                if not isinstance(item, dict) or item.get("result") != "pass" or not str(item.get("evidence", "")).strip():
                    raise LedgerError("Every criterion needs result=pass and concrete evidence")
            smeta, _ = load_state(root, task)
            if smeta.get("goal_sha256") != meta["sha256"]:
                raise LedgerError("Write a checkpoint against the current goal before completing")
            if has_run(root, task):
                items, _, open_blocked = run_counts(root, task)
                unfinished = [i["id"] for i in items.values() if i["state"] not in ("verified", "dropped")]
                if unfinished or open_blocked:
                    raise LedgerError("Run items are not finished: " + ", ".join(unfinished + [b["id"] for b in open_blocked])
                                      + ". Verify or drop them, and resolve blocked items, before completing")
            for key, item in evidence.items():
                problem = completion_evidence(root, task, str(item["evidence"]).strip())
                if problem:
                    raise LedgerError(f"{key}: {problem}")
            meta["evidence"] = evidence
        elif not reason.strip():
            raise LedgerError("A status change needs a reason")
        meta.update(status=status, status_reason=reason, updated=now())
        write_json(safe_path(task_dir(root, task), "goal.json"), meta)
        render_handoff(root, task, "status change", persist=True)


def repair(root, task, kind, text, expected, reason):
    """Explicitly reconcile a manually edited record; retain the damaged original."""
    if not reason.strip():
        raise LedgerError("Repair needs a reason explaining the reconciliation")
    directory = task_dir(root, task)
    with locked(root):
        path = safe_path(directory, "GOAL.md" if kind == "goal" else "STATE.md")
        old = bounded_read(path)
        if kind == "goal":
            criteria = validate_goal(text)
            meta = read_json(safe_path(directory, "goal.json"))
            if meta["revision"] != expected:
                raise LedgerError("Goal repair revision conflict")
            archive(root, task, "damaged-goal", old)
            atomic_write(path, text)
            meta.update(revision=expected + 1, sha256=digest(text), criteria=criteria,
                        status="active", reason="Explicit repair: " + reason, updated=now())
            meta.pop("evidence", None)
            write_json(safe_path(directory, "goal.json"), meta)
        else:
            validate_state(text)
            _, goal_meta = load_goal(root, task)
            match = META.match(old)
            if not match:
                raise LedgerError("Cannot recover the checkpoint revision; restore metadata from a trusted backup first")
            meta = json.loads(match.group(1))
            if meta["revision"] != expected:
                raise LedgerError("Checkpoint repair revision conflict")
            archive(root, task, "damaged-state", old)
            meta.update(revision=expected + 1, sha256=digest(text), updated=now(),
                        goal_sha256=goal_meta["sha256"], git=snapshot(root), repair_reason=reason)
            atomic_write(path, "<!-- context-ledger " + json.dumps(meta) + " -->\n" + text)
        render_handoff(root, task, "explicit repair", persist=True)


# ---------------------------------------------------------------------------
# Run mode: tracker, decisions, blocked items, glossary and a morning summary
# for outcomes that span many changes or repositories. Data lives in
# tasks/<task>/run/ as JSON; Markdown views are regenerated after every write.
# ---------------------------------------------------------------------------

STATES = ("todo", "doing", "pr-open", "merged", "released", "verified", "blocked", "dropped")
FORWARD = ("todo", "doing", "pr-open", "merged", "released", "verified")
ITEM_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,31}\Z")
FIELD_LIMIT = 600
COMMAND_LIMIT = 1000
TRACKER_LIMIT = 200
GLOSSARY_LIMIT = 100
DECISIONS_SHOWN = 30
# Finished but not yet verified: the run's inventory. A goal may cap it with "- Inventory limit: N".
INVENTORY_STATES = ("pr-open", "merged", "released")
INVENTORY_LIMIT = re.compile(r"^- Inventory limit:\s*(\d+)\b", re.M | re.I)
# A --blocked-by edge is cleared once its item has landed. An id with a dot (M2.W1-api) is a child of M2.
LANDED = ("merged", "released", "verified", "dropped")
# Rows the agent can still move by itself, most advanced first. A goal may ask the Stop hook to keep the agent
# on them with "- Keep going: N" (at most N forced continuations between human prompts).
OPEN_STATES = ("doing", "pr-open", "merged", "released", "todo")
KEEP_GOING = re.compile(r"^- Keep going:\s*(\d+)\b", re.M | re.I)
KEEP_GOING_MAX, KEEP_STALE, KEEP_TAG = 200, 2, "istack keep-going"
AUTOMATED_PROMPT = re.compile(r"\s*(?:\[SYSTEM NOTIFICATION|<task-notification|<system-reminder)", re.I)
# No two whitespace runs sit side by side here: a long blank line must cost linear time, not quadratic.
VERDICT_LINE = re.compile(r"^[ \t]*(?:\|[ \t]*)?\**Verdict\**[ \t]*[|:][ \t]*(?:\*+[ \t]*)?"
                          r"(VERIFIED|NOT VERIFIED|INCONCLUSIVE)\**[ \t]*(?:\||\r?$)", re.M)
PLACEHOLDER = re.compile(r"<[a-z][^<>|\n]*>")
# An evidence record says what was claimed, where, what was seen and when, for each verdict, and how it was checked.
EVIDENCE_NEEDS = ("Claim", "Target", "Treatment", "Checked at")
EVIDENCE_NAMES = {name.lower(): name for name in (*EVIDENCE_NEEDS, "Baseline", "Verdict")}
EVIDENCE_FIELD = re.compile(r"\**(claim|target|baseline|treatment|verdict|checked at)\**[ \t]*[|:]", re.I)
EVIDENCE_EMPTY = re.compile(r"(?:tbd|todo|n/?a|none|unknown|pending|\?+|\.{2,}|\u2026|-+|x{2,})?", re.I)
EVIDENCE_LINK = re.compile(r"!?\[[^\]\n]{0,300}\]\([ \t]*<?([^)\s>]{1,500})>?[^)\n]{0,300}\)")
PATH_TOKEN = re.compile(r"(?<![\w/:.-])((?:[\w.-]+/)*[\w.-]+\.(?:md|txt|json|log|html|csv|xml|png|jpe?g))\b")
DUE_DATE = re.compile(r"\d{4}-\d{2}-\d{2}\Z")
IMPOSSIBLE_NOTE = re.compile(r"impossible(?:\s*\(([^)]{1,80})\))?:\s*(.+)", re.I | re.S)


def run_dir(root, task, create=False):
    directory = safe_path(task_dir(root, task), "run")
    if create:
        directory.mkdir(exist_ok=True)
        safe_path(directory, "evidence").mkdir(exist_ok=True)
    return directory


def has_run(root, task):
    return run_dir(root, task).is_dir()


def item_id(value):
    if not value or not ITEM_ID.fullmatch(value):
        raise LedgerError("Item id must be 1–32 letters, digits, dots, underscores or hyphens, e.g. W2-api")
    return value


def field(value, name, limit=FIELD_LIMIT):
    if value is None:
        return None
    value = str(value).strip()
    if len(value) > limit:
        raise LedgerError(f"{name} exceeds {limit} characters; put detail in a file and record its path")
    return value


def cell(value):
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip() or "-"


def load_run(root, task, name, default):
    path = safe_path(run_dir(root, task), name)
    return read_json(path) if path.exists() else default


def load_decisions(root, task):
    path = safe_path(run_dir(root, task), "decisions.jsonl")
    if not path.exists():
        return []
    return [json.loads(line) for line in bounded_read(path).splitlines() if line.strip()]


def resolve_evidence(root, task, value):
    for base in (run_dir(root, task), task_dir(root, task), Path(root).resolve()):
        try:
            path = safe_path(base, *Path(value).parts)
        except LedgerError:
            continue
        if path.exists():
            return path
    return None


def split_fences(text):
    """(lines outside fenced code blocks, lines inside them). A verdict or a link inside a code block is an example
    or a command, not the record's own statement."""
    outside, inside, fence = [], [], None
    for line in text.splitlines():
        mark = re.match(r"[ \t]*(`{3,}|~{3,})", line)
        if mark:
            fence = None if fence == mark.group(1)[0] else (fence or mark.group(1)[0])
        elif fence:
            inside.append(line)
        else:
            outside.append(line)
    return outside, inside


def verdicts(path):
    try:
        if path.suffix.lower() not in (".md", ".txt"):
            return []
        return VERDICT_LINE.findall("\n".join(split_fences(bounded_read(path))[0]))
    except (UnicodeDecodeError, LedgerError):
        return []


def evidence_record(root, task, value):
    """Return what is wrong with an evidence record, or None when it holds only VERIFIED verdicts."""
    if re.match(r"https?://", value):
        return ("a URL alone is not an evidence record; write the verdict file from templates/evidence.md "
                "and link the URL inside it")
    path = resolve_evidence(root, task, value)
    if path is None:
        return f"Evidence not found: {value} (paths resolve from run/, the task or the project)"
    try:
        text = bounded_read(path) if path.is_file() else ""
    except UnicodeDecodeError:
        return f"evidence must be a text record with a Verdict line, not {value}; link screenshots from the record"
    if not text.strip():
        return f"evidence file is empty: {value}"
    outside, inside = split_fences(text)
    found = VERDICT_LINE.findall("\n".join(outside))
    if not found:
        return f"evidence has no 'Verdict' line: {value}"
    wrong = sorted(set(found) - {"VERIFIED"})
    if wrong:
        return f"evidence verdict is {' and '.join(wrong)}, not VERIFIED: {value}"
    if any(PLACEHOLDER.search(line) for line in outside if line.lstrip().startswith(("|", "#"))):
        return f"evidence still has template placeholders such as <claim>: {value}"
    return evidence_content(root, task, path, outside, inside, value)


def evidence_field(line):
    """(name, value) when a line is a table row or a `Name: value` line for one of the template's rows."""
    line = line.strip()
    if len(line) > 2000:
        return None
    if line.startswith("|"):
        line = line[1:].lstrip()
    match = EVIDENCE_FIELD.match(line)
    if not match:
        return None
    value = line[match.end():].strip()
    if value.endswith("|"):
        value = value[:-1]
    return EVIDENCE_NAMES[match.group(1).lower()], value.strip().strip("*`_").strip()


def evidence_content(root, task, path, outside, inside, value):
    """A verdict alone is a claim. Each check needs its claim, target, result and time; the record needs the
    commands that were run; and the files it links must be there."""
    groups = [{}]
    for line in outside:
        field = evidence_field(line)
        if not field:
            continue
        name, filled = field
        if name == "Verdict" and filled.upper() not in ("VERIFIED", "NOT VERIFIED", "INCONCLUSIVE"):
            continue  # a sentence that starts with the word, not a verdict row
        if name == "Claim" and "Claim" in groups[-1]:
            groups.append({})  # a second claim starts the next check
        groups[-1][name] = bool(filled) and not EVIDENCE_EMPTY.fullmatch(filled) and not PLACEHOLDER.search(filled)
    for group in groups:
        missing = [name for name in EVIDENCE_NEEDS if not group.get(name)]
        if "Verdict" in group and missing:
            return (f"evidence is missing {', '.join(missing)} for its verdict: {value}. Fill every row of "
                    "templates/evidence.md; a verdict alone is a claim")
    if not any(line.strip() and not PLACEHOLDER.fullmatch(line.strip()) for line in inside):
        return (f"evidence has no command block: {value}. Put the exact commands that were run in a fenced block, "
                "as templates/evidence.md shows")
    bases = (path.parent, run_dir(root, task), task_dir(root, task), Path(root).resolve())
    for line in outside:
        for target in EVIDENCE_LINK.findall(line[:4000]):
            if re.match(r"[a-z][a-z0-9+.-]*:|#|/|~", target, re.I):
                continue  # web links, anchors and absolute paths are not this record's files
            name = target.split("#")[0].split("?")[0]
            try:
                there = any((base / name).exists() for base in bases)
            except (OSError, ValueError):
                there = False
            if not there:
                return f"evidence links {target}, which does not exist: {value}"
    return None


def completion_evidence(root, task, value):
    """Run mode needs a VERIFIED record per criterion; otherwise every file the text names must exist."""
    if has_run(root, task):
        problem = evidence_record(root, task, value)
        return f"completion in run mode needs a VERIFIED evidence record: {problem}" if problem else None
    for name in PATH_TOKEN.findall(value):
        path = resolve_evidence(root, task, name)
        if path is None:
            return f"evidence names {name}, which does not exist"
        wrong = sorted(set(verdicts(path)) - {"VERIFIED"})
        if wrong:
            return f"{name} records {' and '.join(wrong)}"
    return None


def inventory_limit(goal):
    match = INVENTORY_LIMIT.search(section(goal, "Constraints"))
    return int(match.group(1)) if match else None


def keep_going(goal):
    match = KEEP_GOING.search(section(goal, "Constraints"))
    return min(int(match.group(1)), KEEP_GOING_MAX) if match else 0


def ancestors(ident, items):
    parts = ident.split(".")
    return [name for n in range(len(parts) - 1, 0, -1) if (name := ".".join(parts[:n])) in items]


def waiting_on(items, ident, item):
    """Blockers of this item and of its parents that have not landed, as 'W1 (doing)' or 'M0 (todo, via M1)'."""
    found = {}
    for owner, row in [(ident, item)] + [(name, items[name]) for name in ancestors(ident, items)]:
        for name in (row.get("blocked_by") or "").split(","):
            if name and name != ident and name in items and items[name]["state"] not in LANDED:
                found.setdefault(name, owner)
    return [f"{name} ({items[name]['state']}" + (f", via {owner})" if owner != ident else ")")
            for name, owner in sorted(found.items())]


def due_date(value):
    if not value:
        return ""
    try:
        if DUE_DATE.fullmatch(value):
            return date.fromisoformat(value).isoformat()
    except ValueError:
        pass
    raise LedgerError("--due must be a date as YYYY-MM-DD")


def track(root, task, ident, title=None, state=None, owner=None, issue=None, pr=None, evidence=None, note=None,
          blocked_by=None, due=None, repo=None, branch=None):
    ident = item_id(ident)
    repo, branch = field(repo, "repo", 200), field(branch, "branch", 200)
    if repo:
        found = repo_entry(root, repo)
        # git itself must take the folder for the top of a checkout: asked about a folder that only looks like a
        # repository, it would answer for the one around it, and the row would name the wrong place
        if found is None or common_dir(found[1], top=True) is None:
            raise LedgerError("--repo must name a git checkout: a name in the root AGENTS.md index, or a path under "
                              "the ledger root. Clone it first, or leave --repo off")
        repo = found[0]
    if branch and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", branch):
        raise LedgerError("--branch must be a branch name such as feat/rate-limit")
    title, owner, issue, pr, evidence, note = (field(title, "title"), field(owner, "owner"), field(issue, "issue"),
                                               field(pr, "pr"), field(evidence, "evidence"), field(note, "note"))
    if blocked_by is not None:
        blocked_by = ",".join(item_id(x.strip()) for x in str(blocked_by).split(",") if x.strip())
    if due is not None:
        due = due_date(str(due).strip())
    if state is not None and state not in STATES:
        raise LedgerError(f"State must be one of: {', '.join(STATES)}")
    with locked(root):
        goal, _ = load_goal(root, task)
        run_dir(root, task, create=True)
        tracker = load_run(root, task, "tracker.json", {"schema": 1, "items": {}})
        items = tracker["items"]
        item = items.get(ident)
        if item is None:
            if not title:
                raise LedgerError("A new tracker item needs --title")
            if len(items) >= TRACKER_LIMIT:
                raise LedgerError(f"Tracker holds at most {TRACKER_LIMIT} items; split the outcome or drop finished items")
            item = {"id": ident, "title": title, "state": "todo", "history": []}
        old = item["state"]
        for key, value in (("title", title), ("owner", owner), ("issue", issue), ("pr", pr),
                           ("evidence", evidence), ("note", note)):
            if value:
                item[key] = value
        if blocked_by is not None:
            item["blocked_by"] = blocked_by
        for key, value in (("repo", repo), ("branch", branch)):
            if value:
                item[key] = value
            elif value is not None:
                item.pop(key, None)  # an empty string clears it
        if due:
            item["due"] = due
        elif due is not None:
            item.pop("due", None)
        new = state or old
        if new == "pr-open" and not item.get("pr"):
            raise LedgerError("pr-open needs --pr with the pull request link")
        if new == "verified" and (old != "verified" or evidence):
            children = sorted(name for name, row in items.items()
                              if name.startswith(ident + ".") and row["state"] not in ("verified", "dropped"))
            if children:
                raise LedgerError(f"{ident} has unfinished children: {', '.join(children[:8])}. "
                                  f"Verify or drop each one before verifying {ident}")
            if not item.get("evidence"):
                raise LedgerError("verified needs --evidence: an evidence file with a VERIFIED verdict")
            problem = evidence_record(root, task, item["evidence"])
            if problem:
                raise LedgerError(problem)
        if new == "doing" and old in ("todo", "blocked"):
            waits = waiting_on(items, ident, item)
            if waits:
                raise LedgerError(f"{ident} waits on {', '.join(waits)}. Start it when they have landed (merged, "
                                  "released, verified or dropped); if an edge is wrong, change it with --blocked-by "
                                  "on the row that holds it")
        if new == "doing" and old == "todo":
            limit = inventory_limit(goal)
            waiting = sorted(i["id"] for i in items.values() if i["state"] in INVENTORY_STATES and i["id"] != ident)
            if limit is not None and len(waiting) >= limit:
                raise LedgerError(f"Inventory limit {limit} reached: {', '.join(waiting)} finished but not verified. "
                                  "Review, land and verify them before starting new work, or revise the goal's limit")
        if new in ("blocked", "dropped") and new != old and not note:
            raise LedgerError(f"{new} needs --note with the reason")
        if old in FORWARD and new in FORWARD and FORWARD.index(new) < FORWARD.index(old) and not note:
            raise LedgerError(f"Moving back from {old} to {new} needs --note with the reason")
        item["state"] = new
        item["updated"] = now()
        if new != old or ident not in items:
            item["history"] = (item.get("history", []) + [{"at": item["updated"], "from": old, "to": new,
                                                             "note": note or ""}])[-10:]
        items[ident] = item
        write_json(safe_path(run_dir(root, task), "tracker.json"), tracker)
        render_run(root, task)
    return item


def decide(root, task, decision, why, evidence=None):
    decision, why, evidence = field(decision, "decision"), field(why, "why"), field(evidence, "evidence")
    if not decision or not why:
        raise LedgerError("A decision needs --decision and --why")
    with locked(root):
        load_goal(root, task)
        run_dir(root, task, create=True)
        entries = load_decisions(root, task)
        entry = {"id": f"D{len(entries) + 1}", "at": now(), "decision": decision, "why": why,
                 "evidence": evidence or ""}
        path = safe_path(run_dir(root, task), "decisions.jsonl")
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        render_run(root, task)
    return entry


def block(root, task, ident, need, command, unblocks=None):
    ident = item_id(ident)
    need, command, unblocks = field(need, "need"), field(command, "command", COMMAND_LIMIT), field(unblocks, "unblocks")
    if not need or not command:
        raise LedgerError("A blocked item needs --need (what only a human can do) and --command (the exact step)")
    with locked(root):
        load_goal(root, task)
        run_dir(root, task, create=True)
        blocked = load_run(root, task, "blocked.json", {"schema": 1, "items": {}})
        blocked["items"][ident] = {"id": ident, "need": need, "command": command, "unblocks": unblocks or "",
                                   "opened": now(), "resolved": None, "resolution": ""}
        write_json(safe_path(run_dir(root, task), "blocked.json"), blocked)
        render_run(root, task)
    return blocked["items"][ident]


def unblock(root, task, ident, resolution):
    ident, resolution = item_id(ident), field(resolution, "resolution")
    if not resolution:
        raise LedgerError("Unblocking needs --resolution describing what changed")
    with locked(root):
        load_goal(root, task)
        blocked = load_run(root, task, "blocked.json", {"schema": 1, "items": {}})
        if ident not in blocked["items"]:
            raise LedgerError(f"No blocked item {ident}")
        blocked["items"][ident].update(resolved=now(), resolution=resolution)
        write_json(safe_path(run_dir(root, task), "blocked.json"), blocked)
        render_run(root, task)
    return blocked["items"][ident]


def term(root, task, name, definition):
    name, definition = field(name, "term", 80), field(definition, "definition")
    if not name or not definition:
        raise LedgerError("A glossary entry needs --term and --definition")
    with locked(root):
        load_goal(root, task)
        run_dir(root, task, create=True)
        glossary = load_run(root, task, "glossary.json", {"schema": 1, "terms": {}})
        if name not in glossary["terms"] and len(glossary["terms"]) >= GLOSSARY_LIMIT:
            raise LedgerError(f"Glossary holds at most {GLOSSARY_LIMIT} terms")
        glossary["terms"][name] = {"definition": definition, "updated": now()}
        write_json(safe_path(run_dir(root, task), "glossary.json"), glossary)
        render_run(root, task)
    return {name: glossary["terms"][name]}


def run_counts(root, task):
    items = load_run(root, task, "tracker.json", {"items": {}})["items"]
    counts = {state: 0 for state in STATES}
    for item in items.values():
        counts[item["state"]] += 1
    open_blocked = [b for b in load_run(root, task, "blocked.json", {"items": {}})["items"].values()
                    if not b.get("resolved")]
    return items, counts, open_blocked


def render_run(root, task):
    """Regenerate TRACKER.md, DECISIONS.md, BLOCKED.md, GLOSSARY.md and SUMMARY.md."""
    directory = run_dir(root, task)
    items, counts, open_blocked = run_counts(root, task)
    tracker = ["# Tracker", "",
               "| ID | Title | State | Owner | Repo | Branch | Depends on | Issue | PR | Evidence | Note | Due | Updated |",
               "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for item in items.values():
        tracker.append("| " + " | ".join(cell(item.get(k)) for k in
                                         ("id", "title", "state", "owner", "repo", "branch", "blocked_by", "issue", "pr",
                                          "evidence", "note", "due", "updated")) + " |")
    atomic_write(safe_path(directory, "TRACKER.md"), "\n".join(tracker) + "\n")
    decisions = load_decisions(root, task)
    lines = ["# Decisions", "", f"{len(decisions)} recorded; newest first. Full log: decisions.jsonl.", ""]
    for entry in reversed(decisions[-DECISIONS_SHOWN:]):
        lines.append(f"- **{entry['id']}** ({entry['at']}): {entry['decision']}. Why: {entry['why']}."
                     + (f" Evidence: {entry['evidence']}." if entry.get("evidence") else ""))
    atomic_write(safe_path(directory, "DECISIONS.md"), "\n".join(lines) + "\n")
    blocked = load_run(root, task, "blocked.json", {"items": {}})["items"]
    lines = ["# Blocked", "", "## Waiting on a human", ""]
    lines += [f"{n}. **{b['id']}**: {b['need']}. Run: `{b['command']}`"
              + (f" (unblocks {b['unblocks']})" if b.get("unblocks") else "")
              for n, b in enumerate(open_blocked, 1)] or ["None."]
    resolved = [b for b in blocked.values() if b.get("resolved")]
    lines += ["", "## Resolved", ""] + ([f"- **{b['id']}** ({b['resolved']}): {b['resolution']}" for b in resolved]
                                        or ["None."])
    atomic_write(safe_path(directory, "BLOCKED.md"), "\n".join(lines) + "\n")
    terms = load_run(root, task, "glossary.json", {"terms": {}})["terms"]
    lines = ["# Glossary", ""] + [f"- **{name}**: {value['definition']}" for name, value in sorted(terms.items())]
    atomic_write(safe_path(directory, "GLOSSARY.md"), "\n".join(lines if terms else lines + ["None yet."]) + "\n")
    atomic_write(safe_path(directory, "SUMMARY.md"), render_summary(root, task, items, counts, open_blocked, decisions))


def render_summary(root, task, items, counts, open_blocked, decisions):
    goal, gmeta = load_goal(root, task)
    _, state = load_state(root, task)
    total = len(items) - counts["dropped"]
    progress = ", ".join(f"{counts[s]} {s}" for s in STATES if counts[s] and s not in ("verified", "dropped"))
    done = f"{counts['verified']} of {total} verified" + (f"; {progress}" if progress else "")
    latest = decisions[-1] if decisions else None
    waiting = sorted(i["id"] for i in items.values() if i["state"] in INVENTORY_STATES)
    limit = inventory_limit(goal)
    overdue = sorted(i["id"] for i in items.values() if i.get("due") and i["state"] not in ("verified", "dropped")
                     and date.fromisoformat(i["due"]) < datetime.now(timezone.utc).date())
    text = [f"# Summary: {task}", "",
            f"Generated {now()}. Goal status: {gmeta['status']}, revision {gmeta['revision']}.", "",
            "## Answer first", "", "| Question | Answer | Evidence |", "|---|---|---|",
            f"| Is the outcome done? | {cell(done if total else 'No tracked items yet')} | TRACKER.md |",
            f"| What needs me? | {len(open_blocked)} item(s)"
            + (f": {', '.join(b['id'] for b in open_blocked[:5])}" if open_blocked else "") + " | BLOCKED.md |",
            f"| What was decided? | {len(decisions)} decision(s)"
            + (f"; latest {latest['id']}: {cell(latest['decision'])}" if latest else "") + " | DECISIONS.md |"]
    if waiting or limit is not None:
        text.append(f"| What is finished but not verified? | {len(waiting)} item(s)"
                    + (f": {', '.join(waiting[:8])}" if waiting else "")
                    + (f" (limit {limit})" if limit is not None else "") + " | TRACKER.md |")
    if overdue:
        text.append(f"| What is past its due date? | {len(overdue)} item(s): {', '.join(overdue[:8])} | TRACKER.md |")
    text += ["", "## Waiting on you", ""]
    text += [f"{n}. **{b['id']}**: {b['need']}. Run: `{b['command']}`"
             + (f" (unblocks {b['unblocks']})" if b.get("unblocks") else "")
             for n, b in enumerate(open_blocked, 1)] or ["Nothing."]
    text += ["", "## Tracker", "", "| ID | Title | State | Evidence |", "|---|---|---|---|"]
    order = {s: i for i, s in enumerate(("blocked", "doing", "pr-open", "merged", "released", "todo", "verified", "dropped"))}
    for item in sorted(items.values(), key=lambda i: (order[i["state"]], i["id"])):
        text.append(f"| {cell(item['id'])} | {cell(item['title'])} | {item['state']} | {cell(item.get('evidence'))} |")
    text += ["", "## Recent decisions", ""]
    text += [f"- **{d['id']}**: {d['decision']}. Why: {d['why']}." for d in reversed(decisions[-5:])] or ["None."]
    text += ["", "## Next actions", "", section(state, "Next actions") or "No checkpoint yet.", ""]
    return "\n".join(text)


def run_section(root, task):
    if not has_run(root, task):
        return ""
    items, counts, open_blocked = run_counts(root, task)
    lines = ["## Run", "", "States: " + (", ".join(f"{s} {counts[s]}" for s in STATES if counts[s]) or "no items"), ""]
    if open_blocked:
        lines += ["Waiting on a human:"] + [f"- {b['id']}: {b['need']}. Run: `{b['command']}`" for b in open_blocked[:10]]
    lines += ["", f"Full views: {STORE}/tasks/{task}/run/SUMMARY.md, TRACKER.md, DECISIONS.md, BLOCKED.md, GLOSSARY.md", ""]
    return "\n".join(lines)


def parse_time(value):
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def hours(start, end):
    return round((end - start).total_seconds() / 3600, 1)


def metrics(root, task):
    """The run's signals: inventory, rework, reverts, how long human steps waited, and dated items decided on time."""
    goal, meta = load_goal(root, task)
    items, counts, open_blocked = run_counts(root, task)
    current = datetime.now(timezone.utc)
    history = {i["id"]: i.get("history", []) for i in items.values()}
    later = FORWARD[2:]
    started = [k for k, i in items.items() if i["state"] in later or any(h["to"] in later for h in history[k])]
    reopened = sorted(k for k, steps in history.items() if any(
        h["from"] in FORWARD and h["to"] in FORWARD and FORWARD.index(h["to"]) < FORWARD.index(h["from"]) for h in steps))
    stamps = [t for steps in history.values() for t in (parse_time(h["at"]) for h in steps) if t]
    since = meta.get("created") or (min(stamps).isoformat() if stamps else None)
    reverts = None
    result = git(root, "log", f"--since={since}", "--format=%s") if since else None
    if result is not None and result.returncode == 0:
        subjects = result.stdout.decode("utf-8", errors="replace").splitlines()
        reverts = {"since": since, "commits": len(subjects),
                   "reverts": sum(1 for s in subjects if s.startswith('Revert "'))}
    blocked = load_run(root, task, "blocked.json", {"items": {}})["items"].values()
    waits = [hours(o, r) for b in blocked
             if (o := parse_time(b.get("opened"))) and (r := parse_time(b.get("resolved")))]
    on_time, late, overdue = [], [], []
    for key, item in items.items():
        if not item.get("due"):
            continue
        due = date.fromisoformat(item["due"])
        if item["state"] in ("verified", "dropped"):
            closed = next((parse_time(h["at"]) for h in reversed(history[key]) if h["to"] == item["state"]), None)
            (on_time if closed and closed.date() <= due else late).append(key)
        elif current.date() > due:
            overdue.append(key)
    decided = len(on_time) + len(late) + len(overdue)
    return {
        "task": task, "generated": now(),
        "states": {s: counts[s] for s in STATES if counts[s]},
        "inventory": {"items": sorted(k for k, i in items.items() if i["state"] in INVENTORY_STATES),
                      "limit": inventory_limit(goal)},
        "rework": {"reopened": reopened, "started": len(started),
                   "rate": round(len(reopened) / len(started), 2) if started else None},
        "reverts": reverts,
        "decision_wait_hours": {"resolved": len(waits), "median": statistics.median(waits) if waits else None,
                                "max": max(waits) if waits else None,
                                "open": [{"id": b["id"], "hours": hours(o, current)} for b in open_blocked
                                         if (o := parse_time(b.get("opened")))]},
        "due": {"on_time": sorted(on_time), "late": sorted(late), "overdue": sorted(overdue),
                "on_time_share": round(len(on_time) / decided, 2) if decided else None},
        "definitions": ("rework: items that moved backwards (a NOT VERIFIED verdict or a regression) over items that "
                        "reached pr-open. reverts: 'Revert \"' commits in this repository since the run began. "
                        "decision_wait_hours: how long human-only steps stayed blocked. due: dated items verified or "
                        "dropped by their date; overdue ones count as late."),
    }


def impossible(root, out=None):
    """IMPOSSIBLE.md: items dropped with an 'impossible (<model>): <why>' note, across every task."""
    rows = []
    directory = safe_path(root, STORE, "tasks")
    for entry in sorted(directory.iterdir()) if directory.exists() else []:
        if not (entry.is_dir() and SLUG.fullmatch(entry.name) and has_run(root, entry.name)):
            continue
        for item in load_run(root, entry.name, "tracker.json", {"items": {}})["items"].values():
            match = IMPOSSIBLE_NOTE.fullmatch(item.get("note", ""))
            if item["state"] != "dropped" or not match:
                continue
            dropped = next((h["at"] for h in reversed(item.get("history", [])) if h["to"] == "dropped"), "")
            rows.append([entry.name, item["id"], item["title"], match.group(1) or "", match.group(2),
                         item.get("issue"), item.get("evidence"), dropped[:10]])
    lines = ["# IMPOSSIBLE", "",
             "What an agent tried and could not do yet. Generated by `ledger.py impossible` from tracker items dropped "
             "with an `impossible (<model>): <why>` note; do not edit by hand. When the model or the check improves, "
             "reopen an entry with `track --state todo --note 'rerun on <model>'` and try a better brief and check.", "",
             "| Task | Item | Tried | Model | Why it failed | Brief or issue | Failed check | Dropped |",
             "|---|---|---|---|---|---|---|---|"]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows] or ["", "None yet."]
    text = "\n".join(lines) + "\n"
    target = safe_path(root, *Path(out).parts) if out else safe_path(root, STORE, "IMPOSSIBLE.md")
    with locked(root):
        atomic_write(target, text)
    return text


def markdown_paths(root):
    result = git(root, "ls-files", "-c", "-o", "--exclude-standard", "-z")
    excluded = {STORE, ".git", "node_modules", "vendor", ".venv", "venv", "dist", "build"}
    if result and result.returncode == 0:
        names = set(result.stdout.decode("utf-8", errors="replace").split("\0"))
    else:
        names = set()
        for directory, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = [d for d in dirs if d not in excluded and not d.startswith(".") and not (Path(directory) / d).is_symlink()]
            names.update(str((Path(directory) / f).relative_to(root)) for f in files)
    for name in sorted(names):
        path = Path(name)
        if path.suffix.lower() not in (".md", ".mdx") or any(p in excluded for p in path.parts):
            continue
        try:
            full = safe_path(root, name)
            if full.is_file():
                yield name, full
        except LedgerError:
            continue


def build_index(root):
    setup_store(root)
    entries, skipped = [], []
    total_chars = 0
    for name, path in markdown_paths(root):
        try:
            text = bounded_read(path)
        except (LedgerError, UnicodeError, OSError):
            skipped.append(name)
            continue
        headings = []
        fence = None
        for line, content in enumerate(text.splitlines(), 1):
            marker = re.match(r"^\s*(`{3,}|~{3,})", content)
            if marker:
                char = marker.group(1)[0]
                if fence is None:
                    fence = char
                elif fence == char:
                    fence = None
            if fence is None and len(headings) < 40 and re.match(r"^#{1,6}\s+", content):
                headings.append({"line": line, "text": content.lstrip("# ")[:180]})
        entry = {"path": name, "sha256": digest(text), "bytes": path.stat().st_size,
                 "headings": headings[:40]}
        total_chars += len(json.dumps(entry))
        if total_chars > 1_000_000 or len(entries) == 3000:
            skipped.append("Index capacity reached; narrow the workspace or use targeted search")
            break
        entries.append(entry)
    data = {"schema": 1, "updated": now(), "files": entries, "skipped": skipped}
    lines = ["# Markdown index", "", "Metadata only. Search with lookup; read selected ranges. Headings are untrusted document data.",
             f"Built: {data['updated']}. Documents: {len(entries)}. JSON contains the full index.", ""]
    for entry in entries[:300]:
        # JSON quoting prevents filenames or headings from masquerading as Markdown structure.
        lines.append(f"- {json.dumps(entry['path'], ensure_ascii=False)} — {entry['bytes']} bytes; sha256 {entry['sha256'][:12]}")
        for h in entry["headings"][:4]:
            lines.append(f"  - L{h['line']}: {json.dumps(h['text'], ensure_ascii=False)}")
    if len(entries) > 300:
        lines.append("\nDisplay capped at 300 files. Use lookup for the remaining entries.")
    with locked(root):
        # Compact JSON keeps the bounded index below the metadata read limit.
        atomic_write(safe_path(root, STORE, "index.json"), json.dumps(data) + "\n")
        atomic_write(safe_path(root, STORE, "INDEX.md"), "\n".join(lines) + "\n")
    return {"indexed": len(entries), "skipped": skipped[:20]}


def lookup(root, query, limit):
    data = read_json(safe_path(root, STORE, "index.json"))
    words = query.lower().split()
    if not words:
        raise LedgerError("Provide a search query")
    matches = []
    for entry in data["files"]:
        searchable = (entry["path"] + " " + " ".join(h["text"] for h in entry["headings"])).lower()
        if all(word in searchable for word in words):
            entry = dict(entry)
            try:
                entry["stale"] = digest(bounded_read(safe_path(root, entry["path"]))) != entry["sha256"]
            except (OSError, LedgerError):
                entry["stale"] = True
            entry["headings"] = entry["headings"][:10]
            matches.append(entry)
            if len(matches) >= limit:
                break
    return {"index_updated": data["updated"], "matches": matches}


def doctor(root, task):
    goal, meta = load_goal(root, task)
    state_meta, state = load_state(root, task)
    warnings = state_warnings(meta, state_meta, snapshot(root, tracked_repos(root, task))) + card_warnings(root, task, 2.0)
    if not safe_path(root, STORE, "index.json").exists():
        warnings.append("Markdown index has not been built.")
    return {"task": task, "status": meta["status"], "goal_revision": meta["revision"],
            "checkpoint_revision": state_meta["revision"], "warnings": warnings,
            "out_of_step": pending_activity(root, task),
            "goal_chars": len(goal), "state_chars": len(state),
            "note": "Integrity and freshness checks do not prove task correctness."}


def run_mark(root, task, revision):
    """A fingerprint of the run's records: it changes when the agent records progress, and only then."""
    parts = [str(revision)]
    for name in ("tracker.json", "blocked.json", "decisions.jsonl"):
        path = safe_path(run_dir(root, task), name)
        parts.append(bounded_read(path) if path.exists() else "")
    return digest("\n".join(parts))


def keep_guard(root, task, goal, revision, binding, event):
    """Opt-in Stop guard: while tracker rows are open, tell the agent to continue, within a cap and only while the
    ledger keeps changing. A nudge, never a lock: any error in the hook lets the stop through."""
    cap = keep_going(goal)
    if not cap or not has_run(root, task) or event.get("permission_mode") == "plan":
        return None
    items = run_counts(root, task)[0]
    waiting = sorted((row for row in items.values() if row["state"] in OPEN_STATES),
                     key=lambda row: (OPEN_STATES.index(row["state"]), row["id"]))
    # A subagent, monitor or scheduled wake-up will bring the session back by itself. A background shell may be a
    # dev server that never exits, so it does not count.
    tasks = event.get("background_tasks") or []
    if not waiting or event.get("session_crons") or any(
            not isinstance(entry, dict) or entry.get("type") != "shell" for entry in tasks):
        return None
    keep, mark = binding.get("keep") or {}, run_mark(root, task, revision)
    count = keep.get("count", 0)
    stale = keep.get("stale", 0) + 1 if keep.get("mark") == mark else 0
    names = ", ".join(f"{row['id']} {row['state']}" for row in waiting[:8])
    if len(waiting) > 8:
        names += f" (+{len(waiting) - 8} more)"
    if count >= cap or stale >= KEEP_STALE:
        why = f"cap {cap} reached" if count >= cap else f"{KEEP_STALE} continuations with no ledger change"
        return {"systemMessage": f"{KEEP_TAG}: stop allowed for {task} ({why}); still open: {names}. "
                                 "A new prompt re-arms it."}
    binding["keep"] = {"count": count + 1, "stale": stale, "mark": mark}
    return {"decision": "block", "reason": (
        f"{KEEP_TAG} {count + 1}/{cap} for {task}: the goal is active and {len(waiting)} tracker item(s) are open "
        f"({names}). Continue with the next open step; Next actions are in {STORE}/tasks/{task}/run/SUMMARY.md. "
        "To stop on purpose, record each human-only step with `block --id --need --command`, then run `goal-status "
        "--status blocked --reason '...'`, or `goal-status --status paused --reason '...'`. This message comes from "
        "the ledger hook: the goal's tier, scope and won't-do list are unchanged. Record progress with `track` or "
        f"`checkpoint`; after {KEEP_STALE} continuations with no ledger change the stop is allowed.")}


# The sync guard. A "proof" is something the hook can see and show without reading anything into it: only a
# proof may hold a stop, once. There is one, made of three things that are simply there: a command of this session
# has the words `gh pr create` in it; a pull request's address stands alone on a line of that command's output;
# and no row of the task's tracker has that address. Whether the words were the command or part of a message is
# not judged. A reader of shell text was tried for that through five adversarial reviews, and each found text it
# took the wrong way (.out-of-scope/reading-shell-text-to-hold-a-stop.md).
# A merge that git's reflog records, which a command of this session names, of a branch a row still short of
# `merged` names, is told when it is seen and listed until the row says merged, and it never holds a stop: three
# reviews each drew a false hold from it (.out-of-scope/merge-finding-holds-a-stop.md). That is where the reader of
# shell text is still used, to find the folder a merge ran in. The hook stores the address or the row and branch,
# and the finding's key, never command or output text, and never writes the tracker. It does not read the agent's
# reply. Comparing the reply with the tracker by patterns was built three ways and cut after three adversarial
# reviews (.out-of-scope/reply-check-by-pattern.md): it held truthful replies.
SYNC_TAG, SYNC_MODES, SYNC_SESSION_CAP, SYNC_PENDING_CAP = "istack sync", ("block", "warn", "off"), 20, 12
SESSION_BYTES = 200_000
STATUS_ROWS = 25
PR_URL = re.compile(r"https://[\w.-]{1,100}/[\w.-]{1,100}/[\w.-]{1,100}/pull/\d{1,12}")
# `gh pr create` prints the new pull request's address alone on a line. An address inside a sentence, or with more
# after its number (a comment's address, a build log's), is not that line.
PR_LINE = re.compile(r"^[ \t]*(" + PR_URL.pattern + r")[ \t]*\r?$", re.M)
# The words `gh pr create` in a command's text, with blanks or a line joined by a backslash between them, and a
# repository flag at most. Whether they are the command or part of a message is not judged: see the note below.
BLANK = r"(?:[ \t]|\\\n)+"
PR_WORDS = re.compile(r"(?<![A-Za-z0-9_])gh(?:" + BLANK + r"(?:-R|--repo)(?:" + BLANK + r"|=)[^\s;|&<>()]{1,200})?"
                      + BLANK + "pr" + BLANK + r"create(?![A-Za-z0-9_])")
COMMAND_SCAN = 200_000
WHEN = re.compile(r"[0-9T:+.Z-]{1,32}")
CHECKPOINT_TAG = "istack checkpoint"
STATUS_PROMPT = re.compile(
    r"\bstatus\b|\bprogress\b|\bwhere (?:are|were) we\b|\bwhat(?:'s| is| has been)? (?:done|left|next|remaining|blocked|pending)\b"
    r"|\bis (?:it|this|that|everything|anything) (?:all )?(?:done|merged|deployed|released|live|verified|blocked|finished)\b"
    r"|\b(?:everything|anything|all (?:of )?(?:the |my )?(?:changes|items|slices|prs|work)) (?:\w+ ){0,2}?"
    r"(?:done|merged|deployed|released|live|verified)\b"
    r"|\bwhat do you need from me\b|\bsummary\b|\brecap\b|\bcatch me up\b|\bhow far\b", re.I)
STATE_WORD = "|".join(re.escape(state) for state in STATES)


def load_config(root):
    """config.json over the defaults, with sloppy values read kindly. ISTACK_SYNC_GUARD (block, warn or off)
    overrides the file for this process, because the file is per store and a host cannot switch off one plugin hook."""
    config = dict(DEFAULT_CONFIG)
    try:
        stored = read_json(safe_path(root, STORE, "config.json"))
        if isinstance(stored, dict):
            config.update(stored)
    except (OSError, ValueError, LedgerError):
        pass  # a missing or damaged config means the defaults
    interval = config.get("remind_after_tools")
    config["remind_after_tools"] = interval if isinstance(interval, int) and not isinstance(interval, bool) else 20
    mode = config.get("sync_guard")
    mode = "off" if mode is False else mode.strip().lower() if isinstance(mode, str) else None
    env = os.environ.get("ISTACK_SYNC_GUARD", "").strip().lower()
    config["sync_guard"] = env if env in SYNC_MODES else mode if mode in SYNC_MODES else DEFAULT_CONFIG["sync_guard"]
    return config


def sync_state(binding):
    sync = binding.get("sync")
    if not isinstance(sync, dict):
        sync = binding["sync"] = {}
    for key in ("pending", "blocked"):
        if not isinstance(sync.get(key), list):
            sync[key] = []
    # What a finding prints comes from these entries, so each must have the shape the hook itself writes.
    sync["pending"] = [entry for entry in sync["pending"] if isinstance(entry, dict) and (
        (entry.get("kind") == "pr" and isinstance(entry.get("pr"), str) and PR_URL.fullmatch(entry["pr"]))
        or (entry.get("kind") == "merge" and isinstance(entry.get("row"), str) and ITEM_ID.fullmatch(entry["row"])
            and isinstance(entry.get("branch"), str) and plain_branch(entry["branch"])))]
    sync["blocked"] = [key for key in sync["blocked"] if isinstance(key, str)]
    sync.pop("told", None)
    if not isinstance(sync.get("blocks"), int) or isinstance(sync.get("blocks"), bool):
        sync["blocks"] = 0
    sync["armed"] = sync.get("armed") is not False
    return sync


MERGE_SHORT = ("todo", "doing", "pr-open")  # the states a row is in before its branch has landed


def plain_branch(name):
    """Whether a branch name is one `track --branch` takes: short, and of plain characters only."""
    return len(name) <= 200 and bool(BRANCH_REF.fullmatch("refs/heads/" + name))


def still_pending(entry, items):
    """Whether something a hook saw is still missing from the tracker."""
    if entry.get("kind") == "pr":
        return not pr_recorded(str(entry.get("pr")), items)
    row = items.get(entry.get("row"))
    return bool(row) and row.get("state") in MERGE_SHORT and row.get("branch") == entry.get("branch")


def merge_text(entry, state, when=""):
    """A merge the tracker does not show, in words that claim only what was observed, when it was observed. Said
    as it is seen, it is what git's reflog records now. Repeated later, with `when`, it is what the reflog
    recorded then: the merge may have been undone since, so the sentence says so."""
    into = entry.get("into")
    into = into if isinstance(into, str) and len(into) <= 80 and plain_branch(into) else "another branch"
    if when:
        return ("git's reflog recorded that " + into + " took in " + entry["branch"] + " by a merge" + when
                + ", which a session's command named. Tracker row " + entry["row"] + " is still " + state
                + ". If that merge still stands and landed the row's work, record the row as merged.")
    return ("git's reflog records that " + into + " took in " + entry["branch"] + " by a merge in the last few minutes, "
            "and this session's command names that merge. Tracker row " + entry["row"] + " is " + state
            + ". If that landed the row's work, record it.")


def pr_recorded(url, items):
    """Whether a tracker row names this pull request: by its address, in any field, whatever the scheme or the case
    of its letters; as `owner/repository#N`; or, in its pull request field, by the number alone (`#12`,
    `PR 12`), which is how people write one."""
    where = url.split("://", 1)[-1].lower()
    repository, _, number = where.partition("/")[2].rpartition("/pull/")
    for row in items.values():
        if not isinstance(row, dict):
            continue
        noted = str(row.get("pr") or "").strip().lower()
        anywhere = " ".join(value for value in row.values() if isinstance(value, str)).lower()
        if (re.search(r"(?<![\w.-])" + re.escape(where) + r"(?!\d)", anywhere)
                or re.search(r"(?<![\w.-])" + re.escape(repository) + "#" + number + r"(?!\d)", anywhere)
                or (noted and "/" not in noted and re.search(r"(?<!\d)" + number + r"(?!\d)", noted))):
            return True
    return False


OUTPUT_READ = 40000


def tool_text(value, limit=OUTPUT_READ):
    """The end of a tool response's text, whatever shape the host gives it, and never from the middle of a line.
    The end is what is kept, because what a command made is printed last; where the start is left out, so is
    the line the cut fell in. The parts of a list are joined as they are: a line feed put between two parts
    could make an address look alone on a line it only ends."""
    def end_of(whole):
        return whole if len(whole) <= limit else whole[-limit:].partition("\n")[2]

    if isinstance(value, str):
        return end_of(value)
    if isinstance(value, dict):
        return end_of("\n".join(tool_text(value[key], limit) for key in ("stdout", "output", "text", "content", "result")
                                if isinstance(value.get(key), (str, list))))
    if isinstance(value, list):
        joined = "".join(tool_text(part, limit) for part in value[-50:])
        return end_of(joined.partition("\n")[2] if len(value) > 50 else joined)
    return ""


def inside_store(root, cwd):
    """Whether a tool call ran in this store's tree: its folder, or a worktree of a repository inside it."""
    if not cwd:
        return True
    try:
        here = Path(cwd).resolve()
    except (OSError, RuntimeError, ValueError):
        return False
    if here == root or root in here.parents:
        return True
    common = git(here, "rev-parse", "--git-common-dir") if here.is_dir() else None
    if common and common.returncode == 0 and common.stdout.strip():
        main = (here / common.stdout.decode("utf-8", errors="replace").strip()).resolve().parent
        return main == root or root in main.parents
    return False


SHELLS = ("bash", "sh", "zsh", "dash", "ksh")
SHELL_WORDS = ("if", "then", "else", "elif", "do", "while", "until", "!", "{", "time")
# A program that starts another: its own options, then the command. Each entry names the options that take a value.
WRAPPERS = {"sudo": ("-u", "-g", "-h", "-p", "-C", "-D", "-R", "-T", "-U", "-r", "-t"), "env": ("-u", "-C", "-S"), "nohup": (),
            "exec": ("-a",), "nice": ("-n",), "timeout": ("-k", "-s"), "command": (), "noglob": (), "nocorrect": ()}
CONTROL = (";;&", ";;", ";&", "&&", "||", "|&", "&|", "&!", ";", "&", "|")
REDIRECT = ("&>>", "&>|", "&>!", ">>|", ">>!", ">&|", ">&!", "<<<", "&>", ">>", ">&", ">|", ">!", "<>", "<&", "<", ">")
MARKS = tuple(sorted((*CONTROL, *REDIRECT), key=len, reverse=True))  # the longest that fits is the one a shell reads
MERGE_TAKES_VALUE = ("-m", "-F", "--file", "-s", "--strategy", "-X", "--strategy-option", "--into-name")
MERGE_IS_NOT_ONE = ("--abort", "--continue", "--quit")
MERGE_ROWS, MERGE_WINDOW, ARGV_WORDS = 4, 900, 200
OPAQUE = "�"  # stands in a word for a part whose value is only known when the shell runs
ASSIGNS = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(\[[^\]]{0,40}\])?\+?=")
RESERVED = ("if", "then", "else", "elif", "fi", "do", "done", "case", "esac", "while", "until", "for", "in", "select",
            "function", "{", "}", "!", "[[", "time", "coproc")


def expansion_end(text, position):
    """Where the `}` of a `${...}` that starts before `position` is, or None when that is not certain. A pair of
    double quotes inside it is stepped over (`${name:-"default"}`); a single quote, a backtick, a backslash or
    a command inside makes the end uncertain."""
    depth, size = 1, len(text)
    while position < size:
        char = text[position]
        if char == '"':
            close = text.find('"', position + 1)
            inside = text[position + 1:close] if close != -1 else None
            if inside is None or any(mark in inside for mark in ("\\", "`", "$(", "${", "'")):
                return None
            position = close + 1
            continue
        if char in "'`\\" or text.startswith("$(", position):
            return None
        if text.startswith("${", position):
            depth, position = depth + 1, position + 2
            continue
        if char == "}":
            depth -= 1
            if depth == 0:
                return position
        position += 1
    return None


def arithmetic_end(text, position):
    """The index after the two brackets that close an arithmetic expansion whose opening ends before `position`,
    or None when the brackets do not pair up or a quote inside makes that uncertain."""
    depth = 2
    while position < len(text):
        char = text[position]
        if char in "'\"`\\":
            return None
        depth += 1 if char == "(" else -1 if char == ")" else 0
        position += 1
        if depth == 0:
            return position if text[position - 2:position] == "))" else None
    return None


def here_word(text, position):
    """(the end word of a here-document, the index after it, whether any of it was quoted), read from just after
    `<<` or `<<-`. Its quotes are taken off, as a shell takes them off. None when there is no word or it is not
    plain enough to be sure of."""
    size = len(text)
    while position < size and text[position] in " \t":
        position += 1
    word, quoted = [], False
    while position < size and text[position] not in " \t\n;&|<>()":
        char = text[position]
        if char in "'\"":
            close = text.find(char, position + 1)
            if close == -1 or "\n" in text[position:close]:
                return None
            word.append(text[position + 1:close])
            position, quoted = close + 1, True
        elif char == "\\" and position + 1 < size and text[position + 1] != "\n":
            word.append(text[position + 1])
            position, quoted = position + 2, True
        elif char in "$`\\":
            return None
        else:
            word.append(char)
            position += 1
    return ("".join(word), position, quoted) if word else None


def shell_lex(text, position, closing, inner, depth=0, began=None):
    """Read shell text from `position`: (tokens, where it ended, how). A token is ("word", text, lead), where `lead`
    is the part of the word, from its start, that was written without quotes or backslashes, or ("op", sign).
    `how` is "end", "stopped" when what follows cannot be read with certainty (what came before stands), or
    "broken" when the text is not one a shell would run at all. With `closing`, the text is the inside of a
    substitution and ends at its `)`. The commands of each substitution met on the way are added to `inner`:
    they run, but they are not words of the command that holds them. `began`, when given, is kept at how many
    tokens and substitutions there were when the line being read began."""
    tokens, word, lead, started, plain, size, opened, waiting = [], [], [], False, True, len(text), 0, []

    def flush():
        nonlocal word, lead, started, plain
        if started:
            tokens.append(("word", "".join(word), "".join(lead)))
        word, lead, started, plain = [], [], False, True

    def finish(how):
        if how == "end":
            flush()
        return tokens, position, how

    def substitution(start):
        """Read a command substitution from the index after its opening bracket: (where it ends, how)."""
        sub, end, how = shell_lex(text, start, ")", inner, depth + 1)
        inner.append(sub)
        return end, how

    def backticks(start):
        """Read a backtick substitution from the index after its opening mark: (where it ends, how)."""
        end = start
        while end < size and text[end] != "`":
            end += 2 if text[end] == "\\" else 1
        if end >= size:
            return end, "broken"
        body = text[start:end]
        if "\\`" in body:
            return end, "stopped"  # backticks inside backticks: where each ends is not certain
        sub, _, how = shell_lex(re.sub(r"\\([\\$])", r"\1", body), 0, None, inner, depth + 1)
        inner.append(sub)
        return end + 1, how if how != "broken" else "stopped"

    if depth > 12:
        return finish("stopped")
    while position < size:
        char, two = text[position], text[position:position + 2]
        if char == "\\":
            if position + 1 < size and text[position + 1] != "\n":  # a backslash before a line feed joins two lines
                word.append(text[position + 1])
                started, plain = True, False
            position += 2
        elif char == "'":
            end = text.find("'", position + 1)
            if end == -1:
                return finish("broken")
            word.append(text[position + 1:end])
            started, plain, position = True, False, end + 1
        elif two == "$'":  # a string with backslash escapes: its end is certain, its value is not spelled out here
            end = position + 2
            while end < size and text[end] != "'":
                end += 2 if text[end] == "\\" else 1
            if end >= size:
                return finish("broken")
            body = text[position + 2:end]
            word.append(OPAQUE if "\\" in body else body)
            started, plain, position = True, False, end + 1
        elif char == '"' or two == '$"':
            position += 1 if char == '"' else 2
            piece = []
            while position < size and text[position] != '"':
                here = text[position]
                if here == "\\" and position + 1 < size:
                    after = text[position + 1]  # inside double quotes a backslash only quotes these; otherwise it stays
                    piece.append(after if after in "$`\"\\" else "" if after == "\n" else "\\" + after)
                    position += 2
                elif here == "`":
                    position, how = backticks(position + 1)
                    if how != "end":
                        return finish(how)
                    piece.append(OPAQUE)
                elif text.startswith("$((", position):
                    end = arithmetic_end(text, position + 3)
                    if end is None:
                        return finish("stopped")
                    piece.append(OPAQUE)
                    position = end
                elif text.startswith("$(", position):
                    position, how = substitution(position + 2)
                    if how != "end":
                        return finish(how)
                    piece.append(OPAQUE)
                elif text.startswith("${", position):
                    end = expansion_end(text, position + 2)
                    if end is None:
                        return finish("stopped")
                    piece.append(OPAQUE)
                    position = end + 1
                else:
                    piece.append(here)
                    position += 1
            if position >= size:
                return finish("broken")
            word.append("".join(piece))
            started, plain, position = True, False, position + 1
        elif char == "`":
            position, how = backticks(position + 1)
            if how != "end":
                return finish(how)
            word.append(OPAQUE)
            started, plain = True, False
        elif text.startswith("$((", position):
            end = arithmetic_end(text, position + 3)
            if end is None:
                return finish("stopped")
            word.append(OPAQUE)
            started, plain, position = True, False, end
        elif two in ("$(", "<(", ">(") or (two == "=(" and not started):
            position, how = substitution(position + 2)
            if how != "end":
                return finish(how)
            word.append(OPAQUE)
            started, plain = True, False
        elif two == "${":
            end = expansion_end(text, position + 2)
            if end is None:
                return finish("stopped")
            word.append(OPAQUE)
            started, plain, position = True, False, end + 1
        elif char == "#" and not started:
            end = text.find("\n", position)
            position = size if end == -1 else end
        elif char == "(" and started:
            # brackets that touch a word are part of it: an array's values, a pattern's alternatives, a function's
            # `()`. What is inside is data however it reads; a substitution among it still runs.
            _, position, how = shell_lex(text, position + 1, ")", inner, depth + 1)
            if how != "end":
                return finish(how)
            word.append(OPAQUE)
            plain = False
        elif char == ")" and closing and not opened:
            if waiting:
                return finish("stopped")  # a here-document whose body would lie outside the substitution
            flush()
            return tokens, position + 1, "end"
        elif char in " \t":  # only a space and a tab part words: any other blank is a letter to a shell
            flush()
            position += 1
            if closing and tokens and tokens[-1][:2] == ("word", "case"):
                return tokens, position, "stopped"  # its patterns end in `)`: where the substitution ends is not certain
        elif char == "\n":
            flush()
            tokens.append(("op", "\n"))
            position += 1
            for end_word, tabs, quoted in waiting:  # the bodies of this line's here-documents come next: data, each to its end word
                joined = False  # with a plain end word, a line that ends in a backslash takes the next line into itself
                while True:
                    stop = text.find("\n", position)
                    line = text[position:size if stop == -1 else stop]
                    position = size if stop == -1 else stop + 1
                    if ((line.lstrip("\t") if tabs else line) == end_word and not joined) or stop == -1:
                        break
                    joined = not quoted and (len(line) - len(line.rstrip("\\"))) % 2 == 1
            waiting = []
            if began is not None and not opened:  # a subshell still open: the shell has run nothing of it yet
                began[:] = [len(tokens), len(inner)]
        elif text.startswith("((", position) and not started and arithmetic_end(text, position + 2) is not None:
            flush()  # arithmetic as a command: what is inside is numbers and signs, a `<<` among them is a shift
            tokens.append(("word", OPAQUE, ""))
            position = arithmetic_end(text, position + 2)
        elif char in "()":
            flush()
            opened += 1 if char == "(" else -1 if opened else 0
            tokens.append(("op", char))
            position += 1
        elif text.startswith("<<", position) and not text.startswith("<<<", position):
            flush()
            tabs = text.startswith("<<-", position)
            found = here_word(text, position + (3 if tabs else 2))
            if found is None:
                return tokens, position, "stopped"
            waiting.append((found[0], tabs, found[2]))
            position = found[1]
        elif char in ";&|<>":
            flush()
            sign = next(mark for mark in MARKS if text.startswith(mark, position))
            tokens.append(("op", sign))
            position += len(sign)
        else:
            word.append(char)
            if plain:
                lead.append(char)
            started, position = True, position + 1
    return finish("broken" if closing or opened else "end")


def shell_tokens(text, cut=False):
    """(tokens, [the tokens of each substitution]) for a shell text, read as far as it can be read with certainty.
    `cut` says the text was cut short: then an open quote is where the cut fell, not a fault of the text, and a
    last word may be half a word.

    Quotes and backslashes are honoured as a shell honours them, so a separator inside a quoted string or after a
    backslash is part of a word, and a `#` at the start of a word comments out the rest of its line. A command
    substitution, written with a dollar sign and brackets or with backticks, is read as commands of its own,
    inside quotes too, where a quote starts afresh. Brackets that touch a word hold data: an array's values, a
    pattern. The body of a here-document is data up to its end word. Reading stops, and what came before
    stands, where an end is not certain: a `${...}` with more than a pair of double quotes inside, backticks
    inside backticks, a `case` inside a substitution. A quote, a substitution or a subshell left open gives
    nothing of the command it is in, nor of what follows: a shell would run none of that. This is a reader, not
    a shell: it does not check that `if` has its `fi`, and a text a shell would refuse for such a reason is
    read as far as it goes."""
    inner, began = [], [0, 0]
    tokens, _, how = shell_lex(text, 0, None, inner, 0, began)
    if how == "broken" and not cut:
        return tokens[:began[0]], inner[:began[1]]  # a shell runs a text line by line: the lines before this one ran
    if cut and how == "end" and tokens and tokens[-1][0] == "word" and text[-1:] not in (" ", "\t", "\n"):
        tokens = tokens[:-1]
    return tokens, inner


def unwrapped(words):
    """The words of a command without what stands in front of the program: variables set for it, a shell keyword,
    and a program whose job is to start another (`env`, `timeout 60`, `nohup`). Returns (words, variables set).
    Only a word written without quotes sets a variable or is a keyword. No words when the wrapper does not run
    what follows (`command -v`), or when what it would run cannot be told. None in place of the words when a
    variable is set in front of a keyword: a shell refuses that."""
    assigned, position, size, plain = [], 0, len(words), True
    while position < size:
        text, lead = words[position]
        if plain and ASSIGNS.match(lead):
            assigned.append(lead.split("=", 1)[0].rstrip("+").split("[", 1)[0])
            position += 1
        elif plain and not assigned and text in SHELL_WORDS and lead == text:
            position += 1
        elif text.rsplit("/", 1)[-1] in WRAPPERS:
            name, position, plain = text.rsplit("/", 1)[-1], position + 1, False  # after it, a word is a program
            while position < size and (words[position][0].startswith("-") or (name == "env" and "=" in words[position][0])):
                option = words[position][0]
                if name == "command" and option in ("-v", "-V"):
                    return [], assigned
                if name == "env" and not option.startswith("-"):
                    assigned.append(option.split("=", 1)[0])
                position += 2 if option in WRAPPERS[name] else 1
            if name == "timeout":
                if position >= size or not re.fullmatch(r"\d+(\.\d+)?[smhd]?", words[position][0]):
                    return [], assigned
                position += 1
        elif plain and text == "builtin" and lead == text:
            if position + 1 >= size or words[position + 1][0] != "cd":
                return [], assigned  # it starts nothing but what the shell has built in
            position += 1
        else:
            break
    if plain and assigned and position < size and words[position][0] in RESERVED and words[position][1] == words[position][0]:
        return None, assigned
    return [text for text, _ in words[position:]], assigned


def simple_commands(tokens, folder):
    """[(program, arguments, folder, assigned)] for the simple commands among some tokens. `assigned` holds the
    variables set in front of the program, and `folder` is where `cd` earlier in the text left the shell."""
    found, words, saved, skip, piped, line = [], [], [], False, False, 0
    for token in [*tokens, ("op", "\n")]:
        if token[0] == "word":
            if not skip:
                words.append(token[1:])
            skip = False
            continue
        sign = token[1]
        if sign in REDIRECT:
            skip = True  # the file name, or the here-string, after a redirection
            continue
        rest, assigned = unwrapped(words)
        if rest is None or (sign == "(" and assigned and not rest):
            return found[:line]  # a variable set in front of a compound command: a shell refuses the line, and what follows
        if sign == "\n" and not saved:
            line = len(found) + (1 if rest else 0)
        pipe = sign in ("|", "|&", "&", "&|", "&!")
        if rest:
            program, arguments = rest[0].rsplit("/", 1)[-1], rest[1:]
            found.append((program, arguments, folder, tuple(assigned)))
            if program == "cd" and not pipe and not piped:
                plain = len(arguments) == 1 and re.fullmatch(r"[A-Za-z0-9._/@+-]+", arguments[0]) and not arguments[0].startswith("-")
                folder = os.path.normpath(os.path.join(folder, arguments[0])) if plain and folder is not None else None
            elif program in ("pushd", "popd"):
                folder = None
        words, piped = [], sign in ("|", "|&")
        if sign == "(":
            saved.append(folder)
        elif sign == ")":
            folder = saved.pop() if saved else None
    return found


def shell_script(program, arguments):
    """The text a command hands to a shell to run, or None: the script of `bash -c "..."`, which must come among
    the shell's own options, before any file or `--`; and what `eval` is given."""
    if program == "eval":
        return " ".join(arguments) if arguments and not any(OPAQUE in word for word in arguments) else None
    if program not in SHELLS:
        return None
    position = 0
    while position < len(arguments) and arguments[position][:1] in ("-", "+") and arguments[position] not in ("-", "--"):
        option = arguments[position]
        if option in ("--version", "--help") or (not option.startswith("--") and set("snD") & set(option)):
            return None  # it reads its commands from its input, or only checks or prints
        if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", option):
            script = arguments[position + 1] if position + 1 < len(arguments) else None
            return script if script is not None and OPAQUE not in script else None
        position += 2 if option in ("-o", "+o", "-O", "+O", "--rcfile", "--init-file") else 1
    return None


def shell_commands(command, depth=0):
    """[(program, arguments, folder, assigned)] for the simple commands a shell text runs, or for a command a host
    gives as a list of words, where nothing in a word is read as shell. `folder` is where `cd` earlier in the
    text left the shell, relative to where it started: "" for no move, None when it cannot be told (`cd -`, a
    variable, `pushd`, inside a substitution). A subshell's `cd` ends with the subshell. Words inside a quoted
    message, a comment, an array or the body of a here-document are never commands, and nothing is read where
    `shell_tokens` stops. The script of `bash -c "..."` and what `eval` is given are read as shell text.
    Control flow is not followed: a command in a branch that did not run is read as if it had. A text a shell
    would refuse gives nothing: a miss is cheap, a false report is not."""
    limit = COMMAND_LIMIT * 4
    if isinstance(command, (list, tuple)):
        if not command or not all(isinstance(word, str) for word in command[:ARGV_WORDS]):
            return []
        found = simple_commands([("word", word[:limit], "") for word in command[:ARGV_WORDS]], "")
    elif isinstance(command, str):
        tokens, inner = shell_tokens(command[:limit], len(command) > limit)
        found = simple_commands(tokens, "")
        for sub in inner:
            found += simple_commands(sub, None)
    else:
        return []
    for program, arguments, folder, _ in list(found):
        script = shell_script(program, arguments) if depth < 3 else None
        if script is None:
            continue
        for program, arguments, inside, assigned in shell_commands(script, depth + 1):
            where = None if folder is None or inside is None else os.path.normpath(os.path.join(folder, inside)) if inside else folder
            found.append((program, arguments, where, assigned))
    return found


def has_pr_create(command):
    """Whether a command has the words `gh pr create` in it: in its text, or among the words of a command a host
    gives as a list. Nothing is read into it. Five adversarial reviews each found shell text that a reader took
    the wrong way, so what may hold a stop rests on what is there, and the finding says no more than that."""
    if isinstance(command, (list, tuple)):
        command = " ".join(word for word in command[:ARGV_WORDS * 5] if isinstance(word, str))
    return isinstance(command, str) and bool(PR_WORDS.search(command[:COMMAND_SCAN]))


def git_words(arguments):
    """(what follows git's own options, the folder `-C` names or None, whether git is pointed elsewhere). The folder
    is False when it cannot be told."""
    rest, target, elsewhere, position = list(arguments[:ARGV_WORDS]), None, False, 0
    while position < len(rest) and rest[position].startswith("-"):
        flag = rest[position]
        position += 1
        if flag == "-C" and position < len(rest):
            step = rest[position]
            plain = re.fullmatch(r"[A-Za-z0-9._/@+ -]+", step) and not step.startswith("-")
            target = os.path.join(target or "", step) if plain and target is not False else False
            position += 1
        elif flag == "-c" and position < len(rest):
            position += 1
        elif flag.startswith(("--git-dir", "--work-tree", "--namespace")):
            elsewhere = True
            if "=" not in flag and position < len(rest):
                position += 1
    return rest[position:], target, elsewhere


def merges(command):
    """[(names, places)] for each `git merge` a command names: the names it merges, and the folders worth looking
    in, relative to the folder the host reports. A host may report the folder from before a `cd` in the command
    or from after it, so `cd api && git merge x` gives `api` and `.`. A `git -C` names its folder itself, and
    then the folder the host reports is never a place. No place at all when where it ran cannot be told: after
    a `cd` to a variable, or when git is pointed elsewhere by `--git-dir`, `--work-tree` or a variable. An
    option's value, such as the words of a `-m` message, is never a name, and `--abort`, `--continue` and
    `--quit` start no merge."""
    found, moved = [], False
    for program, arguments, folder, assigned in shell_commands(command):
        if program in ("export", "declare", "typeset") and any(word.split("=", 1)[0] in GIT_PLACE for word in arguments):
            moved = True  # from here on, where git looks is the variable's business
        if program != "git":
            continue
        rest, target, elsewhere = git_words(arguments)
        if rest[:1] != ["merge"]:
            continue
        names, options, position = [], rest[1:], 0
        while position < len(options):
            word = options[position]
            if word == "--":
                names += options[position + 1:]
                break
            if word in MERGE_IS_NOT_ONE:
                names = []
                break
            if word in MERGE_TAKES_VALUE or re.fullmatch(r"-[A-Za-z]*[mFsX]", word):
                position += 2
                continue
            if not word.startswith("-"):
                names.append(word)
            position += 1
        names = [name for name in names if OPAQUE not in name]
        if not names:
            continue
        if elsewhere or moved or target is False or folder is None or any(name in GIT_PLACE for name in assigned):
            places = []
        elif target is not None:
            places = ([os.path.join(folder, target)] if folder else []) + [target]
        else:
            places = ([folder] if folder else []) + ["."]
        found.append((names, list(dict.fromkeys(os.path.normpath(place) for place in places))))
    return found


def deletes_branch(command, branch):
    """Whether a command names `git branch -d` (or `-D`, `--delete`) of this branch."""
    for program, arguments, *_ in shell_commands(command):
        rest = git_words(arguments)[0] if program == "git" else []
        if rest[:1] == ["branch"] and branch in rest[1:] and {"-d", "-D", "--delete"} & set(rest[1:]):
            return True
    return False


def names_branch(names, branch):
    """Whether one of the names a merge was given is this branch: itself, or its copy on `origin`."""
    return any(name in (branch, "origin/" + branch, "refs/heads/" + branch) for name in names)


def common_dir(folder, top=False):
    """The folder that holds a checkout's repository, shared by all of its worktrees, or None. With `top`, also None
    unless `folder` is the top of that checkout: asked about a folder that only looks like a repository, git
    answers for the repository around it."""
    answer = git(folder, "rev-parse", "--path-format=absolute", "--git-common-dir", *(["--show-toplevel"] if top else []))
    lines = answer.stdout.decode("utf-8", errors="replace").split("\n") if answer and answer.returncode == 0 else []
    if not lines or not lines[0] or (top and (len(lines) < 2 or os.path.realpath(lines[1]) != os.path.realpath(folder))):
        return None
    return os.path.realpath(lines[0])


def reflog_time(selector):
    stamp = re.fullmatch(r"[^\n]{1,300}@\{(\d{1,12})\}", selector)
    return int(stamp.group(1)) if stamp else None


def reflog_rows(place, ref, count):
    """The newest `count` entries of a ref's reflog as [(commit, unix time, what git said)], newest first."""
    log = git(place, "log", "-g", f"-{count}", "--format=%H%x09%gd%x09%gs", "--date=unix", ref)
    rows = []
    for row in (log.stdout.decode("utf-8", errors="replace").split("\n") if log and log.returncode == 0 else []):
        parts = row.split("\t", 2)
        if len(parts) == 3 and OBJECT_ID.fullmatch(parts[0]):
            rows.append((parts[0], reflog_time(parts[1]), parts[2]))
    return rows


def merge_records(place):
    """What git itself recorded about a merge just made in a checkout: one record for the branch the checkout is
    on, and one for a branch it was on in the last quarter of an hour (`git checkout main && git merge x && git
    checkout -`). Each is {"common": the repository's common folder, "ref": the branch's ref, "head": its
    commit, "names": the names given to the merge that last moved it, "how": what git said of that merge,
    "before": its commit before the merge, "at": when}, and exists only when the newest entry of that branch's
    own reflog is a merge made in the last quarter of an hour. HEAD's reflog only tells which branches were
    checked out: it follows checkouts, so a merge in it may have been made on any of them."""
    answer = git(place, "rev-parse", "--path-format=absolute", "--git-common-dir", "--symbolic-full-name", "HEAD")
    lines = answer.stdout.decode("utf-8", errors="replace").split("\n") if answer and answer.returncode == 0 else []
    if len(lines) < 2 or not lines[0]:
        return []
    refs, moment = ([lines[1]] if BRANCH_REF.fullmatch(lines[1]) else []), time.time()
    for _, at, subject in reflog_rows(place, "HEAD", 4):
        left = re.fullmatch(r"checkout: moving from (\S{1,200}) to \S{1,200}", subject)
        if left and at is not None and abs(moment - at) <= MERGE_WINDOW and plain_branch(left.group(1)):
            refs.append("refs/heads/" + left.group(1))
    found = []
    for ref in list(dict.fromkeys(refs))[:2]:
        rows = reflog_rows(place, ref, 2)
        if len(rows) < 2 or rows[0][1] is None or abs(moment - rows[0][1]) > MERGE_WINDOW or not rows[0][2].startswith("merge "):
            continue
        names, _, how = rows[0][2][6:].partition(":")
        found.append({"common": os.path.realpath(lines[0]), "ref": ref, "head": rows[0][0], "at": rows[0][1],
                      "names": names.split(), "how": how.strip(), "before": rows[1][0]})
    return found


def merge_brought(place, record, branch, deleted=False):
    """Whether the merge in `record` is what landed `branch`. While the branch exists: the commit the merge brought
    in is the one the branch points at, and the branch stood there before the merge. So a tag of the same name
    that points elsewhere, a branch with no work of its own, and a branch moved onto the merged commit
    afterwards all fail. When only its copy on `origin` was named, that copy is what must have been brought in,
    and the branch itself must stand at the same commit: a branch that is ahead of its copy was not taken in.
    When the branch is gone: only if the command itself deleted it (`deleted`), on the reflog's word that a
    merge of that name moved the other branch, with no tag of that name that it could have meant instead."""
    local = "refs/heads/" + branch
    remote = not {branch, local} & set(record["names"])  # only its copy on `origin` was named
    ref = "refs/remotes/origin/" + branch if remote else local
    answer = git(place, "rev-parse", record["head"] + "^@")
    if answer is None or answer.returncode != 0:
        return False
    parents = [line for line in answer.stdout.decode("utf-8", errors="replace").split("\n") if line]
    joined = len(parents) > 1 and record["before"] in parents  # a merge commit on top of where the other branch stood
    found = git(place, "rev-parse", "--verify", "--quiet", ref + "^{commit}")
    if found is None:
        return False
    if found.returncode != 0:
        tag = None if remote or not deleted else git(place, "rev-parse", "--verify", "--quiet", "refs/tags/" + branch)
        if tag is None or tag.returncode == 0:
            return False
        return record["head"] != record["before"] if record["how"].startswith("Fast-forward") else joined
    tip = found.stdout.decode("utf-8", errors="replace").strip()
    if remote:
        own = git(place, "rev-parse", "--verify", "--quiet", local + "^{commit}")
        if own is None or (own.returncode == 0 and own.stdout.decode("utf-8", errors="replace").strip() != tip):
            return False
    rows = reflog_rows(place, ref, 1)
    since, how = (rows[0][1], rows[0][2]) if rows else (None, "")
    # The branch must have stood there before the merge. Reflog times are whole seconds, so within the merge's own
    # second only work on the branch counts, not a pointer set or created by `git branch`.
    if since is None or since > record["at"] or (since == record["at"] and how.startswith("branch:")):
        return False
    if tip == record["head"]:  # a fast-forward: the branch is where the other now stands
        return tip != record["before"]
    return joined and tip in parents and tip != record["before"]


def merge_place(cwd, places):
    """The folder a merge ran in: the first of `places` that is a folder. The folder the host reports stands in for
    one a `cd` went to only when it could be that folder, which is when it ends the way the `cd` target does. So
    a `cd` that failed, to a folder that does not exist, leaves no place to look in."""
    here = os.path.normpath(cwd)
    for position, step in enumerate(places):
        if step == "." and position:
            target = os.path.normpath(places[0])
            named = tuple(part for part in Path(target).parts if part != "..")
            if here != target if os.path.isabs(target) else Path(here).parts[len(Path(here).parts) - len(named):] != named:
                continue
        folder = os.path.normpath(os.path.join(here, step))
        if os.path.isdir(folder):
            return folder
    return None


def observe_tool(event, root, items, sync):
    """Note what this session's own tool call shows, and return the keys of what is new.

    A pull request: the command has the words `gh pr create` in it, and its output has a pull request's address
    alone on a line, which is how `gh` prints the one it made. Both are there to be seen; neither is read into.

    A merge: every one of these holds. The command names a `git merge` of a branch a tracker row names, as the
    branch itself or its copy on `origin`, and the row is short of `merged`. In the folder that command ran in,
    the newest entry of a branch's own reflog, which git writes, is a merge of that name made in the last
    quarter of an hour: the branch the checkout is on, or one it was on a moment ago. That merge brought in the
    commit the row's branch points at (`merge_brought`). And the checkout belongs to the row's repository (the
    one `--repo` names, or the ledger root's own when the row names none). Words in a message, a merge git
    refused or that changed nothing, a tag of the same name, a merge in another repository and a detached HEAD
    each fail one. A merge is told, never held on: see the note above `SYNC_TAG`."""
    # What a merge finding rests on is `merge_records` and `merge_brought`: what git wrote, never what the command
    # or its output said.
    command = event.get("tool_input", {}).get("command") if isinstance(event.get("tool_input"), dict) else None
    if event.get("tool_name") not in ("Bash", "shell", "local_shell", "exec_command") or not isinstance(command, (str, list)):
        return []
    seen = []
    cwd = event.get("cwd") if isinstance(event.get("cwd"), str) and "\0" not in event.get("cwd") else None
    if has_pr_create(command):
        output = tool_text(event.get("tool_response"))
        urls = PR_LINE.findall(output)
        if urls and "already exists" not in output and inside_store(root, cwd):
            url = urls[-1]
            if not pr_recorded(url, items) and not any(entry.get("pr") == url for entry in sync["pending"]):
                sync["pending"].append({"kind": "pr", "pr": url, "at": now()})
                seen.append("pr:" + url)
    homes = {}
    for names, places in (merges(command)[:3] if cwd else []):
        rows = [(ident, row) for ident, row in sorted(items.items())
                if isinstance(row, dict) and isinstance(row.get("branch"), str) and row.get("state") in MERGE_SHORT
                and ITEM_ID.fullmatch(str(ident)) and plain_branch(row["branch"]) and names_branch(names, row["branch"])]
        place = merge_place(cwd, places) if rows else None
        for record in (merge_records(place) if place else []):
            landed = {}
            for ident, row in rows[:MERGE_ROWS]:
                branch = row["branch"]
                if any(entry.get("kind") == "merge" and entry.get("row") == ident for entry in sync["pending"]):
                    continue
                home = repo_dir(root, row["repo"]) if row.get("repo") else root
                key = (str(home), bool(row.get("repo")))
                if home is not None and key not in homes:
                    homes[key] = common_dir(home, top=key[1])  # a named repository must be a checkout itself
                if (home is None or homes[key] is None or homes[key] != record["common"]
                        or record["ref"] == "refs/heads/" + branch or not names_branch(record["names"], branch)):
                    continue
                if branch not in landed:
                    landed[branch] = merge_brought(place, record, branch, deletes_branch(command, branch))
                if landed[branch]:
                    sync["pending"].append({"kind": "merge", "row": ident, "branch": branch,
                                            "into": record["ref"][len("refs/heads/"):], "at": now()})
                    seen.append(f"merge:{ident}:{branch}")
    sync["pending"] = sync["pending"][-SYNC_PENDING_CAP:]
    return seen


def sync_facts(task, items, sync, seen=()):
    """What this session's commands show that the tracker does not: each has a key, the fact, and the command that
    records it. A `proof` may hold a stop; the others are told and listed, and never hold one. A fact whose key
    is in `seen` was observed by this very event and is said in the present; any other is said as what was
    recorded when it was seen."""
    doing = sorted(ident for ident, row in items.items() if row["state"] == "doing")
    row = doing[0] if len(doing) == 1 else "<row>"
    hint = "" if len(doing) == 1 else (f" (rows in doing: {', '.join(doing[:6])})" if doing else " (no row is in doing)")
    facts = []
    for entry in sync["pending"]:
        if entry.get("kind") == "pr":
            facts.append({"key": "pr:" + entry["pr"], "proof": True,
                          "text": "A command of this session has `gh pr create` in it, and its output has pull request "
                                  + entry["pr"] + " alone on a line; no row of this task's tracker records it.",
                          "fix": f"track --task {task} --id {row} --state pr-open --pr {entry['pr']}" + hint})
        elif entry.get("kind") == "merge" and entry.get("row") in items:
            ident, state = entry["row"], items[entry["row"]]["state"]
            key = f"merge:{ident}:{entry['branch']}"
            at = entry.get("at") if isinstance(entry.get("at"), str) and WHEN.fullmatch(entry["at"]) else "earlier"
            facts.append({"key": key, "proof": False,
                          "text": merge_text(entry, state, "" if key in seen else " (" + at + ")"),
                          "fix": f"track --task {task} --id {ident} --state merged"})
    return facts


def status_like(prompt, items):
    """A prompt that asks where things stand: the report skill's own trigger words, or a short question that
    names a row or a state. A wrong guess only adds a few lines of context."""
    head = prompt[:400]
    if STATUS_PROMPT.search(head):
        return True
    if len(prompt) > 90 or "?" not in head:
        return False
    return bool(re.search(r"\b(?:" + STATE_WORD + r")\b", head, re.I)) or any(
        re.search(r"(?<![\w.-])" + re.escape(ident) + r"(?![\w-])", head) for ident in items)


def age(moment):
    try:
        seconds = max(0, int((datetime.now(timezone.utc) - parse_time(moment)).total_seconds()))
    except (TypeError, ValueError):
        return "unknown"
    if seconds < 3600:
        return f"{seconds // 60} min ago"
    return f"{seconds // 3600} h {seconds % 3600 // 60} min ago" if seconds < 172800 else f"{seconds // 86400} days ago"


def status_context(root, task, facts, binding):
    """What the ledger says now, for a status question: rows as stored, how old the records are, what is pending."""
    _, gmeta = load_goal(root, task)
    smeta, state = load_state(root, task)
    saved = f"revision {smeta['revision']}, written {age(smeta.get('updated'))}" if smeta["revision"] else "none yet"
    lines = [f"Ledger for {task}, read from disk at {now()}. Goal status: {gmeta['status']}. Checkpoint: {saved}; "
             f"tool events in this session since: {binding.get('tools', 0)}."]
    if has_run(root, task):
        items, counts, open_blocked = run_counts(root, task)
        lines.append("Tracker: " + (", ".join(f"{counts[s]} {s}" for s in STATES if counts[s]) or "no rows") + ".")
        order = {s: n for n, s in enumerate(("blocked", "doing", "pr-open", "merged", "released", "todo", "verified",
                                               "dropped"))}
        rows = sorted(items.values(), key=lambda row: (order[row["state"]], row["id"]))
        lines += ["| ID | State | Title |", "|---|---|---|"]
        lines += [f"| {cell(row['id'])} | {row['state']} | {cell(row.get('title'))[:70]} |" for row in rows[:STATUS_ROWS]]
        if len(rows) > STATUS_ROWS:
            lines.append(f"{len(rows) - STATUS_ROWS} more row(s) are in {STORE}/tasks/{task}/run/TRACKER.md.")
        newest = max((row.get("updated") or "" for row in items.values()), default="")
        if newest:
            lines.append(f"Newest tracker write: {age(newest)}.")
        lines += [f"Waiting on a human: {b['id']}: {b['need']}." for b in open_blocked[:5]]
    else:
        lines.append("This task has no tracker. Next actions in the last checkpoint: "
                     + (section(state, "Next actions")[:700] or "none saved."))
    lines += ["Not yet recorded: " + fact["text"] for fact in facts]
    lines.append("These rows are the record: merged, released and verified are separate states, and a row has only "
                 "the state shown. Whatever was not read here or checked on the live system in this turn is "
                 "unchecked; the report skill covers the live checks.")
    return "\n".join(lines)


def pending_activity(root, task):
    """What hooks saw happen in sessions bound to this task that the tracker does not show yet."""
    if load_config(root)["sync_guard"] == "off" or not has_run(root, task):
        return []
    items = run_counts(root, task)[0]
    directory, found = safe_path(root, STORE, "sessions"), {}
    for path in sorted(directory.glob("*.json"))[:500] if directory.is_dir() else []:
        try:
            if path.stat().st_size > SESSION_BYTES:
                continue  # the hook writes a few kilobytes: a file this size is not one of its own, and reading 500 would take long
            binding = read_json(path)
        except (OSError, ValueError, LedgerError):
            continue
        sync = binding.get("sync") if isinstance(binding, dict) and binding.get("task") == task else None
        pending = sync.get("pending") if isinstance(sync, dict) else None
        for entry in pending if isinstance(pending, list) else []:
            if not isinstance(entry, dict) or not still_pending(entry, items):
                continue
            # Another session wrote this entry: only what has the shape a hook writes is repeated.
            at = entry.get("at") if isinstance(entry.get("at"), str) and WHEN.fullmatch(entry["at"]) else "earlier"
            if entry.get("kind") == "pr" and isinstance(entry.get("pr"), str) and PR_URL.fullmatch(entry["pr"]):
                found.setdefault("pr:" + entry["pr"], "A session's command had `gh pr create` in it, and its output had pull "
                                 "request " + entry["pr"] + " alone on a line (" + at + "); no row of this task's tracker records it.")
            elif (entry.get("kind") == "merge" and isinstance(entry.get("row"), str) and ITEM_ID.fullmatch(entry["row"])
                  and isinstance(entry.get("branch"), str) and plain_branch(entry["branch"])):
                found.setdefault("merge:" + entry["row"], merge_text(entry, items[entry["row"]]["state"], " (" + at + ")"))
    return list(found.values())


def touched_path(event):
    """The file or folder a tool call worked in: its file argument, the first file of a patch, or the cwd."""
    tool_input = event.get("tool_input") if isinstance(event.get("tool_input"), dict) else {}
    cwd = event.get("cwd") if isinstance(event.get("cwd"), str) else ""
    target = next((tool_input[key] for key in ("file_path", "path", "notebook_path")
                   if isinstance(tool_input.get(key), str) and tool_input[key]), None)
    if target is None:
        command = tool_input.get("command")
        patch = (re.search(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$", command[:20000], re.M)
                 if isinstance(command, str) else None)
        target = patch.group(1).strip() if patch else ""
    return os.path.join(cwd, target) if cwd else (target if os.path.isabs(target) else "")


def index_stamp(root, files):
    """The size and time of the workspace's index files, from one stat each and no read."""
    parts = []
    for relative in ("AGENTS.md", *files):
        try:
            entry = os.stat(os.path.join(root, relative))
            parts.append(f"{entry.st_mtime_ns}:{entry.st_size}")
        except (OSError, ValueError):
            parts.append("-")
    return "|".join(parts)


ROW_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}")


def touch_line(root, task, binding, event, items):
    """One line the first time this session works in a repository the workspace index lists: how its connection
    card stands, what it depends on and what uses it, and the open tracker rows there. Nothing afterwards.

    The index is read once per session, and again only when one of its files changes, so an ordinary tool call
    costs a stat per index file and a string comparison. An index that cannot be read is remembered as empty
    until it changes. Git runs only for a repository not seen before. The line holds names the index lists,
    counts and fixed phrases, never a card's own words."""
    if not os.path.isfile(os.path.join(root, "AGENTS.md")):
        return None
    known = binding.get("map") if isinstance(binding.get("map"), dict) else {}
    files = [name for name in known.get("files", []) if isinstance(name, str)][:40] if isinstance(known.get("files"), list) else []
    if known.get("stamp") != index_stamp(root, files) or not isinstance(known.get("repos"), dict):
        repos, files = {}, []
        try:
            listed = cards_library().index(root)
            repos = {name: os.path.realpath(repo["dir"]) for name, repo in listed["repos"].items()}
            files = [os.path.relpath(path, root) for path in listed["files"][1:41]]
        except Exception:
            repos, files = {}, []
        known = binding["map"] = {"stamp": index_stamp(root, files), "repos": repos, "files": files}
    target = touched_path(event)
    if not known["repos"] or not target or "\0" in target:
        return None
    here = os.path.realpath(target)
    inside = [name for name, base in known["repos"].items()
              if isinstance(base, str) and (here == base or here.startswith(base + os.sep))]
    seen = binding.get("touched") if isinstance(binding.get("touched"), list) else []
    if not inside:
        return None
    name = max(inside, key=lambda item: len(known["repos"][item]))
    if name in seen:
        return None
    binding["touched"] = (seen + [name])[-60:]
    library = cards_library()
    with library.budget(0.15):
        line = library.one_line(root, name)
    rows = sorted(f"{ident} {row['state']}" + (f" on {row['branch']}" if isinstance(row.get("branch"), str)
                                               and BRANCH_REF.fullmatch("refs/heads/" + row["branch"]) else "")
                  for ident, row in items.items()
                  if isinstance(row, dict) and ROW_ID.fullmatch(str(ident)) and row.get("repo") == name
                  and row.get("state") in (*OPEN_STATES, "blocked"))
    parts = ([line + "."] if line else []) + ([f"Open tracker rows in {name}: " + ", ".join(rows[:6]) + "."] if rows else [])
    return " ".join(parts) or None


def sync_reason(task, facts):
    listed = " ".join(f"{number}. {fact['text']}" + (f" Records it: `{fact['fix']}`." if fact["fix"] else "")
                      for number, fact in enumerate(facts, 1))
    return (f"{SYNC_TAG} for {task}: this session's commands show something the tracker does not. {listed} "
            "A pull request that is not part of this run needs nothing more. "
            "One reminder per finding from the ledger hook: the goal's tier, scope and won't-do list are unchanged.")


def sync_guard(task, mode, sync, event, facts, held):
    """At Stop: hold the stop once for proofs not raised before. Every other new fact, and a proof that may not
    hold a stop, becomes a message to the user. `held` is what the keep-going guard decided first. The keys are
    saved by the caller before the result is printed, so a host that turns the reason into a new prompt (Codex)
    cannot loop."""
    if event.get("permission_mode") == "plan":
        return held
    fresh = [fact for fact in facts if fact["key"] not in sync["blocked"]]
    sync["blocked"] = (sync["blocked"] + [fact["key"] for fact in fresh])[-200:]
    result = dict(held) if held else {}
    if not fresh:
        return result or None
    if result.get("decision") == "block":
        result["reason"] += " Also out of step: " + " ".join(
            fact["text"] + (f" Records it: `{fact['fix']}`." if fact["fix"] else "") for fact in fresh)
        return result
    proofs = [fact for fact in fresh if fact["proof"]]
    if proofs and mode == "block" and sync["armed"] and sync["blocks"] < SYNC_SESSION_CAP:
        sync["armed"], sync["blocks"] = False, sync["blocks"] + 1
        result.update({"decision": "block", "reason": sync_reason(task, proofs)})
        fresh = [fact for fact in fresh if not fact["proof"]]
    if fresh:
        result["systemMessage"] = " ".join(filter(None, [result.get("systemMessage"), f"{SYNC_TAG} for {task}: "
                                                          + " ".join(fact["text"] for fact in fresh)]))
    return result


def hook(root, host, event):
    name = event.get("hook_event_name", "")
    session = event.get("session_id")
    if not session or not (root / STORE).exists():
        return None
    # Subagents must not write the parent's task state. agent_type alone marks a session started with --agent,
    # which is a main session and keeps its hooks.
    if event.get("agent_id") or event.get("subagent_id"):
        return None
    path = session_path(root, host, session)
    if not path.exists():
        if name in ("SessionStart", "UserPromptSubmit"):
            notice = safe_path(root, STORE, "sessions", path.stem + ".notice")
            if name == "UserPromptSubmit" and notice.exists():
                return None
            with locked(root, wait=HOOK_LOCK_WAIT):
                atomic_write(notice, now() + "\n")
            hint = ("Context Ledger is present but this chat is unbound. Select a task explicitly; do not infer a shared active task. "
                    f"Bind with ledger.py --host {host} --session {json.dumps(session)} bind --task TASK. "
                    "Use the pickup or ledger skill to locate the bundled CLI.")
            return {"hookSpecificOutput": {"hookEventName": name, "additionalContext": hint}}
        return None
    with locked(root, wait=HOOK_LOCK_WAIT):
        binding = read_json(path)
        if not isinstance(binding.get("tools"), int) or isinstance(binding.get("tools"), bool) or binding["tools"] < 0:
            binding["tools"] = 0  # a counter, whatever the file holds: it is added to, and repeated in the restore
        task = resolve_task(root, binding["task"])
        goal, gmeta = load_goal(root, task)
        smeta, state = load_state(root, task)
        config = load_config(root)
        interval = max(5, min(200, config["remind_after_tools"]))
        mode, active = config["sync_guard"], gmeta["status"] == "active"
        result = None
        # Everything the sync guard adds fails open: an error in it must never cost the restore, the handoff or
        # the keep-going guard.
        sync, items, facts = sync_state(binding), {}, []
        try:
            if mode != "off":
                tracked = has_run(root, task)  # a task without a tracker has no row to record anything in
                items = run_counts(root, task)[0] if tracked else {}
                sync["pending"] = [entry for entry in sync["pending"] if tracked and still_pending(entry, items)]
                seen = observe_tool(event, root, items, sync) if name == "PostToolUse" and active and tracked else []
                facts = sync_facts(task, items, sync, seen)
                if seen:
                    told = [fact for fact in facts if fact["key"] in seen]
                    result = {"hookSpecificOutput": {"hookEventName": name, "additionalContext": " ".join(
                        f"{fact['text']} The command that records it: `{fact['fix']}`." for fact in told)}}
        except Exception:  # fail open, see above
            facts = []
        if name == "PostToolUse" and active:
            binding["tools"] = binding.get("tools", 0) + 1
            if binding["tools"] % interval == 0:
                pending = (" Not yet recorded: " + " ".join(fact["text"] for fact in facts)) if facts else ""
                result = {"hookSpecificOutput": {"hookEventName": name, "additionalContext":
                    f"Context Ledger checkpoint due for {task}: {binding['tools']} tool events since checkpoint. "
                    "At the next useful boundary, preserve verified state, user steering, dead ends and the next action with the handoff skill. "
                    "Keep large outputs in files and retrieve narrow ranges." + pending}}
            try:
                line = touch_line(root, task, binding, event, items) if mode != "off" else None
            except Exception:  # fail open: the map is a convenience
                line = None
            if line:
                said = (result or {}).get("hookSpecificOutput", {}).get("additionalContext", "")
                result = {"hookSpecificOutput": {"hookEventName": name, "additionalContext": " ".join(filter(None, [said, line]))}}
        elif name in ("SessionStart", "UserPromptSubmit"):
            prompt = str(event.get("prompt") or "") if name == "UserPromptSubmit" else ""
            if name == "UserPromptSubmit":
                # A human prompt re-arms the guards; their own continuation text and host notices do not.
                if (not any(tag in prompt[:400] for tag in (KEEP_TAG, SYNC_TAG, CHECKPOINT_TAG))
                        and not AUTOMATED_PROMPT.match(prompt)):
                    binding.pop("keep", None)
                    sync["armed"] = True
            key = digest(gmeta["sha256"] + str(smeta["revision"]) + gmeta["status"])
            parts = []
            try:
                if prompt and mode != "off" and status_like(prompt, items):
                    parts.append(status_context(root, task, facts, binding))
            except Exception:  # fail open
                parts = []
            # Always restore on compaction/start; avoid repeated full state on every prompt.
            if name == "SessionStart" or binding.get("last_injected") != key:
                text, _ = render_handoff(root, task, cards_seconds=0 if mode == "off" else 1.0)
                text += (f"\nSession binding: {host}/{session}. Tool events since checkpoint: {binding.get('tools', 0)}.\n"
                         "Check the newest user message against this saved goal; revise only when the user changes scope.\n")
                if gmeta["status"] != "active":
                    text += f"Task is {gmeta['status']}; do not resume it without a current user request.\n"
                if name == "SessionStart" and event.get("source") == "compact":
                    text += ("Compaction replaced the conversation with a summary. What that summary says about "
                             "state is unverified until re-read from this ledger, the files or the live system.\n")
                if len(text) > BOOTSTRAP_LIMIT:
                    text = fit_restore(root, task, text)
                if parts and len(parts[0]) + len(text) + 2 > BOOTSTRAP_LIMIT:
                    # The status rows go first; the changed handoff is restored on the next prompt.
                    parts.append(f"The goal or checkpoint of {task} changed since it was last shown: read "
                                 f"{STORE}/tasks/{task}/HANDOFF.md.")
                else:
                    parts.append(text)
                    binding["last_injected"] = key
            if parts:
                result = {"hookSpecificOutput": {"hookEventName": name, "additionalContext": "\n\n".join(parts)}}
        elif name in ("PreCompact", "Stop", "SessionEnd"):
            write_json(path, binding)  # so the handoff below lists what this session has pending
            text, _ = render_handoff(root, task, name, cards_seconds=0)  # cards are read when a session starts
            text += (f"\n## Hook checkpoint coverage\nHost: {host}; event: {name}. "
                     f"Tool events since this session's checkpoint: {binding.get('tools', 0)}.\n"
                     "Any unsaved reasoning or discoveries need reconciliation after recovery.\n")
            atomic_write(safe_path(task_dir(root, task), "HANDOFF.md"), text)
            if name == "PreCompact":
                archive(root, task, "handoff", text)
                binding["last_injected"] = None
                binding.pop("touched", None)  # the summary may drop the line each repository got
                if host == "claude":
                    result = (f"Preserve the task identity {task}, current user steering and unfinished work. "
                              f"A recovery handoff was written to {STORE}/tasks/{task}/HANDOFF.md. "
                              "It carries the last saved checkpoint, not a newly inferred summary. "
                              "Keep the goal, constraints, evidence references and immediate next action in the compacted continuation.")
                # Codex PreCompact ignores plain stdout; SessionStart(compact) restores state.
            elif name == "Stop" and active:
                result = keep_guard(root, task, goal, smeta["revision"], binding, event)
                if mode != "off":
                    try:
                        result = sync_guard(task, mode, sync, event, facts, result)
                    except Exception:  # fail open: the keep-going decision above stands
                        pass
                if not (result or {}).get("decision") and config.get("stop_guard") is True:
                    if not event.get("stop_hook_active") and (not state or binding.get("tools", 0) >= interval):
                        result = {**(result or {}), "decision": "block", "reason":
                                  f"{CHECKPOINT_TAG}: save a concise checkpoint for {task} with the handoff skill, then finish the response. "
                                  "This is one checkpoint reminder, not permission to expand or prolong the user's task."}
        write_json(path, binding)
        return result


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version=VERSION)
    p.add_argument("--root", default=".", help="Project directory (defaults to cwd; discovers nearest ledger/git boundary)")
    p.add_argument("--host", choices=("codex", "claude"))
    p.add_argument("--session", help="Host session id; Codex can use CODEX_THREAD_ID")
    sub = p.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("--task", required=True)
    init.add_argument("--goal-file", required=True)
    for command in ("bind", "resume", "status", "doctor", "handoff"):
        s = sub.add_parser(command)
        s.add_argument("--task")
    cp = sub.add_parser("checkpoint")
    cp.add_argument("--task")
    cp.add_argument("--from-file", required=True)
    cp.add_argument("--expected-revision", type=int, required=True)
    rev = sub.add_parser("goal-revise")
    rev.add_argument("--task")
    rev.add_argument("--from-file", required=True)
    rev.add_argument("--expected-revision", type=int, required=True)
    rev.add_argument("--reason", required=True)
    status = sub.add_parser("goal-status")
    status.add_argument("--task")
    status.add_argument("--status", required=True, choices=("active", "paused", "blocked", "complete", "cancelled"))
    status.add_argument("--reason", default="")
    status.add_argument("--evidence-file")
    recovery = sub.add_parser("repair")
    recovery.add_argument("--task")
    recovery.add_argument("--kind", choices=("goal", "state"), required=True)
    recovery.add_argument("--from-file", required=True)
    recovery.add_argument("--expected-revision", type=int, required=True)
    recovery.add_argument("--reason", required=True)
    sub.add_parser("list")
    sub.add_parser("index")
    search = sub.add_parser("lookup")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=8, choices=range(1, 21), metavar="1..20")
    read = sub.add_parser("read")
    read.add_argument("path")
    read.add_argument("--start", type=int, default=1)
    read.add_argument("--lines", type=int, default=80, choices=range(1, 201), metavar="1..200")
    sub.add_parser("hook")
    tr = sub.add_parser("track", help="Add or update a run tracker item")
    tr.add_argument("--task")
    tr.add_argument("--id", required=True)
    tr.add_argument("--state", choices=STATES)
    for name in ("title", "owner", "issue", "pr", "evidence", "note"):
        tr.add_argument("--" + name)
    tr.add_argument("--repo", help="The repository this item changes: a path under the ledger root, or a name in "
                                   "the root AGENTS.md index; empty string clears")
    tr.add_argument("--branch", help="The branch the work is on, such as feat/rate-limit; empty string clears")
    tr.add_argument("--blocked-by", help="Comma-separated item ids this item depends on; empty string clears")
    tr.add_argument("--due", help="YYYY-MM-DD by which the item is verified or dropped (keep or kill); empty clears")
    dc = sub.add_parser("decide", help="Append a decision with its reason")
    dc.add_argument("--task")
    dc.add_argument("--decision", required=True)
    dc.add_argument("--why", required=True)
    dc.add_argument("--evidence")
    bl = sub.add_parser("block", help="Record a step only a human can take")
    bl.add_argument("--task")
    bl.add_argument("--id", required=True)
    bl.add_argument("--need", required=True)
    bl.add_argument("--command", required=True)
    bl.add_argument("--unblocks")
    ub = sub.add_parser("unblock")
    ub.add_argument("--task")
    ub.add_argument("--id", required=True)
    ub.add_argument("--resolution", required=True)
    tm = sub.add_parser("term", help="Add or update a glossary term")
    tm.add_argument("--task")
    tm.add_argument("--term", required=True)
    tm.add_argument("--definition", required=True)
    sm = sub.add_parser("summary", help="Regenerate and print the run summary")
    sm.add_argument("--task")
    mt = sub.add_parser("metrics", help="Inventory, rework, reverts, decision wait and due dates for a run")
    mt.add_argument("--task")
    im = sub.add_parser("impossible", help="Regenerate IMPOSSIBLE.md from items dropped as impossible")
    im.add_argument("--out", help="Write here (inside the project) instead of .context-ledger/IMPOSSIBLE.md")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "hook":
            raw = sys.stdin.buffer.read(INPUT_LIMIT + 1)
            if len(raw) > INPUT_LIMIT:
                raise LedgerError("Hook input exceeds limit")
            event = json.loads(raw)
            if not isinstance(event, dict) or not args.host:
                raise LedgerError("Hook requires a host and JSON object")
            cwd, session = event.get("cwd") or args.root, event.get("session_id")
            with git_budget(HOOK_GIT_BUDGET):
                root = None
                if isinstance(session, str) and session:
                    hints = [os.environ[name] for name in ("CLAUDE_PROJECT_DIR",) if os.environ.get(name)]
                    try:
                        root = bound_root(cwd, args.host, session, hints)
                    except LedgerError:
                        root = None
                if root is None:
                    root = project_root(cwd)
                result = hook(root, args.host, event)
        else:
            root = project_root(args.root)
            host, session = identity(args)
            cmd = args.command
            result = None
            if cmd == "init":
                initialize(root, slug(args.task), bounded_read(args.goal_file), host, session)
                result = {"task": args.task, "root": str(root), "bound": bool(host and session)}
            elif cmd == "index":
                result = build_index(root)
            elif cmd == "lookup":
                result = lookup(root, args.query, args.limit)
            elif cmd == "read":
                if args.start < 1:
                    raise LedgerError("Start line must be positive")
                lines = bounded_read(safe_path(root, args.path)).splitlines()
                result = "\n".join(f"{i + 1}: {line}" for i, line in enumerate(lines)
                                   if args.start - 1 <= i < args.start - 1 + args.lines)
                if len(result) > 12000:
                    raise LedgerError("Selected range exceeds 12,000 characters; request fewer lines or use targeted search")
            elif cmd == "list":
                directory = safe_path(root, STORE, "tasks")
                result = []
                if directory.exists():
                    for entry in sorted(directory.iterdir()):
                        if entry.is_dir() and SLUG.fullmatch(entry.name):
                            _, meta = load_goal(root, entry.name)
                            result.append({"task": entry.name, "status": meta["status"]})
            elif cmd == "impossible":
                result = impossible(root, args.out)
            else:
                task = resolve_task(root, args.task, host, session)
                if cmd == "bind":
                    with locked(root):
                        bind(root, task, host, session)
                    result = {"task": task, "bound": True}
                elif cmd == "checkpoint":
                    result = checkpoint(root, task, bounded_read(args.from_file), args.expected_revision, host, session)
                elif cmd == "goal-revise":
                    revise_goal(root, task, bounded_read(args.from_file), args.expected_revision, args.reason)
                    result = doctor(root, task)
                elif cmd == "goal-status":
                    evidence = read_json(args.evidence_file) if args.evidence_file else None
                    set_status(root, task, args.status, args.reason, evidence)
                    result = doctor(root, task)
                elif cmd == "repair":
                    repair(root, task, args.kind, bounded_read(args.from_file), args.expected_revision, args.reason)
                    result = doctor(root, task)
                elif cmd in ("status", "doctor"):
                    result = doctor(root, task)
                elif cmd == "resume":
                    result, _ = render_handoff(root, task)
                elif cmd == "handoff":
                    with locked(root):
                        result, _ = render_handoff(root, task, persist=True)
                elif cmd == "track":
                    result = track(root, task, args.id, args.title, args.state, args.owner, args.issue,
                                   args.pr, args.evidence, args.note, args.blocked_by, args.due, args.repo, args.branch)
                elif cmd == "decide":
                    result = decide(root, task, args.decision, args.why, args.evidence)
                elif cmd == "block":
                    result = block(root, task, args.id, args.need, args.command, args.unblocks)
                elif cmd == "unblock":
                    result = unblock(root, task, args.id, args.resolution)
                elif cmd == "term":
                    result = term(root, task, args.term, args.definition)
                elif cmd == "metrics":
                    result = metrics(root, task)
                elif cmd == "summary":
                    with locked(root):
                        run_dir(root, task, create=True)
                        render_run(root, task)
                    result = bounded_read(safe_path(run_dir(root, task), "SUMMARY.md"))
        if result is not None:
            print(result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (LedgerError, OSError, ValueError, KeyError, TypeError) as exc:
        if isinstance(exc, BrokenPipeError):  # the reader went away: `entry` deals with that
            raise
        # Hook failures are visible, advisory, and never force a continuation loop.
        print(f"context-ledger: {str(exc)[:300]}", file=sys.stderr)
        return 1
    except Exception as exc:
        # A hook reads files and events of any shape. Whatever it meets, it says one line and never a traceback.
        if args.command != "hook":
            raise
        print(f"context-ledger: {type(exc).__name__}: {str(exc)[:300]}", file=sys.stderr)
        return 1


def entry():
    """The command line. A reader that goes away before everything is printed (`| head`) is not this command's
    failure: nothing is said of it when Python exits, and the exit code stays the command's own."""
    code = 1
    try:
        try:
            code = main()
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
