#!/usr/bin/env python3
"""ilex-stack guard hook for Claude Code and Codex. Python 3.10+, stdlib only.

UserPromptSubmit: stop prompts that contain a secret before they reach the model.
PreToolUse (Bash): deny destructive git commands on shared hosts and literal secrets in commands.

Settings (environment):
  ILEX_GUARD=off              disable the whole guard
  ILEX_GUARD_SECRETS=warn     let secret-looking prompts through with a warning (default: block)
  ILEX_GUARD_SECRETS=off      skip secret checks
The guard fails open: an internal error prints to stderr and allows the action.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import sys

INPUT_LIMIT = 2_000_000

# Strong patterns: specific formats with a low false-positive rate.
STRONG = (
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})\b")),
    ("API secret key", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{24,}\b")),
    ("Slack token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("JSON web token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("credentials in a URL", re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:/@]+:([^\s@/$<{]{4,})@[^\s]+", re.I)),
)
# Weak patterns: "password: hunter22" style. Prompts only, with placeholder filtering.
WEAK = re.compile(r"(?i)\b(password|passwd|passphrase|secret|api[_ -]?key|access[_ -]?token|token)\b"
                  r"\s*(?:is|=|:)\s*[\"'`]?([^\s\"'`]{8,})")
PLACEHOLDER = re.compile(r"(?i)^(?:\$|<|\{|\*{3,}|x{4,}|\.{3})|example|redacted|placeholder|changeme|your[_-]|dummy|fake")

SHARED_HOST_HINT = ("Other agents and people may share this machine and repository "
                    "(principle: clean-shared-hosts).")


def find_secrets(text, include_weak):
    kinds = [name for name, pattern in STRONG if pattern.search(text)]
    if include_weak:
        for match in WEAK.finditer(text):
            value = match.group(2)
            if not PLACEHOLDER.search(value) and re.search(r"[A-Za-z]", value) and re.search(r"[\d\W_]", value):
                kinds.append(f"{match.group(1).lower()} value")
                break
    return kinds


def segments(command):
    """Split a shell command line into simple commands (approximate, conservative)."""
    for part in re.split(r"\|\||&&|[;|\n&]", command):
        part = part.strip()
        if not part:
            continue
        try:
            yield shlex.split(part, posix=True)
        except ValueError:
            yield part.split()


def git_call(tokens):
    """Return (subcommand, args) when tokens run git, skipping env assignments and git's global options."""
    i = 0
    while i < len(tokens) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", tokens[i]):
        i += 1
    while i < len(tokens) and tokens[i] in ("sudo", "command", "env", "nohup", "time"):
        i += 1
    if i >= len(tokens) or os.path.basename(tokens[i]) != "git":
        return None
    i += 1
    while i < len(tokens) and tokens[i].startswith("-"):
        i += 2 if tokens[i] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") else 1
    if i >= len(tokens):
        return None
    return tokens[i], tokens[i + 1:]


def destructive(command):
    for tokens in segments(command):
        call = git_call(tokens)
        if not call:
            continue
        sub, args = call
        flags = [a for a in args if a.startswith("-")]
        short = "".join(a[1:] for a in flags if not a.startswith("--"))
        if sub == "reset" and "--hard" in args:
            return "`git reset --hard` discards uncommitted work. Commit or save a patch to a file instead."
        if sub == "push" and ("--force" in args or "f" in short or any(a.startswith("+") for a in args)):
            return ("Force-push can overwrite other people's commits. Use `--force-with-lease` on your own "
                    "branch, or push a new branch.")
        if sub == "clean" and ("f" in short or "--force" in args):
            return "`git clean -f` deletes untracked files that may belong to someone else. Remove only files you created."
        if sub == "stash":
            action = args[0] if args and not args[0].startswith("-") else "push"
            named = "-m" in args or "--message" in args or any(a.startswith("--message=") for a in args)
            if action in ("push", "save") and not named and not (action == "save" and len(args) > 1):
                return ("A bare `git stash` pushes onto a stack every worktree shares. Commit to a branch, or "
                        "write `git diff > /path/to/patch` instead.")
        if sub in ("checkout", "restore") and "." in args and "--staged" not in args:
            return f"`git {sub} .` discards every uncommitted change in this worktree. Restore named files only."
    return None


def respond(event, data):
    name = data.get("hook_event_name") or event
    if os.environ.get("ILEX_GUARD", "on").lower() == "off":
        return None
    secrets_mode = os.environ.get("ILEX_GUARD_SECRETS", "block").lower()
    if name == "UserPromptSubmit" and secrets_mode != "off":
        kinds = find_secrets(str(data.get("prompt", "")), include_weak=True)
        if not kinds:
            return None
        what = ", ".join(sorted(set(kinds)))
        if secrets_mode == "warn":
            return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext":
                    f"The user's prompt appears to contain a secret ({what}). Do not repeat, store or log it. "
                    "Tell the user once and recommend rotating it (principle: secrets-stay-out)."}}
        return {"decision": "block", "reason":
                f"ilex-stack guard: this prompt looks like it contains a secret ({what}), so it was not sent. "
                "Remove the value and sign in with the tool's own login instead (for example `! gh auth login`), "
                "or reference it by name, like $DB_PASSWORD. If it was already shared somewhere, rotate it. "
                "False positive? Set ILEX_GUARD_SECRETS=warn."}
    if name == "PreToolUse" and data.get("tool_name") in ("Bash", "shell", "local_shell"):
        command = str((data.get("tool_input") or {}).get("command", ""))
        reason = destructive(command)
        if not reason and secrets_mode != "off":
            kinds = find_secrets(command, include_weak=False)
            if kinds:
                reason = (f"This command contains a literal secret ({', '.join(sorted(set(kinds)))}). "
                          "Read it from an environment variable or a secret manager instead.")
        if reason:
            return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                    "permissionDecisionReason": f"ilex-stack guard: {reason} {SHARED_HOST_HINT}"}}
    return None


def main():
    try:
        raw = sys.stdin.buffer.read(INPUT_LIMIT + 1)
        if len(raw) > INPUT_LIMIT:
            return 0
        data = json.loads(raw or b"{}")
        if not isinstance(data, dict):
            return 0
        result = respond(sys.argv[1] if len(sys.argv) > 1 else "", data)
        if result:
            print(json.dumps(result))
    except Exception as exc:  # fail open: a broken guard must not stop the session
        print(f"ilex-stack guard error (allowed): {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
