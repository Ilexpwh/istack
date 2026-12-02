#!/usr/bin/env python3
"""Mine Claude Code and Codex session transcripts into a redacted Markdown digest for evolving ilex-stack.

    python3 -I mine_sessions.py --project ~/work/api --since 2026-12-01 --out evolve/inbox/mined-api.md
    python3 -I mine_sessions.py --file path/to/session.jsonl --private-terms ~/.ilex/private-terms.txt

It reads only the human's turns (plus tool-call counts), never sends anything anywhere, and redacts
secret-shaped strings, e-mail addresses, IP addresses and any word in --private-terms before writing.
The digest is evidence for a maintainer to rate, not text to paste into the public repository.
Python 3.10+, standard library only.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import statistics
import sys

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[4] / "skills/ilex-mode/scripts"))
try:
    import guard  # secret patterns shared with the guard hook
except ImportError:  # running from an installed copy without the pack beside it
    guard = None

INJECTED = ("<environment_context>", "<user_instructions>", "# AGENTS.md", "<command-", "<local-command",
            "<system-reminder", "<task-notification", "Caveat:", "[Request interrupted")
COMMAND = re.compile(r"<command-name>\s*(/[^<\s]+)\s*</command-name>")
ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
REMINDER = re.compile(r"<(system-reminder|task-notification|local-command-stdout|local-command-caveat)[^>]*>.*?</\1>", re.S)
CONTINUED = ("This session is being continued from a previous conversation",)
CORRECTION = re.compile(
    r"\b(you should|should have|shouldn't|don't|do not|stop\b|instead|why (did|do|are|is) you|not what i|"
    r"again\b|i (told|said|asked)|no,|wrong|still\b|forgot|remember|always|never|stuck|take over|restart|"
    r"by yourself|help me do|just asking|no need)", re.I)
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
STOP = set("""a an and are as at be but by can do does for from has have how i if in into is it its me my not of
on or our so than that the their them then there these this to up us use was we what when where which while who
why will with you your please just now also all any get got go make let can't i'm it's ok yes no""".split())


def project_key(path):
    return re.sub(r"[^A-Za-z0-9]", "-", str(Path(path).expanduser().resolve()))


def claude_files(project):
    folder = Path("~/.claude/projects").expanduser() / project_key(project)
    return sorted(folder.glob("*.jsonl"))  # top level only: subagent folders hold agent, not human, turns


