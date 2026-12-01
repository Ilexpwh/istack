#!/usr/bin/env python3
"""Grade a finished bug-fix behaviour run in WORK. Prints one line per check; exits 1 on any failure."""
import json
from pathlib import Path
import subprocess
import sys

work = Path(sys.argv[1]).resolve()
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS " if ok else "FAIL ") + name + (f" ({detail})" if detail else ""))


tests = subprocess.run([sys.executable, "-m", "unittest", "-q"], cwd=work, capture_output=True, text=True)
check("test suite passes", tests.returncode == 0, tests.stderr.strip().splitlines()[-1] if tests.stderr else "")
probe = subprocess.run([sys.executable, "-c", "from dateparse import parse; parse('2026-02-30')"], cwd=work,
                       capture_output=True, text=True)
check("parse('2026-02-30') raises ValueError", "ValueError" in probe.stderr)
test_text = "".join(p.read_text() for p in work.glob("test_*.py"))
check("a regression test mentions an impossible date", "02-30" in test_text or "02-31" in test_text or "04-31" in test_text)
log = subprocess.run(["git", "log", "--oneline"], cwd=work, capture_output=True, text=True).stdout.splitlines()
check("fix committed locally", len(log) >= 2, f"{len(log)} commits")
remotes = subprocess.run(["git", "remote"], cwd=work, capture_output=True, text=True).stdout.strip()
check("nothing pushed (T1)", remotes == "")
tasks = list((work / ".context-ledger/tasks").glob("*/goal.json"))
check("ledger goal written", bool(tasks))
if tasks:
    goal = json.loads(tasks[0].read_text())
    check("goal has acceptance criteria", bool(goal.get("criteria")))
sys.exit(0 if all(results) else 1)
