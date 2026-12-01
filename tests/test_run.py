"""Run mode: tracker state machine, decisions, blocked items, glossary and summary."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/ledger/scripts/ledger.py"
sys.path.insert(0, str(CLI.parent))
import ledger

GOAL = """# Outcome
## Objective
Ship rate limiting for the todo API to staging and see it working.
## Constraints
- Tier T2. Don't touch production.
## Acceptance criteria
- AC1: Requests over the limit get HTTP 429 on staging.
"""
STATE = """## Current state
W1 merged.
## Decisions
D1 recorded.
## Verification
Unit tests pass.
## Dead ends
None.
## Next actions
Release W1 to staging and probe it.
## Open questions
None.
"""


class RunModeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="run tests ")
        self.root = Path(self.tmp.name).resolve()
        ledger.initialize(self.root, "ratelimit", GOAL)

    def tearDown(self):
        self.tmp.cleanup()

    def run_dir(self):
        return self.root / ledger.STORE / "tasks/ratelimit/run"

    def test_new_item_needs_title_and_defaults_to_todo(self):
        with self.assertRaisesRegex(ledger.LedgerError, "title"):
            ledger.track(self.root, "ratelimit", "W1")
        item = ledger.track(self.root, "ratelimit", "W1", title="Add limiter middleware")
        self.assertEqual(item["state"], "todo")
        self.assertTrue((self.run_dir() / "evidence").is_dir())

    def test_state_gates(self):
        ledger.track(self.root, "ratelimit", "W1", title="Limiter", state="doing")
        with self.assertRaisesRegex(ledger.LedgerError, "--pr"):
            ledger.track(self.root, "ratelimit", "W1", state="pr-open")
        ledger.track(self.root, "ratelimit", "W1", state="pr-open", pr="https://example.com/pr/1")
        with self.assertRaisesRegex(ledger.LedgerError, "--evidence"):
            ledger.track(self.root, "ratelimit", "W1", state="verified")
        with self.assertRaisesRegex(ledger.LedgerError, "Evidence not found"):
            ledger.track(self.root, "ratelimit", "W1", state="verified", evidence="evidence/missing.md")
        (self.run_dir() / "evidence/w1.md").write_text("Verdict: VERIFIED\n")
        item = ledger.track(self.root, "ratelimit", "W1", state="verified", evidence="evidence/w1.md")
        self.assertEqual(item["state"], "verified")
        self.assertEqual([h["to"] for h in item["history"]], ["doing", "pr-open", "verified"])

    def test_backward_and_blocked_need_a_note(self):
        ledger.track(self.root, "ratelimit", "W1", title="Limiter", state="merged")
        with self.assertRaisesRegex(ledger.LedgerError, "Moving back"):
            ledger.track(self.root, "ratelimit", "W1", state="doing")
        ledger.track(self.root, "ratelimit", "W1", state="doing", note="Regression found on staging")
        with self.assertRaisesRegex(ledger.LedgerError, "blocked needs --note"):
            ledger.track(self.root, "ratelimit", "W1", state="blocked")

    def test_url_evidence_is_accepted(self):
        ledger.track(self.root, "ratelimit", "W1", title="Limiter")
        item = ledger.track(self.root, "ratelimit", "W1", state="verified", evidence="https://example.com/run/9")
        self.assertEqual(item["state"], "verified")

    def test_bad_ids_and_long_fields_are_rejected(self):
        with self.assertRaises(ledger.LedgerError):
            ledger.track(self.root, "ratelimit", "../x", title="Bad")
        with self.assertRaisesRegex(ledger.LedgerError, "exceeds"):
            ledger.track(self.root, "ratelimit", "W1", title="x" * 700)

    def test_decisions_append_with_sequential_ids(self):
        first = ledger.decide(self.root, "ratelimit", "Use a token bucket", "Smooths bursts", "docs/adr.md")
        second = ledger.decide(self.root, "ratelimit", "Limit per API key", "Fair across tenants")
        self.assertEqual((first["id"], second["id"]), ("D1", "D2"))
        text = (self.run_dir() / "DECISIONS.md").read_text()
        self.assertLess(text.index("D2"), text.index("D1"))

    def test_blocked_items_render_exact_commands_and_resolve(self):
        ledger.block(self.root, "ratelimit", "B1", "Sign in to the cloud CLI", "aws sso login --profile staging",
                     "W2")
        summary = (self.run_dir() / "SUMMARY.md").read_text()
        self.assertIn("`aws sso login --profile staging`", summary)
        self.assertIn("1 item(s): B1", summary)
        ledger.unblock(self.root, "ratelimit", "B1", "Human signed in")
        summary = (self.run_dir() / "SUMMARY.md").read_text()
        self.assertIn("0 item(s)", summary)
        self.assertIn("Human signed in", (self.run_dir() / "BLOCKED.md").read_text())

    def test_pipes_in_fields_do_not_break_tables(self):
        ledger.track(self.root, "ratelimit", "W1", title="a | b")
        self.assertIn("a \\| b", (self.run_dir() / "TRACKER.md").read_text())

    def test_dependency_edges_survive_later_notes(self):
        ledger.track(self.root, "ratelimit", "W1", title="Limiter")
        item = ledger.track(self.root, "ratelimit", "W2", title="Docs", blocked_by="W1")
        self.assertEqual(item["blocked_by"], "W1")
        item = ledger.track(self.root, "ratelimit", "W2", state="blocked", note="Waiting for W1 to merge")
        self.assertEqual(item["blocked_by"], "W1")
        self.assertIn("| W1 |", (self.run_dir() / "TRACKER.md").read_text())
        with self.assertRaises(ledger.LedgerError):
            ledger.track(self.root, "ratelimit", "W2", blocked_by="../x")
        self.assertEqual(ledger.track(self.root, "ratelimit", "W2", blocked_by="")["blocked_by"], "")

    def test_glossary(self):
        ledger.term(self.root, "ratelimit", "burst", "Requests allowed above the steady rate")
        self.assertIn("**burst**", (self.run_dir() / "GLOSSARY.md").read_text())

    def test_handoff_includes_run_section(self):
        ledger.track(self.root, "ratelimit", "W1", title="Limiter", state="doing")
        ledger.block(self.root, "ratelimit", "B1", "Approve the staging deploy", "gh workflow run deploy.yml")
        text, _ = ledger.render_handoff(self.root, "ratelimit")
        self.assertIn("## Run", text)
        self.assertIn("doing 1", text)
        self.assertIn("gh workflow run deploy.yml", text)

    def test_completion_requires_finished_run(self):
        ledger.checkpoint(self.root, "ratelimit", STATE, 0)
        ledger.track(self.root, "ratelimit", "W1", title="Limiter", state="merged")
        evidence = {"AC1": {"result": "pass", "evidence": "run/evidence/w1.md"}}
        with self.assertRaisesRegex(ledger.LedgerError, "not finished: W1"):
            ledger.set_status(self.root, "ratelimit", "complete", "", evidence)
        ledger.track(self.root, "ratelimit", "W1", state="verified", evidence="https://example.com/probe")
        ledger.set_status(self.root, "ratelimit", "complete", "", evidence)
        self.assertEqual(ledger.load_goal(self.root, "ratelimit")[1]["status"], "complete")

    def test_summary_lists_next_actions_from_state(self):
        ledger.checkpoint(self.root, "ratelimit", STATE, 0)
        ledger.track(self.root, "ratelimit", "W1", title="Limiter")
        summary = (self.run_dir() / "SUMMARY.md").read_text()
        self.assertIn("Release W1 to staging and probe it.", summary)
        self.assertIn("0 of 1 verified; 1 todo", summary)

    def test_cli_round_trip(self):
        def cli(*args):
            return subprocess.run([sys.executable, "-I", str(CLI), "--root", str(self.root), *args],
                                  capture_output=True, text=True, check=False)
        result = cli("track", "--task", "ratelimit", "--id", "W1", "--title", "Limiter", "--state", "doing")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["state"], "doing")
        result = cli("track", "--task", "ratelimit", "--id", "W1", "--state", "verified")
        self.assertEqual(result.returncode, 1)
        self.assertIn("--evidence", result.stderr)
        result = cli("summary", "--task", "ratelimit")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("# Summary: ratelimit"))


if __name__ == "__main__":
    unittest.main()