def codex_files(project):
    root = Path("~/.codex/sessions").expanduser()
    want = str(Path(project).expanduser().resolve())
    found = []
    for path in sorted(root.glob("*/*/*/rollout-*.jsonl")):
        try:
            with path.open(encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    record = json.loads(line)
                    if record.get("type") == "session_meta":
                        cwd = str((record.get("payload") or {}).get("cwd", ""))
                        if cwd == want or cwd.startswith(want + "/"):
                            found.append(path)
                        break
        except (OSError, ValueError):
            continue
    return found


def read_turns(path):
    """Yield (host, timestamp, text) for human turns, and count tool calls into tools."""
    tools = Counter()
    turns = []
    with Path(path).open(encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            kind = record.get("type")
            payload = record.get("payload") if isinstance(record.get("payload"), dict) else {}
            if kind == "user":
                if record.get("isMeta") or record.get("isCompactSummary") or record.get("isSidechain"):
                    continue  # injected caveats, compaction summaries, subagent turns
                content = (record.get("message") or {}).get("content")
                if isinstance(content, list):
                    if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                        continue
                    content = " ".join(b.get("text", "") for b in content if isinstance(b, dict))
                turns.append(("claude", record.get("timestamp", ""), content or ""))
            elif kind == "assistant":
                for block in (record.get("message") or {}).get("content") or []:
                    if isinstance(block, dict) and block.get("type") == "tool_use":
                        name = block.get("name", "?")
                        if name in ("Agent", "Task"):
                            name += ":" + str((block.get("input") or {}).get("subagent_type", "general"))
                        tools[name] += 1
            elif kind == "response_item":
                if payload.get("role") == "user":
                    text = " ".join(b.get("text", "") for b in payload.get("content") or [] if isinstance(b, dict))
                    turns.append(("codex", record.get("timestamp", ""), text))
                elif payload.get("type") in ("function_call", "local_shell_call", "custom_tool_call"):
                    tools[str(payload.get("name") or payload.get("type"))] += 1
    clean = []
    for host, when, text in turns:
        text = str(text)
        command = COMMAND.search(text)
        if command:  # a slash command the human typed, wrapped by the host
            args = ARGS.search(text)
            text = command.group(1) + (" " + args.group(1) if args and args.group(1).strip() else "")
        text = REMINDER.sub(" ", text)
        if text.lstrip().startswith(CONTINUED):
            continue
        text = " ".join(text.split())
        if text and not text.startswith(INJECTED):
            clean.append((host, when, text))
    return clean, tools


def redactor(terms):
    pattern = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(map(re.escape, terms)) + r")(?![A-Za-z0-9])", re.I) \
        if terms else None

    def redact(text):
        if guard is not None:
            kinds = guard.find_secrets(text, include_weak=True)
            if kinds:
                return f"[redacted turn: {', '.join(sorted(set(kinds)))}]"
        text = EMAIL.sub("[email]", text)
        text = IPV4.sub("[ip]", text)
        return pattern.sub("[private]", text) if pattern else text
    return redact


def phrases(texts, size):
    counts = Counter()
    for text in texts:
        words = [w for w in re.findall(r"[a-z][a-z'-]+", text.lower()) if w not in STOP]
        counts.update(set(" ".join(words[i:i + size]) for i in range(len(words) - size + 1)))
    return [(p, n) for p, n in counts.most_common(15) if n >= 3]


def digest(files, since=None, terms=(), excerpt=180):
    redact = redactor(list(terms))
    rows, tools = [], Counter()
    for path in files:
        turns, counted = read_turns(path)
        tools.update(counted)
        for host, when, text in turns:
            if since and when and when[:10] < since:
                continue
            rows.append((host, Path(path).stem[:8], when, text))
    texts = [t for *_, t in rows]
    lengths = [len(t) for t in texts]
    slash = Counter(m.group(0) for t in texts for m in [re.match(r"/[\w:-]+", t)] if m)
    corrections = [(h, f, w, t) for h, f, w, t in rows if CORRECTION.search(t) and not t.startswith("/")]
    out = ["# Session digest", "",
           f"Generated {datetime.now().isoformat(timespec='seconds')}. Files: {len(files)}. Human turns: {len(rows)}."
           + (f" Since {since}." if since else ""), "",
           "Redacted: secret-shaped strings, e-mail, IPv4" + (f", {len(terms)} private terms" if terms else "") + ".",
           "This is private evidence. Paraphrase findings; never paste excerpts into the repository.", "",
           "## Prompt shape", ""]
    if lengths:
        out += [f"- Median length: {int(statistics.median(lengths))} characters.",
                f"- Short steering (40 characters or less): {sum(1 for n in lengths if n <= 40)} of {len(lengths)}.",
                f"- Long launches (over 300 characters): {sum(1 for n in lengths if n > 300)}."]
    out += ["", "## Commands typed", ""] + ([f"- `{c}` × {n}" for c, n in slash.most_common(20)] or ["None."])
    out += ["", "## Tool and agent use", ""] + ([f"- {name} × {n}" for name, n in tools.most_common(20)] or ["None recorded."])
    out += ["", "## Repeated phrases (in 3+ turns)", ""]
    common = phrases(texts, 2) + phrases(texts, 3)
    out += [f"- \"{redact(p)}\" × {n}" for p, n in common[:20]] or ["None."]
    out += ["", f"## Candidate corrections ({len(corrections)})", "",
            "Turns that correct, redirect or re-teach. Rate them before acting on any.", ""]
    for host, short, when, text in corrections[:200]:
        text = redact(text)
        out.append(f"- {when[:16] or '?'} {host}/{short}: {text[:excerpt]}{'…' if len(text) > excerpt else ''}")
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", action="append", default=[], help="Project directory; finds its Claude Code and Codex sessions")
    parser.add_argument("--file", action="append", default=[], help="A transcript .jsonl file (repeatable)")
    parser.add_argument("--since", help="Only turns on or after this date, YYYY-MM-DD")
    parser.add_argument("--private-terms", help="File with one private word per line to mask")
    parser.add_argument("--out", help="Write the digest here (default: stdout)")
    parser.add_argument("--excerpt", type=int, default=180)
    args = parser.parse_args(argv)
    files = [Path(f).expanduser() for f in args.file]
    for project in args.project:
        files += claude_files(project) + codex_files(project)
    if not files:
        parser.error("no transcripts found; pass --project or --file")
    terms = []
    if args.private_terms and Path(args.private_terms).expanduser().is_file():
        terms = [t.strip() for t in Path(args.private_terms).expanduser().read_text().splitlines()
                 if t.strip() and not t.startswith("#")]
    text = digest(files, args.since, terms, args.excerpt)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"Wrote {args.out}: {text.count(chr(10))} lines from {len(files)} files.")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
