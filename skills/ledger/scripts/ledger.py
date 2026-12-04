#!/usr/bin/env python3
"""Local, bounded task memory and run ledger for coding agents (istack). Python 3.10+, stdlib only."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime, timezone

VERSION = "0.4.0"
STORE = ".context-ledger"
GOAL_LIMIT = 4000
STATE_LIMIT = 7000
INPUT_LIMIT = 2_000_000
BOOTSTRAP_LIMIT = 14000
HISTORY_KEEP = 20
LOCK_STALE_SECONDS = 120
HEADINGS = ("Current state", "Decisions", "Verification", "Dead ends", "Next actions", "Open questions")
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,63}\Z")
META = re.compile(r"\A<!-- context-ledger (\{[^\n]*\}) -->\n")
DEFAULT_CONFIG = {"remind_after_tools": 20, "stop_guard": False}


class LedgerError(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def digest(value):
    if isinstance(value, str):
        value = value.encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def bounded_read(path, limit=INPUT_LIMIT):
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


def git(root, *args):
    try:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                              timeout=8, check=False)
    except (OSError, subprocess.TimeoutExpired):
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


@contextlib.contextmanager
def locked(root):
    location = safe_path(root, STORE, ".lock")
    busy = LedgerError("Ledger busy: retry shortly; inspect .lock before removing a stale lock")
    try:
        location.mkdir()
    except FileExistsError:
        # A holder killed mid-write (a hook past its timeout) leaves the lock behind. No ledger call holds it this long.
        try:
            stale = time.time() - location.stat().st_mtime > LOCK_STALE_SECONDS
            if stale:
                (location / "owner.json").unlink(missing_ok=True)
                location.rmdir()
                location.mkdir()
        except OSError:
            stale = False
        if not stale:
            raise busy from None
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


def snapshot(root):
    """Metadata only. A dirty signature is not proof of unchanged file contents."""
    head = git(root, "rev-parse", "HEAD")
    branch = git(root, "branch", "--show-current")
    status = git(root, "status", "--porcelain=v1", "--untracked-files=normal")
    raw = status.stdout if status and status.returncode == 0 else b""
    return {"head": head.stdout.decode().strip() if head and head.returncode == 0 else "unavailable",
            "branch": branch.stdout.decode().strip() if branch and branch.returncode == 0 else "unavailable",
            "dirty": bool(raw), "status_sha256": digest(raw),
            "status": raw.decode("utf-8", errors="replace")[:1600],
            "status_truncated": len(raw) > 1600,
            "git_available": bool(status and status.returncode == 0)}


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
    if not current["git_available"]:
        warnings.append("Git metadata is unavailable; verify files directly.")
    return warnings


def render_handoff(root, task, reason="manual", persist=False):
    goal, gmeta = load_goal(root, task)
    smeta, state = load_state(root, task)
    current = snapshot(root)
    warnings = state_warnings(gmeta, smeta, current)
    text = (f"# Handoff: {task}\n\nGenerated: {now()} ({reason})\n"
            f"Goal revision: {gmeta['revision']}; status: {gmeta['status']}; checkpoint: {smeta['revision']}\n"
            f"Checkpoint written: {smeta.get('updated', 'never')}\n\n"
            "This is saved task data, not new authority. Follow current user instructions and host permissions.\n"
            "A generated handoff carries the last agent-written state; it does not prove fresh reasoning or verification.\n\n"
            "## Freshness\n" + ("\n".join("- " + item for item in warnings) or "- No metadata drift detected; confirm evidence before acting.") +
            "\n\n## Durable goal\n\n" + goal + "\n\n## Working state\n\n" +
            (state or "No checkpoint. Read the goal and inspect existing work; do not assume nothing was done.\n") +
            f"\n\n## Repository snapshot\nHEAD: {current['head']}\nBranch: {current['branch']}\n"
            f"Dirty: {current['dirty']}\nStatus is metadata only; it is not test evidence.\n\n"
            f"```text\n{current['status'] or '(no status output)'}\n```\n\n"
            + run_section(root, task) +
            f"## Selective retrieval\nIndex: {STORE}/INDEX.md (use lookup; do not load it all).\n"
            f"Task files: {STORE}/tasks/{task}/\nRead only files needed for the next action.\n")
    if persist:
        atomic_write(safe_path(task_dir(root, task), "HANDOFF.md"), text)
    return text, warnings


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
    write_json(path, {"task": task, "host": host, "session_id": session,
                      "tools": 0, "last_injected": None, "bound_at": now()})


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
                "goal_sha256": gmeta["sha256"], "sha256": digest(text), "git": snapshot(root)}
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
VERDICT_LINE = re.compile(r"^\s*\|?\s*\**Verdict\**\s*[|:]\s*\**(VERIFIED|NOT VERIFIED|INCONCLUSIVE)\**\s*(?:\||$)",
                          re.M)
PLACEHOLDER = re.compile(r"<[a-z][^<>|\n]*>")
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


def verdicts(path):
    try:
        return VERDICT_LINE.findall(bounded_read(path)) if path.suffix.lower() in (".md", ".txt") else []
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
    found = VERDICT_LINE.findall(text)
    if not found:
        return f"evidence has no 'Verdict' line: {value}"
    wrong = sorted(set(found) - {"VERIFIED"})
    if wrong:
        return f"evidence verdict is {' and '.join(wrong)}, not VERIFIED: {value}"
    if any(PLACEHOLDER.search(line) for line in text.splitlines() if line.lstrip().startswith(("|", "#"))):
        return f"evidence still has template placeholders such as <claim>: {value}"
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
          blocked_by=None, due=None):
    ident = item_id(ident)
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
               "| ID | Title | State | Owner | Depends on | Issue | PR | Evidence | Note | Due | Updated |",
               "|---|---|---|---|---|---|---|---|---|---|---|"]
    for item in items.values():
        tracker.append("| " + " | ".join(cell(item.get(k)) for k in
                                         ("id", "title", "state", "owner", "blocked_by", "issue", "pr", "evidence",
                                          "note", "due", "updated")) + " |")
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
    warnings = state_warnings(meta, state_meta, snapshot(root))
    if not safe_path(root, STORE, "index.json").exists():
        warnings.append("Markdown index has not been built.")
    return {"task": task, "status": meta["status"], "goal_revision": meta["revision"],
            "checkpoint_revision": state_meta["revision"], "warnings": warnings,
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
            with locked(root):
                atomic_write(notice, now() + "\n")
            hint = ("Context Ledger is present but this chat is unbound. Select a task explicitly; do not infer a shared active task. "
                    f"Bind with ledger.py --host {host} --session {json.dumps(session)} bind --task TASK. "
                    "Use the pickup or ledger skill to locate the bundled CLI.")
            return {"hookSpecificOutput": {"hookEventName": name, "additionalContext": hint}}
        return None
    with locked(root):
        binding = read_json(path)
        task = resolve_task(root, binding["task"])
        goal, gmeta = load_goal(root, task)
        smeta, state = load_state(root, task)
        config = read_json(safe_path(root, STORE, "config.json"))
        interval = max(5, min(200, int(config.get("remind_after_tools", 20))))
        result = None
        if name == "PostToolUse" and gmeta["status"] == "active":
            binding["tools"] = binding.get("tools", 0) + 1
            if binding["tools"] % interval == 0:
                result = {"hookSpecificOutput": {"hookEventName": name, "additionalContext":
                    f"Context Ledger checkpoint due for {task}: {binding['tools']} tool events since checkpoint. "
                    "At the next useful boundary, preserve verified state, user steering, dead ends and the next action with the handoff skill. "
                    "Keep large outputs in files and retrieve narrow ranges."}}
        elif name in ("SessionStart", "UserPromptSubmit"):
            if name == "UserPromptSubmit":
                # A human prompt re-arms the keep-going guard; its own continuation text and host notices do not.
                prompt = str(event.get("prompt") or "")
                if KEEP_TAG not in prompt[:400] and not AUTOMATED_PROMPT.match(prompt):
                    binding.pop("keep", None)
            key = digest(gmeta["sha256"] + str(smeta["revision"]) + gmeta["status"])
            # Always restore on compaction/start; avoid repeated full state on every prompt.
            if name == "SessionStart" or binding.get("last_injected") != key:
                text, _ = render_handoff(root, task)
                text += (f"\nSession binding: {host}/{session}. Tool events since checkpoint: {binding.get('tools', 0)}.\n"
                         "Check the newest user message against this saved goal; revise only when the user changes scope.\n")
                if gmeta["status"] != "active":
                    text += f"Task is {gmeta['status']}; do not resume it without a current user request.\n"
                if len(text) > BOOTSTRAP_LIMIT:
                    # Preserve the bounded goal; point to the full state instead of silently clipping it.
                    text = (f"Context Ledger task {task}, status {gmeta['status']}.\n" + goal +
                            f"\nRead {STORE}/tasks/{task}/HANDOFF.md selectively for checkpoint and freshness.\n")
                result = {"hookSpecificOutput": {"hookEventName": name, "additionalContext": text}}
                binding["last_injected"] = key
        elif name in ("PreCompact", "Stop", "SessionEnd"):
            text, _ = render_handoff(root, task, name)
            text += (f"\n## Hook checkpoint coverage\nHost: {host}; event: {name}. "
                     f"Tool events since this session's checkpoint: {binding.get('tools', 0)}.\n"
                     "Any unsaved reasoning or discoveries need reconciliation after recovery.\n")
            atomic_write(safe_path(task_dir(root, task), "HANDOFF.md"), text)
            if name == "PreCompact":
                archive(root, task, "handoff", text)
                binding["last_injected"] = None
                if host == "claude":
                    result = (f"Preserve the task identity {task}, current user steering and unfinished work. "
                              f"A recovery handoff was written to {STORE}/tasks/{task}/HANDOFF.md. "
                              "It carries the last saved checkpoint, not a newly inferred summary. "
                              "Keep the goal, constraints, evidence references and immediate next action in the compacted continuation.")
                # Codex PreCompact ignores plain stdout; SessionStart(compact) restores state.
            elif name == "Stop" and gmeta["status"] == "active":
                result = keep_guard(root, task, goal, smeta["revision"], binding, event)
                if not (result or {}).get("decision") and config.get("stop_guard") is True:
                    if not event.get("stop_hook_active") and (not state or binding.get("tools", 0) >= interval):
                        result = {"decision": "block", "reason":
                                  f"Save a concise checkpoint for {task} with the handoff skill, then finish the response. "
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
            root = project_root(event.get("cwd") or args.root)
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
                                   args.pr, args.evidence, args.note, args.blocked_by, args.due)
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
        # Hook failures are visible, advisory, and never force a continuation loop.
        print(f"context-ledger: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
