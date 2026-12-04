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

    def evidence(self, name="ok.md"):
        (self.run_dir() / "evidence" / name).write_text("| Verdict | VERIFIED |\n")
        return "evidence/" + name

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

    def test_verified_needs_a_verified_record(self):
        ledger.track(self.root, "ratelimit", "W1", title="Limiter")
        evidence = self.run_dir() / "evidence"
        template = (ROOT / "skills/istack-mode/templates/evidence.md").read_text()
        cases = {"url": ("https://example.com/run/9", None, "URL alone"),
                 "empty.md": ("evidence/empty.md", "", "empty"),
                 "none.md": ("evidence/none.md", "Probe ran fine.\n", "no 'Verdict' line"),
                 "nv.md": ("evidence/nv.md", "| Verdict | NOT VERIFIED |\n", "NOT VERIFIED, not VERIFIED"),
                 "mixed.md": ("evidence/mixed.md", "Verdict: VERIFIED\nVerdict: INCONCLUSIVE\n", "INCONCLUSIVE"),
                 "blank.md": ("evidence/blank.md", template, "no 'Verdict' line"),
                 "half.md": ("evidence/half.md", template.replace("VERIFIED / NOT VERIFIED / INCONCLUSIVE", "VERIFIED"),
                             "placeholders")}
        for name, (value, text, message) in cases.items():
            if text is not None:
                (evidence / name).write_text(text)
            with self.subTest(name), self.assertRaisesRegex(ledger.LedgerError, message):
                ledger.track(self.root, "ratelimit", "W1", state="verified", evidence=value)
        self.assertEqual(ledger.track(self.root, "ratelimit", "W1")["state"], "todo")
        filled = (template.replace("<item id>, <claim>", "W1, limiter returns 429")
                  .replace("<condition, metric, threshold>", "over-limit requests get 429, 20 of 20")
                  .replace("<environment and the version, commit or digest it serves>", "staging at abc1234")
                  .replace('<before: command and result, or "none">', "none, new endpoint")
                  .replace("<after: command and result>", "probe.sh: 20 of 20 got 429")
                  .replace("VERIFIED / NOT VERIFIED / INCONCLUSIVE", "VERIFIED")
                  .replace("<timestamp, time zone>", "2026-12-04 10:00 UTC"))
        (evidence / "w1.md").write_text(filled)
        item = ledger.track(self.root, "ratelimit", "W1", state="verified", evidence="evidence/w1.md")
        self.assertEqual(item["state"], "verified")
        self.assertEqual(ledger.track(self.root, "ratelimit", "W1", note="rechecked")["state"], "verified")

    def test_inventory_limit_holds_new_work(self):
        goal = GOAL.replace("- Tier T2.", "- Inventory limit: 1\n- Tier T2.")
        ledger.initialize(self.root, "capped", goal)
        ledger.track(self.root, "capped", "W1", title="Limiter", state="pr-open", pr="https://example.com/pr/1")
        ledger.track(self.root, "capped", "W2", title="Docs")
        with self.assertRaisesRegex(ledger.LedgerError, "Inventory limit 1 reached: W1"):
            ledger.track(self.root, "capped", "W2", state="doing")
        summary = (self.root / ledger.STORE / "tasks/capped/run/SUMMARY.md").read_text()
        self.assertIn("| What is finished but not verified? | 1 item(s): W1 (limit 1) |", summary)
        ledger.track(self.root, "capped", "W1", state="doing", note="Review asked for changes")
        self.assertEqual(ledger.track(self.root, "capped", "W2", state="doing")["state"], "doing")
        self.assertEqual(ledger.metrics(self.root, "capped")["inventory"], {"items": [], "limit": 1})

    def test_due_dates_and_metrics(self):
        with self.assertRaisesRegex(ledger.LedgerError, "YYYY-MM-DD"):
            ledger.track(self.root, "ratelimit", "E1", title="Variant A", due="next week")
        ledger.track(self.root, "ratelimit", "E1", title="Variant A", due="2000-01-01", state="doing")
        ledger.track(self.root, "ratelimit", "E2", title="Variant B", due="2999-01-01")
        ledger.track(self.root, "ratelimit", "E2", state="dropped", note="Missed the 15% weekly-use threshold")
        ledger.track(self.root, "ratelimit", "W1", title="Limiter", state="merged")
        ledger.track(self.root, "ratelimit", "W1", state="doing", note="NOT VERIFIED: 200 instead of 429")
        ledger.block(self.root, "ratelimit", "B1", "Approve the cohort", "gh workflow run cohort.yml")
        ledger.unblock(self.root, "ratelimit", "B1", "Approved")
        summary = (self.run_dir() / "SUMMARY.md").read_text()
        self.assertIn("| What is past its due date? | 1 item(s): E1 |", summary)
        self.assertIn("| 2000-01-01 |", (self.run_dir() / "TRACKER.md").read_text())
        result = ledger.metrics(self.root, "ratelimit")
        self.assertEqual(result["due"], {"on_time": ["E2"], "late": [], "overdue": ["E1"], "on_time_share": 0.5})
        self.assertEqual(result["rework"], {"reopened": ["W1"], "started": 1, "rate": 1.0})
        self.assertEqual(result["decision_wait_hours"]["resolved"], 1)
        self.assertIsNone(result["reverts"])
        self.assertNotIn("due", ledger.track(self.root, "ratelimit", "E1", due=""))

    def test_impossible_view_lists_only_impossible_drops(self):
        ledger.track(self.root, "ratelimit", "W1", title="Port the parser to Zig", issue="run/briefs/W1.md")
        ledger.track(self.root, "ratelimit", "W1", state="dropped", evidence="evidence/w1-parse.md",
                     note="impossible (model-x): fuzz check fails on nested generics after three briefs")
        ledger.track(self.root, "ratelimit", "W2", title="Docs")
        ledger.track(self.root, "ratelimit", "W2", state="dropped", note="Out of scope")
        text = ledger.impossible(self.root)
        self.assertIn("| ratelimit | W1 | Port the parser to Zig | model-x | fuzz check fails", text)
        self.assertNotIn("Docs", text)
        self.assertEqual((self.root / ledger.STORE / "IMPOSSIBLE.md").read_text(), text)
        ledger.impossible(self.root, "IMPOSSIBLE.md")
        self.assertTrue((self.root / "IMPOSSIBLE.md").exists())
        with self.assertRaises(ledger.LedgerError):
            ledger.impossible(self.root, "../IMPOSSIBLE.md")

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
        (self.run_dir() / "evidence/w1.md").write_text("| Verdict | VERIFIED |\n")
        ledger.track(self.root, "ratelimit", "W1", state="verified", evidence="evidence/w1.md")
        with self.assertRaisesRegex(ledger.LedgerError, "AC1: completion in run mode .*Evidence not found"):
            ledger.set_status(self.root, "ratelimit", "complete", "",
                              {"AC1": {"result": "pass", "evidence": "run/evidence/missing.md"}})
        ledger.set_status(self.root, "ratelimit", "complete", "", evidence)
        self.assertEqual(ledger.load_goal(self.root, "ratelimit")[1]["status"], "complete")

    def test_completion_without_a_run_checks_named_files(self):
        ledger.initialize(self.root, "memory", GOAL)
        ledger.checkpoint(self.root, "memory", STATE, 0)
        def complete(text):
            ledger.set_status(self.root, "memory", "complete", "", {"AC1": {"result": "pass", "evidence": text}})
        with self.assertRaisesRegex(ledger.LedgerError, "names work/verify.txt, which does not exist"):
            complete("429 probe passed; recorded in work/verify.txt")
        (self.root / "work").mkdir()
        (self.root / "work/verify.txt").write_text("Verdict: INCONCLUSIVE\n")
        with self.assertRaisesRegex(ledger.LedgerError, "records INCONCLUSIVE"):
            complete("429 probe passed; recorded in work/verify.txt")
        (self.root / "work/verify.txt").write_text("Verdict: VERIFIED\n")
        complete("429 probe passed (https://example.com/ci/7); recorded in work/verify.txt")
        self.assertEqual(ledger.load_goal(self.root, "memory")[1]["status"], "complete")

    def test_edges_hold_start_until_blockers_land(self):
        ledger.track(self.root, "ratelimit", "W1", title="API")
        ledger.track(self.root, "ratelimit", "W2", title="Client", blocked_by="W1")
        with self.assertRaisesRegex(ledger.LedgerError, r"W2 waits on W1 \(todo\)"):
            ledger.track(self.root, "ratelimit", "W2", state="doing")
        ledger.track(self.root, "ratelimit", "W1", state="merged")
        self.assertEqual(ledger.track(self.root, "ratelimit", "W2", state="doing")["state"], "doing")
        ledger.track(self.root, "ratelimit", "W3", title="Docs")
        ledger.track(self.root, "ratelimit", "W4", title="Site", blocked_by="W3")
        ledger.track(self.root, "ratelimit", "W3", state="dropped", note="Folded into W4")
        self.assertEqual(ledger.track(self.root, "ratelimit", "W4", state="doing")["state"], "doing")

    def test_unknown_and_self_edges_are_ignored(self):
        ledger.track(self.root, "ratelimit", "W2", title="Client", blocked_by="W9,W2")
        self.assertEqual(ledger.track(self.root, "ratelimit", "W2", state="doing")["state"], "doing")

    def test_new_row_in_doing_respects_edges_and_leaves_no_row(self):
        ledger.track(self.root, "ratelimit", "W1", title="API")
        with self.assertRaisesRegex(ledger.LedgerError, "W2 waits on W1"):
            ledger.track(self.root, "ratelimit", "W2", title="Client", state="doing", blocked_by="W1")
        self.assertNotIn("W2", json.loads((self.run_dir() / "tracker.json").read_text())["items"])
        self.assertEqual(ledger.track(self.root, "ratelimit", "W3", title="Docs", state="doing")["state"], "doing")

    def test_reconcile_and_moving_back_are_never_held(self):
        ledger.track(self.root, "ratelimit", "W1", title="API", state="doing")
        ledger.track(self.root, "ratelimit", "W2", title="Client", blocked_by="W1")
        self.assertEqual(ledger.track(self.root, "ratelimit", "W2", state="merged")["state"], "merged")
        item = ledger.track(self.root, "ratelimit", "W2", state="doing", note="NOT VERIFIED: 500 on staging")
        self.assertEqual(item["state"], "doing")
        self.assertEqual(ledger.track(self.root, "ratelimit", "W2", owner="lead", note="Taken over")["owner"], "lead")

    def test_blocked_row_cannot_start_until_blockers_land(self):
        ledger.track(self.root, "ratelimit", "W1", title="API", state="doing")
        ledger.track(self.root, "ratelimit", "W2", title="Client", blocked_by="W1")
        ledger.track(self.root, "ratelimit", "W2", state="blocked", note="Waiting for W1")
        with self.assertRaisesRegex(ledger.LedgerError, r"W2 waits on W1 \(doing\)"):
            ledger.track(self.root, "ratelimit", "W2", state="doing")
        ledger.track(self.root, "ratelimit", "W1", state="verified", evidence=self.evidence())
        self.assertEqual(ledger.track(self.root, "ratelimit", "W2", state="doing")["state"], "doing")
        ledger.track(self.root, "ratelimit", "W5", title="Schema")
        ledger.track(self.root, "ratelimit", "W6", title="Callers", blocked_by="W5")
        self.assertEqual(ledger.track(self.root, "ratelimit", "W6", state="doing", blocked_by="")["state"], "doing")

    def test_parent_cannot_be_verified_with_open_children(self):
        ledger.track(self.root, "ratelimit", "M1", title="Core loop", state="doing")
        ledger.track(self.root, "ratelimit", "M1.W1-api", title="API", state="doing")
        ledger.track(self.root, "ratelimit", "M1.W2-ui", title="UI")
        ledger.track(self.root, "ratelimit", "M10", title="Not a child of M1")
        with self.assertRaisesRegex(ledger.LedgerError, "M1 has unfinished children: M1.W1-api, M1.W2-ui"):
            ledger.track(self.root, "ratelimit", "M1", state="verified", evidence=self.evidence())
        ledger.track(self.root, "ratelimit", "M1.W1-api", state="verified", evidence=self.evidence())
        ledger.track(self.root, "ratelimit", "M1.W2-ui", state="dropped", note="Cut from the cut-first list")
        item = ledger.track(self.root, "ratelimit", "M1", state="verified", evidence=self.evidence())
        self.assertEqual(item["state"], "verified")

    def test_child_inherits_ancestor_blockers(self):
        ledger.track(self.root, "ratelimit", "M0", title="Checks", state="doing")
        ledger.track(self.root, "ratelimit", "M1", title="Core loop", blocked_by="M0")
        ledger.track(self.root, "ratelimit", "M1.W1-api", title="API")
        ledger.track(self.root, "ratelimit", "M1.W1-api.fix", title="Follow-up")
        for ident in ("M1.W1-api", "M1.W1-api.fix"):
            with self.assertRaisesRegex(ledger.LedgerError, ident + r" waits on M0 \(doing, via M1\)"):
                ledger.track(self.root, "ratelimit", ident, state="doing")
        with self.assertRaisesRegex(ledger.LedgerError, r"M1 waits on M0 \(doing\)"):
            ledger.track(self.root, "ratelimit", "M1", state="doing")
        ledger.track(self.root, "ratelimit", "M0", state="verified", evidence=self.evidence())
        for ident in ("M1", "M1.W1-api", "M1.W1-api.fix"):
            self.assertEqual(ledger.track(self.root, "ratelimit", ident, state="doing")["state"], "doing")

    def test_reopened_child_keeps_completion_closed(self):
        ledger.checkpoint(self.root, "ratelimit", STATE, 0)
        ledger.track(self.root, "ratelimit", "M1", title="Core loop", state="doing")
        ledger.track(self.root, "ratelimit", "M1.W1", title="API", state="doing")
        ledger.track(self.root, "ratelimit", "M1.W1", state="verified", evidence=self.evidence())
        ledger.track(self.root, "ratelimit", "M1", state="verified", evidence=self.evidence())
        ledger.track(self.root, "ratelimit", "M1.W1", state="doing", note="Regression on staging")
        with self.assertRaisesRegex(ledger.LedgerError, "not finished: M1.W1"):
            ledger.set_status(self.root, "ratelimit", "complete", "",
                              {"AC1": {"result": "pass", "evidence": "evidence/ok.md"}})

    def test_dotted_id_without_parent_row_is_plain(self):
        ledger.track(self.root, "ratelimit", "v1.2", title="Release", state="doing")
        item = ledger.track(self.root, "ratelimit", "v1.2", state="verified", evidence=self.evidence())
        self.assertEqual(item["state"], "verified")

    def test_tracker_written_by_0_4_0_still_works(self):
        ledger.track(self.root, "ratelimit", "W1", title="API")
        path = self.run_dir() / "tracker.json"
        tracker = json.loads(path.read_text())
        tracker["items"]["OLD"] = {"id": "OLD", "title": "Row with no edge field", "state": "todo", "history": []}
        path.write_text(json.dumps(tracker))
        self.assertEqual(ledger.track(self.root, "ratelimit", "OLD", state="doing")["state"], "doing")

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
        cli("track", "--task", "ratelimit", "--id", "W2", "--title", "Client", "--blocked-by", "W1")
        result = cli("track", "--task", "ratelimit", "--id", "W2", "--state", "doing")
        self.assertEqual(result.returncode, 1)
        self.assertIn("W2 waits on W1 (doing)", result.stderr)
        result = cli("metrics", "--task", "ratelimit")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["states"], {"todo": 1, "doing": 1})
        result = cli("impossible")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("None yet.", result.stdout)


if __name__ == "__main__":
    unittest.main()
