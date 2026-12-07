import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/ledger/scripts/ledger.py"
sys.path.insert(0, str(CLI.parent))
import ledger

GOAL = """# Task
## Objective
Fix the checkout race without changing the API.
## Constraints
- Preserve the public API and unrelated edits.
## Acceptance criteria
- AC1: Concurrent submissions create one order.
- AC2: Existing checkout tests pass.
"""
STATE = """## Current state
Reproduced the race; src/checkout.py is unchanged.
## Decisions
Guard the pending request; retry after failure remains allowed.
## Verification
Baseline checkout tests passed. Regression test not yet written.
## Dead ends
Debounce permits duplicate requests after the timer.
## Next actions
Add the regression test, then implement the pending guard.
## Open questions
None.
"""



class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ledger tests ")
        self.root = Path(self.tmp.name).resolve()
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        (self.root / "README.md").write_text("# Checkout\n\n## Contract\nOnly one order.\n")
        self.git("add", "README.md")
        self.git("commit", "-qm", "fixture")
        ledger.initialize(self.root, "checkout", GOAL, "claude", "chat-a")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, check=True)

    def cp(self, task="checkout", expected=0, text=STATE):
        return ledger.checkpoint(self.root, task, text, expected, "claude", "chat-a")

    def event(self, name, host="claude", session="chat-a", **extra):
        return ledger.hook(self.root, host, {"session_id": session, "hook_event_name": name, **extra})

    def run_cli(self, *args, stdin=None):
        return subprocess.run([sys.executable, "-I", str(CLI), "--root", str(self.root), *args],
                              input=stdin, text=True, capture_output=True)

    def keep(self, cap=3, session="chat-k", host="claude"):
        """A second task whose goal opts in to the keep-going guard, with one open row. Returns its Stop event."""
        goal = GOAL.replace("unrelated edits.", f"unrelated edits.\n- Keep going: {cap}")
        ledger.initialize(self.root, "keep", goal, host, session)
        ledger.track(self.root, "keep", "M0", title="Checks and walking skeleton", state="doing")
        return lambda **extra: self.event("Stop", host=host, session=session, **extra)

    def test_initialization_does_not_overwrite(self):
        with self.assertRaises(ledger.LedgerError):
            ledger.initialize(self.root, "checkout", GOAL.replace("race", "bug"))
        self.assertEqual(ledger.load_goal(self.root, "checkout")[0], GOAL)

    def test_runtime_memory_is_git_ignored(self):
        self.assertEqual(self.git("status", "--porcelain").stdout, b"")

    def test_no_global_task_fallback(self):
        with self.assertRaises(ledger.LedgerError):
            ledger.resolve_task(self.root)
        hint = self.event("SessionStart", session="new-chat")
        text = hint["hookSpecificOutput"]["additionalContext"]
        self.assertIn("unbound", text)
        self.assertNotIn("checkout race", text)

    def test_sessions_and_hosts_are_isolated(self):
        ledger.initialize(self.root, "billing", GOAL.replace("checkout", "billing"), "codex", "chat-a")
        self.assertEqual(ledger.resolve_task(self.root, host="claude", session="chat-a"), "checkout")
        self.assertEqual(ledger.resolve_task(self.root, host="codex", session="chat-a"), "billing")

    def test_unbound_hint_is_not_repeated_on_every_prompt(self):
        self.assertIsNotNone(self.event("UserPromptSubmit", session="unbound"))
        self.assertIsNone(self.event("UserPromptSubmit", session="unbound"))
        self.assertIsNotNone(self.event("SessionStart", session="unbound", source="compact"))

    def test_nested_directory_discovers_project(self):
        child = self.root / "src" / "nested"
        child.mkdir(parents=True)
        self.assertEqual(ledger.project_root(child), self.root)

    def test_nested_repo_is_a_hard_boundary(self):
        child = self.root / "nested"
        child.mkdir()
        subprocess.run(["git", "-C", str(child), "init", "-q"], check=True)
        self.assertEqual(ledger.project_root(child), child)

    def test_checkpoint_revision_prevents_lost_updates(self):
        self.cp()
        with self.assertRaises(ledger.LedgerError):
            self.cp(expected=0, text=STATE.replace("unchanged", "changed"))
        self.assertEqual(ledger.load_state(self.root, "checkout")[1], STATE)

    def test_lock_contention_leaves_files_unchanged(self):
        with ledger.locked(self.root):
            with self.assertRaises(ledger.LedgerError):
                self.cp()
        self.assertEqual(ledger.load_state(self.root, "checkout")[0]["revision"], 0)

    def test_goal_drift_is_detected(self):
        path = ledger.task_dir(self.root, "checkout") / "GOAL.md"
        path.write_text(GOAL.replace("one order", "two orders"))
        with self.assertRaises(ledger.LedgerError):
            ledger.load_goal(self.root, "checkout")
        with self.assertRaises(ledger.LedgerError):
            self.cp()

    def test_state_drift_is_detected(self):
        self.cp()
        path = ledger.task_dir(self.root, "checkout") / "STATE.md"
        path.write_text(path.read_text().replace("Baseline checkout tests passed", "Tests failed"))
        with self.assertRaises(ledger.LedgerError):
            ledger.load_state(self.root, "checkout")

    def test_explicit_goal_revision_invalidates_checkpoint(self):
        self.cp()
        ledger.revise_goal(self.root, "checkout", GOAL + "- AC3: Keyboard behavior preserved.\n", 1, "User requested keyboard support")
        report = ledger.doctor(self.root, "checkout")
        self.assertTrue(any("Goal changed" in warning for warning in report["warnings"]))
        self.assertEqual(report["goal_revision"], 2)
        self.assertEqual(ledger.load_goal(self.root, "checkout")[1]["criteria"], ["AC1", "AC2", "AC3"])

    def test_goal_revision_conflict_is_safe(self):
        with self.assertRaises(ledger.LedgerError):
            ledger.revise_goal(self.root, "checkout", GOAL, 0, "User clarified scope")
        self.assertEqual(ledger.load_goal(self.root, "checkout")[1]["revision"], 1)

    def test_explicit_repair_archives_damage(self):
        path = ledger.task_dir(self.root, "checkout") / "GOAL.md"
        path.write_text(GOAL.replace("one order", "two orders"))
        ledger.repair(self.root, "checkout", "goal", GOAL, 1, "Restored the user's one-order requirement")
        self.assertEqual(ledger.load_goal(self.root, "checkout")[0], GOAL)
        history = list((path.parent / "history").glob("*-damaged-goal.md"))
        self.assertIn("two orders", history[0].read_text())

    def test_state_repair_preserves_revision_order(self):
        self.cp()
        path = ledger.task_dir(self.root, "checkout") / "STATE.md"
        path.write_text(path.read_text().replace("Baseline checkout tests passed", "Unverified tests"))
        ledger.repair(self.root, "checkout", "state", STATE, 1, "Reconciled against the saved verification output")
        self.assertEqual(ledger.load_state(self.root, "checkout")[0]["revision"], 2)

    def test_bounds_and_required_sections(self):
        with self.assertRaises(ledger.LedgerError):
            self.cp(text=STATE + "x" * 7000)
        with self.assertRaises(ledger.LedgerError):
            self.cp(text=STATE.replace("## Next actions", "## Missing"))
        with self.assertRaises(ledger.LedgerError):
            ledger.validate_goal(GOAL + "\n## Objective\nNew conflicting objective\n")
        with self.assertRaises(ledger.LedgerError):
            ledger.validate_goal(GOAL + "- AC1: duplicate id\n")

    def test_completion_requires_current_evidence_for_every_criterion(self):
        evidence = {"AC1": {"result": "pass", "evidence": "test_checkout.py output"},
                    "AC2": {"result": "pass", "evidence": "existing suite output"}}
        with self.assertRaises(ledger.LedgerError):
            ledger.set_status(self.root, "checkout", "complete", "", evidence)
        self.cp()
        with self.assertRaises(ledger.LedgerError):
            ledger.set_status(self.root, "checkout", "complete", "", {"AC1": evidence["AC1"]})
        ledger.set_status(self.root, "checkout", "complete", "", evidence)
        self.assertEqual(ledger.load_goal(self.root, "checkout")[1]["status"], "complete")

    def test_nonactive_goal_does_not_restart_work(self):
        ledger.set_status(self.root, "checkout", "paused", "User requested pause")
        output = self.event("SessionStart")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("do not resume", output)
        self.assertIsNone(self.event("PostToolUse"))

    def test_claude_precompact_writes_handoff_without_inventing_state(self):
        self.cp()
        self.event("PostToolUse")
        output = self.event("PreCompact")
        self.assertIsInstance(output, str)
        self.assertLess(len(output), 10000)
        handoff = (ledger.task_dir(self.root, "checkout") / "HANDOFF.md").read_text()
        self.assertIn("Regression test not yet written", handoff)
        self.assertIn("Tool events since this session's checkpoint: 1", handoff)
        self.assertEqual(ledger.load_state(self.root, "checkout")[0]["revision"], 1)

    def test_codex_precompact_is_silent_then_sessionstart_restores(self):
        ledger.bind(self.root, "checkout", "codex", "codex-chat")
        self.cp()
        self.assertIsNone(self.event("PreCompact", host="codex", session="codex-chat"))
        output = self.event("SessionStart", host="codex", session="codex-chat", source="compact")
        self.assertEqual(output["hookSpecificOutput"]["hookEventName"], "SessionStart")
        self.assertIn("Fix the checkout race", output["hookSpecificOutput"]["additionalContext"])

    def test_repeat_prompt_deduplicates_state_but_compaction_restores(self):
        self.cp()
        self.assertIsNotNone(self.event("UserPromptSubmit"))
        self.assertIsNone(self.event("UserPromptSubmit"))
        self.event("PreCompact")
        self.assertIsNotNone(self.event("SessionStart", source="compact"))

    def test_checkpoint_resets_reminder_counter(self):
        for _ in range(19):
            self.assertIsNone(self.event("PostToolUse"))
        self.assertIsNotNone(self.event("PostToolUse"))
        self.cp()
        binding = ledger.read_json(ledger.session_path(self.root, "claude", "chat-a"))
        self.assertEqual(binding["tools"], 0)

    def test_stop_guard_optin_and_no_recursion(self):
        self.assertIsNone(self.event("Stop"))
        ledger.write_json(self.root / ledger.STORE / "config.json", {"stop_guard": True})
        self.assertEqual(self.event("Stop")["decision"], "block")
        self.assertIsNone(self.event("Stop", stop_hook_active=True))

    def test_keep_going_is_opt_in_and_needs_a_run(self):
        ledger.track(self.root, "checkout", "W1", title="Fix", state="doing")
        self.assertIsNone(self.event("Stop"))
        goal = GOAL.replace("unrelated edits.", "unrelated edits.\n- Keep going: 3")
        ledger.initialize(self.root, "norun", goal, "claude", "chat-n")
        self.assertIsNone(self.event("Stop", session="chat-n"))

    def test_keep_going_blocks_and_says_how_to_stop(self):
        out = self.keep()()
        self.assertEqual(out["decision"], "block")
        for text in ("M0 doing", "1/3", "goal-status --status blocked", "--status paused", "block --id"):
            self.assertIn(text, out["reason"])
        self.assertNotIn("walking skeleton", out["reason"])  # ids and states only, never titles

    def test_keep_going_waits_for_host_work(self):
        stop = self.keep()
        self.assertIsNone(stop(background_tasks=[{"id": "t1", "type": "subagent", "status": "running"}]))
        self.assertIsNone(stop(background_tasks=[{"type": "shell"}, {"type": "monitor"}]))
        self.assertIsNone(stop(session_crons=[{"id": "c1", "schedule": "*/5 * * * *", "recurring": True}]))
        self.assertIn("1/3", stop()["reason"])  # waiting consumed nothing

    def test_keep_going_ignores_background_shells(self):
        stop = self.keep()
        out = stop(background_tasks=[{"id": "t1", "type": "shell", "command": "npm run dev"}])
        self.assertEqual(out["decision"], "block")

    def test_keep_going_stops_at_the_cap_and_a_prompt_rearms(self):
        stop = self.keep(cap=2)
        for n in (1, 2):
            self.assertIn(f"{n}/2", stop()["reason"])
            ledger.track(self.root, "keep", "M0", note=f"progress {n}")
        out = stop()
        self.assertNotIn("decision", out)
        self.assertIn("cap 2 reached", out["systemMessage"])
        self.event("UserPromptSubmit", session="chat-k", prompt="continue")
        self.assertIn("1/2", stop()["reason"])

    def test_keep_going_releases_without_ledger_progress(self):
        stop = self.keep(cap=9)
        self.assertEqual(stop()["decision"], "block")
        self.event("PostToolUse", session="chat-k")  # tool use alone is not progress
        self.assertEqual(stop()["decision"], "block")
        self.assertIn("no ledger change", stop()["systemMessage"])
        ledger.track(self.root, "keep", "M0", note="recorded progress")
        self.assertEqual(stop()["decision"], "block")

    def test_keep_going_respects_status_and_rows_the_agent_cannot_move(self):
        stop = self.keep()
        ledger.set_status(self.root, "keep", "paused", "User asked to pause")
        self.assertIsNone(stop())
        ledger.set_status(self.root, "keep", "active", "User said continue")
        ledger.track(self.root, "keep", "M0", state="blocked", note="Needs the staging sign-in")
        self.assertIsNone(stop())
        ledger.track(self.root, "keep", "M0", state="dropped", note="Cut")
        self.assertIsNone(stop())

    def test_keep_going_ignores_stop_hook_active_and_skips_plan_mode(self):
        stop = self.keep()
        self.assertEqual(stop(stop_hook_active=True)["decision"], "block")
        self.assertIsNone(stop(permission_mode="plan"))

    def test_keep_going_own_text_and_host_notices_do_not_rearm(self):
        stop = self.keep(cap=1, session="codex-k", host="codex")
        reason = stop()["reason"]  # Codex has no background_tasks field and still blocks
        ledger.track(self.root, "keep", "M0", note="progress")
        for prompt in (reason, "<task-notification>worker finished</task-notification>"):
            self.event("UserPromptSubmit", host="codex", session="codex-k", prompt=prompt)
        self.assertIn("cap 1 reached", stop()["systemMessage"])
        self.event("UserPromptSubmit", host="codex", session="codex-k", prompt="keep going please")
        self.assertEqual(stop()["decision"], "block")

    def test_keep_going_reason_passes_the_prompt_guard(self):
        spec = importlib.util.spec_from_file_location("guard", ROOT / "skills/istack-mode/scripts/guard.py")
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        stop = self.keep()
        ledger.track(self.root, "keep", "token", title="Rotate the API token", state="doing")
        self.assertEqual(guard.find_secrets(stop()["reason"], include_weak=True), [])

    def test_keep_going_reads_only_constraints_and_clamps(self):
        self.assertEqual(ledger.keep_going(GOAL), 0)
        self.assertEqual(ledger.keep_going(GOAL.replace("edits.", "edits.\n- Keep going: 0")), 0)
        self.assertEqual(ledger.keep_going(GOAL.replace("edits.", "edits.\n- Keep going: 9999")), ledger.KEEP_GOING_MAX)
        self.assertEqual(ledger.keep_going(GOAL.replace("one order.", "one order.\n- Keep going: 5")), 0)

    def test_checkpoint_guard_runs_only_when_keep_going_passes(self):
        stop = self.keep()
        ledger.write_json(self.root / ledger.STORE / "config.json", {"stop_guard": True})
        self.assertIn(ledger.KEEP_TAG, stop()["reason"])
        ledger.track(self.root, "keep", "M0", state="dropped", note="Cut")
        self.assertIn("checkpoint", stop()["reason"])

    def test_keep_going_fails_open(self):
        self.keep()
        (ledger.run_dir(self.root, "keep") / "tracker.json").write_text("{not json")
        event = {"session_id": "chat-k", "hook_event_name": "Stop", "cwd": str(self.root)}
        result = self.run_cli("--host", "claude", "hook", stdin=json.dumps(event))
        self.assertEqual((result.returncode, result.stdout), (1, ""))

    def test_agent_flag_session_still_gets_hooks(self):
        self.event("PostToolUse", agent_type="release-captain")
        path = ledger.session_path(self.root, "claude", "chat-a")
        self.assertEqual(ledger.read_json(path)["tools"], 1)
        self.event("PostToolUse", agent_id="child", agent_type="istack:worker")
        self.assertEqual(ledger.read_json(path)["tools"], 1)

    def test_stale_lock_is_broken_but_a_fresh_one_holds(self):
        lock = self.root / ledger.STORE / ".lock"
        lock.mkdir()
        (lock / "owner.json").write_text("{}")
        with self.assertRaisesRegex(ledger.LedgerError, "busy"):
            self.cp()
        old = time.time() - ledger.LOCK_STALE_SECONDS - 5
        os.utime(lock, (old, old))
        self.assertEqual(self.cp()["revision"], 1)
        self.assertFalse(lock.exists())

    def test_subagent_cannot_mutate_parent_counter(self):
        self.assertIsNone(self.event("PostToolUse", agent_id="child"))
        binding = ledger.read_json(ledger.session_path(self.root, "claude", "chat-a"))
        self.assertEqual(binding["tools"], 0)

    def test_hook_outside_initialized_project_is_noop(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertIsNone(ledger.hook(Path(folder), "claude", {"session_id": "s", "hook_event_name": "PreCompact"}))
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_hook_protocol_accepts_realistic_stdin_and_no_unknown_task(self):
        event = {"cwd": str(self.root), "session_id": "chat-a", "hook_event_name": "SessionStart"}
        result = self.run_cli("--host", "claude", "hook", stdin=json.dumps(event))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("hookSpecificOutput", json.loads(result.stdout))
        bad = self.run_cli("--host", "claude", "hook", stdin="not-json")
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(bad.stdout, "")

    def test_dirty_tree_warns_even_when_status_shape_is_unchanged(self):
        path = self.root / "README.md"
        path.write_text("first edit")
        self.cp()
        path.write_text("a very different second edit")
        self.assertTrue(any("dirty" in w for w in ledger.doctor(self.root, "checkout")["warnings"]))

    def test_head_change_warns(self):
        self.cp()
        (self.root / "new.txt").write_text("change")
        self.git("add", "new.txt")
        self.git("commit", "-qm", "new head")
        self.assertTrue(any("HEAD changed" in w for w in ledger.doctor(self.root, "checkout")["warnings"]))

    def test_index_is_selective_and_detects_staleness(self):
        result = ledger.build_index(self.root)
        self.assertEqual(result["indexed"], 1)
        found = ledger.lookup(self.root, "checkout contract", 5)["matches"]
        self.assertEqual(found[0]["path"], "README.md")
        self.assertFalse(found[0]["stale"])
        (self.root / "README.md").write_text("# Changed\n")
        self.assertTrue(ledger.lookup(self.root, "checkout", 5)["matches"][0]["stale"])

    def test_index_excludes_ignored_symlink_and_dependency_files(self):
        (self.root / ".gitignore").write_text("private.md\n")
        (self.root / "private.md").write_text("# Secret")
        (self.root / "linked.md").symlink_to(self.root / "README.md")
        (self.root / "node_modules").mkdir()
        (self.root / "node_modules" / "README.md").write_text("# Dependency")
        ledger.build_index(self.root)
        files = ledger.read_json(self.root / ledger.STORE / "index.json")["files"]
        self.assertEqual([f["path"] for f in files], ["README.md"])

    def test_code_fences_do_not_create_fake_headings(self):
        (self.root / "code.md").write_text("# Real\n```python\n# Fake\n```\n## Another\n")
        ledger.build_index(self.root)
        entry = ledger.lookup(self.root, "code", 5)["matches"][0]
        self.assertEqual([h["text"] for h in entry["headings"]], ["Real", "Another"])

    def test_path_escape_and_symlink_writes_are_rejected(self):
        with self.assertRaises(ledger.LedgerError):
            ledger.safe_path(self.root, "../outside")
        with self.assertRaises(ledger.LedgerError):
            ledger.task_dir(self.root, "../../outside")
        path = ledger.task_dir(self.root, "checkout") / "HANDOFF.md"
        path.unlink()
        path.symlink_to(self.root / "README.md")
        with self.assertRaises(ledger.LedgerError):
            ledger.render_handoff(self.root, "checkout", persist=True)
        self.assertIn("Checkout", (self.root / "README.md").read_text())

    def test_read_is_line_and_character_bounded(self):
        result = self.run_cli("read", "README.md", "--start", "3", "--lines", "1")
        self.assertEqual(result.stdout.strip(), "3: ## Contract")
        (self.root / "huge.md").write_text("x" * 13000)
        result = self.run_cli("read", "huge.md")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")

    def test_archive_is_bounded(self):
        for i in range(25):
            ledger.archive(self.root, "checkout", "handoff", str(i))
        files = list((ledger.task_dir(self.root, "checkout") / "history").glob("*-handoff.md"))
        self.assertEqual(len(files), ledger.HISTORY_KEEP)

    def test_file_only_recovery_cycle_keeps_goal_and_next_step(self):
        self.cp()
        self.event("PreCompact")
        ledger.bind(self.root, "checkout", "codex", "new-independent-chat")
        response = self.event("SessionStart", host="codex", session="new-independent-chat")
        text = response["hookSpecificOutput"]["additionalContext"]
        for required in ("one order", "Preserve the public API", "Regression test not yet written", "Add the regression test", "Debounce"):
            self.assertIn(required, text)
        self.assertLess(len(text), ledger.BOOTSTRAP_LIMIT)

    # Hook reliability: the hook must find its store wherever the agent's cwd has moved to.

    def nested_repo(self, name="api"):
        child = self.root / name
        child.mkdir()
        subprocess.run(["git", "-C", str(child), "init", "-q"], check=True)
        return child

    def cli_hook(self, cwd, name="PostToolUse", session="chat-a", host="claude", env=None, **extra):
        event = {"cwd": str(cwd), "session_id": session, "hook_event_name": name, **extra}
        return subprocess.run([sys.executable, "-I", str(CLI), "--host", host, "hook"], input=json.dumps(event),
                              text=True, capture_output=True, cwd=str(cwd), env=env)

    def tools(self, session="chat-a", host="claude"):
        return ledger.read_json(ledger.session_path(self.root, host, session))["tools"]

    def test_hook_finds_bound_store_from_nested_repo(self):
        child = self.nested_repo()
        result = self.cli_hook(child)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.tools(), 1)
        self.assertFalse((child / ledger.STORE).exists())
        deeper = child / "src" / "handlers"
        deeper.mkdir(parents=True)
        self.cli_hook(deeper)
        self.assertEqual(self.tools(), 2)

    def test_hook_ignores_store_bound_to_another_session(self):
        child = self.nested_repo()
        result = self.cli_hook(child, session="stranger")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "")
        self.assertEqual(self.tools(), 0)

    def test_hook_prefers_the_nearest_store_this_session_is_bound_to(self):
        child = self.nested_repo()
        ledger.initialize(child, "inner", GOAL, "claude", "chat-inner")
        self.cli_hook(child, session="chat-inner")
        self.assertEqual(ledger.read_json(ledger.session_path(child, "claude", "chat-inner"))["tools"], 1)
        self.cli_hook(child)  # chat-a is bound one level up, not in the nested store
        self.assertEqual(self.tools(), 1)

    def test_hook_finds_store_from_sibling_worktree(self):
        with tempfile.TemporaryDirectory(prefix="ledger worktree ") as outside:
            tree = Path(outside).resolve() / "wt"
            self.git("worktree", "add", "-q", str(tree), "-b", "feat/x")
            try:
                result = self.cli_hook(tree)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.tools(), 1)
            finally:
                self.git("worktree", "remove", "--force", str(tree))

    def test_hook_finds_store_from_the_host_project_directory(self):
        with tempfile.TemporaryDirectory(prefix="ledger elsewhere ") as far:
            env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)}
            result = self.cli_hook(Path(far).resolve(), env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.tools(), 1)
            self.assertEqual(list(Path(far).iterdir()), [])

    def test_bound_root_skips_symlinked_stores_and_missing_folders(self):
        with tempfile.TemporaryDirectory(prefix="ledger link ") as outside:
            fake = Path(outside).resolve() / "project"
            fake.mkdir()
            (fake / ledger.STORE).symlink_to(self.root / ledger.STORE, target_is_directory=True)
            self.assertIsNone(ledger.bound_root(fake, "claude", "chat-a"))
            self.assertIsNone(ledger.bound_root(fake / "gone", "claude", "chat-a"))
        self.assertEqual(ledger.bound_root(self.root / "missing" / "deeper", "claude", "chat-a"), self.root)

    def test_restore_fits_the_host_cap(self):
        goal = GOAL.replace("unrelated edits.", "unrelated edits.\n- " + "Keep the public contract stable. " * 100)
        self.assertLess(len(goal), ledger.GOAL_LIMIT)
        ledger.initialize(self.root, "big", goal, "claude", "chat-big")
        state = STATE.replace("Debounce permits duplicate requests after the timer.", "Dead end. " * 600)
        self.assertLess(len(state), ledger.STATE_LIMIT)
        ledger.checkpoint(self.root, "big", state, 0, "claude", "chat-big")
        full, _ = ledger.render_handoff(self.root, "big")
        self.assertGreater(len(full), ledger.BOOTSTRAP_LIMIT)
        response = self.event("SessionStart", session="chat-big")
        text = response["hookSpecificOutput"]["additionalContext"]
        self.assertLessEqual(len(text), ledger.BOOTSTRAP_LIMIT)
        self.assertLessEqual(ledger.BOOTSTRAP_LIMIT, 9000)
        for kept in ("AC1: Concurrent submissions create one order", "Add the regression test", "Reproduced the race",
                     "HANDOFF.md", "shortened"):
            self.assertIn(kept, text)

    def test_busy_lock_is_retried_in_hooks(self):
        lock = self.root / ledger.STORE / ".lock"
        lock.mkdir()
        timer = threading.Timer(0.15, lock.rmdir)
        timer.start()
        try:
            self.event("PostToolUse")
        finally:
            timer.join()
        self.assertEqual(self.tools(), 1)
        lock.mkdir()
        try:
            started = time.monotonic()
            with self.assertRaisesRegex(ledger.LedgerError, "busy"):
                self.event("PostToolUse")
            self.assertLess(time.monotonic() - started, ledger.HOOK_LOCK_WAIT + 1)
        finally:
            lock.rmdir()

    def test_git_stops_at_the_deadline(self):
        seen = []

        def slow(command, **options):
            seen.append(options.get("timeout"))
            raise subprocess.TimeoutExpired(command, options.get("timeout"))

        with mock.patch.object(ledger.subprocess, "run", side_effect=slow):
            self.assertIsNone(ledger.git(self.root, "status"))
            self.assertEqual(seen, [8])
            with ledger.git_budget(0.2):
                self.assertIsNone(ledger.git(self.root, "status"))
                self.assertLessEqual(seen[-1], 0.2)
                time.sleep(0.25)
                self.assertIsNone(ledger.git(self.root, "status"))
                self.assertEqual(len(seen), 2)  # past the deadline git is not started at all
            self.assertIsNone(ledger.git(self.root, "status"))
            self.assertEqual(seen[-1], 8)
        self.assertEqual(ledger.snapshot(self.root)["git_available"], True)

    # Grounding and the sync guard: status answers read the ledger, and a stop is held once when the hook saw this
    # session open a pull request that no tracker row records.

    PR9 = "https://github.com/acme/shop/pull/9"

    def sync(self, session="chat-s", host="claude", mode=None, task="sync"):
        """A run with W1 merged, W2 pr-open and W3 doing, bound to its own session. Returns an event sender."""
        ledger.initialize(self.root, task, GOAL, host, session)
        ledger.track(self.root, task, "W1", title="Add the pending guard", state="doing")
        ledger.track(self.root, task, "W1", state="pr-open", pr="https://github.com/acme/shop/pull/7")
        ledger.track(self.root, task, "W1", state="merged")
        ledger.track(self.root, task, "W2", title="Retry after failure", state="doing")
        ledger.track(self.root, task, "W2", state="pr-open", pr="https://github.com/acme/shop/pull/8")
        ledger.track(self.root, task, "W3", title="Document the retry", state="doing")
        if mode:
            ledger.write_json(self.root / ledger.STORE / "config.json", {"sync_guard": mode})
        return lambda name="Stop", **extra: self.event(name, host=host, session=session, **extra)

    def opened(self, send, url=None, command="gh pr create --fill"):
        return send("PostToolUse", tool_name="Bash", tool_input={"command": command}, cwd=str(self.root),
                    tool_response={"stdout": f"Creating pull request for feat/docs into main\n{url or self.PR9}\n",
                                   "stderr": ""})

    def pull(self, number):
        return f"https://github.com/acme/shop/pull/{number}"

    def binding(self, session="chat-s", host="claude"):
        return ledger.read_json(ledger.session_path(self.root, host, session))

    def test_status_prompt_injects_fresh_rows_every_time(self):
        send = self.sync()
        first = send("UserPromptSubmit", prompt="status?")["hookSpecificOutput"]["additionalContext"]
        for expected in ("| W3 | doing |", "| W2 | pr-open |", "1 merged", "read from disk"):
            self.assertIn(expected, first)
        ledger.track(self.root, "sync", "W3", state="pr-open", pr=self.PR9)
        second = send("UserPromptSubmit", prompt="where are we?")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("| W3 | pr-open |", second)
        again = send("UserPromptSubmit", prompt="is everything deployed and live")
        self.assertIn("| W3 | pr-open |", again["hookSpecificOutput"]["additionalContext"])
        self.assertLess(len(second), ledger.BOOTSTRAP_LIMIT)
        self.assertIsNone(send("UserPromptSubmit", prompt="add a retry to the client"))

    def test_status_prompt_without_a_tracker_gives_the_checkpoint(self):
        self.cp()
        self.event("UserPromptSubmit", prompt="carry on")
        text = self.event("UserPromptSubmit", prompt="what's done?")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Checkpoint: revision 1, written 0 min ago", text)
        self.assertIn("Add the regression test", text)

    def test_status_words_match_report_routing_cases(self):
        rows = [json.loads(line) for line in (ROOT / "evals/routing/cases/report.jsonl").read_text().splitlines()]
        for row in rows:
            if row.get("expect") == "report":
                self.assertTrue(ledger.STATUS_PROMPT.search(row["prompt"]), row["prompt"])
            else:
                self.assertFalse(ledger.STATUS_PROMPT.search(row["prompt"]), row["prompt"])
        self.assertTrue(ledger.status_like("W3 verified yet?", {"W3": {"state": "doing"}}))
        self.assertFalse(ledger.status_like("can you rename this helper?", {"W3": {"state": "doing"}}))

    def test_compaction_restore_says_the_summary_is_unverified(self):
        send = self.sync()
        text = send("SessionStart", source="compact")["hookSpecificOutput"]["additionalContext"]
        self.assertIn("unverified until re-read", text)
        self.assertNotIn("unverified until re-read",
                         send("SessionStart", source="startup")["hookSpecificOutput"]["additionalContext"])

    def test_pr_create_output_becomes_pending_until_recorded(self):
        send = self.sync()
        told = self.opened(send)["hookSpecificOutput"]["additionalContext"]
        self.assertIn(self.PR9, told)
        self.assertIn(f"track --task sync --id W3 --state pr-open --pr {self.PR9}", told)
        self.assertEqual([entry["pr"] for entry in self.binding()["sync"]["pending"]], [self.PR9])
        self.assertIsNone(self.opened(send))  # seen once
        self.assertTrue(any(self.PR9 in fact for fact in ledger.doctor(self.root, "sync")["out_of_step"]))
        send("PreCompact")
        handoff = (self.root / ledger.STORE / "tasks/sync/HANDOFF.md").read_text()
        self.assertIn("## Unrecorded activity", handoff)
        self.assertIn(self.PR9, handoff)
        ledger.track(self.root, "sync", "W3", state="pr-open", pr=self.PR9)
        self.assertIsNone(send("Stop"))
        self.assertEqual(self.binding()["sync"]["pending"], [])
        self.assertEqual(ledger.doctor(self.root, "sync")["out_of_step"], [])
        send("PreCompact")
        self.assertNotIn("Unrecorded activity", (self.root / ledger.STORE / "tasks/sync/HANDOFF.md").read_text())

    def test_pr_recorded_by_number_counts(self):
        send = self.sync()
        self.opened(send)
        ledger.track(self.root, "sync", "W3", state="pr-open", pr="#9")
        self.assertIsNone(send("Stop"))

    def test_pr_is_not_tracked_for_a_task_without_a_tracker(self):
        send = lambda name, **extra: self.event(name, **extra)  # the fixture task "checkout" has no tracker
        self.assertIsNone(self.opened(send))
        self.assertEqual(self.binding("chat-a")["sync"]["pending"], [])
        self.assertIsNone(send("Stop"))

    def test_pr_url_without_create_command_is_ignored(self):
        send = self.sync()
        for command in ("gh pr view 9 --web", "echo done", "git push -u origin feat/docs"):
            self.assertIsNone(self.opened(send, command=command))
        failed = send("PostToolUse", tool_name="Bash", tool_input={"command": "gh pr create --fill"},
                      tool_response={"stdout": "", "stderr": "pull request create failed: no commits"})
        self.assertIsNone(failed)
        outside = send("PostToolUse", tool_name="Bash", tool_input={"command": "gh pr create --fill"},
                       cwd=tempfile.gettempdir(), tool_response={"stdout": self.PR9})
        self.assertIsNone(outside)
        self.assertEqual(self.binding()["sync"]["pending"], [])
        self.assertIsNone(send("Stop"))

    def test_only_a_real_gh_pr_create_counts(self):
        send = self.sync()
        for command in ("grep -rn 'gh pr create' docs/", "echo \"then run gh pr create --fill\"", "man gh pr create",
                        "cat notes.md  # gh pr create later", "git log --grep='gh pr create'"):
            self.assertIsNone(self.opened(send, command=command), command)
        exists = send("PostToolUse", tool_name="Bash", tool_input={"command": "gh pr create --fill"}, cwd=str(self.root),
                      tool_response={"stdout": f"a pull request for branch feat/docs into branch main already exists:\n{self.PR9}\n"})
        self.assertIsNone(exists)
        self.assertEqual(self.binding()["sync"]["pending"], [])
        for command in ("cd api && gh pr create --fill", "GH_TOKEN=$T gh pr create -t x -b y",
                        "git push -u origin x; gh -R acme/shop pr create --fill", "(cd api && gh pr create --fill)"):
            ledger.write_json(ledger.session_path(self.root, "claude", "chat-s"), {**self.binding(), "sync": {}})
            self.assertIsNotNone(self.opened(send, command=command), command)

    def test_the_hook_keeps_no_command_output_or_reply_text(self):
        send = self.sync()
        self.opened(send, command="gh pr create --title 'Customer rollout for Northwind' --fill")
        send("Stop", last_assistant_message="W3 is verified, said the Northwind rollout note.")
        send("UserPromptSubmit", prompt="status of the Northwind rollout?")
        stored = ledger.session_path(self.root, "claude", "chat-s").read_text()
        for private in ("Northwind", "Creating pull request", "rollout", "--title"):
            self.assertNotIn(private, stored)
        self.assertIn(self.PR9, stored)

    def test_the_reply_is_not_read(self):
        """Cut after three adversarial reviews: patterns held truthful replies. See .out-of-scope/."""
        send = self.sync()
        table = "| ID | State |\n|---|---|\n| W3 | verified |\n| W2 | merged |"
        for reply in ("W3 verified.", "Everything is merged.", table, "0 verified · 0 released · 3 merged · 0 doing",
                      None, 12, ["W3 verified"], "word " * 400000):
            self.assertIsNone(send("Stop", last_assistant_message=reply), str(reply)[:40])
        self.assertFalse(hasattr(ledger, "reply_claims"))
        self.assertEqual(self.binding()["sync"]["blocked"], [])

    def test_sync_blocks_once_with_exact_command(self):
        send = self.sync()
        self.opened(send)
        result = send("Stop")
        self.assertEqual(result["decision"], "block")
        for expected in (ledger.SYNC_TAG, self.PR9, f"track --task sync --id W3 --state pr-open --pr {self.PR9}",
                         "not part of this run needs nothing more", "tier, scope and won't-do list are unchanged"):
            self.assertIn(expected, result["reason"])
        again = send("Stop", stop_hook_active=True)
        self.assertNotEqual((again or {}).get("decision"), "block")

    def test_sync_never_blocks_twice_for_one_finding_or_twice_in_a_row(self):
        send = self.sync()
        self.opened(send)
        self.assertEqual(send("Stop")["decision"], "block")
        send("UserPromptSubmit", prompt="thanks, anything else?")  # a human prompt re-arms the guard
        self.assertNotEqual((send("Stop") or {}).get("decision"), "block")  # the same finding is not repeated
        self.opened(send, url=self.pull(10))
        self.assertEqual(send("Stop")["decision"], "block")  # a new one is held
        self.opened(send, url=self.pull(11))
        second = send("Stop")
        self.assertNotIn("decision", second)  # not twice in a row without a human prompt
        self.assertIn(self.pull(11), second["systemMessage"])
        self.assertIsNone(send("Stop"))  # and said once

    def test_sync_own_text_and_host_notices_do_not_rearm(self):
        send = self.sync(host="codex", session="codex-s")
        self.opened(send)
        reason = send("Stop")["reason"]
        for prompt in (reason, "<task-notification>worker finished</task-notification>"):
            send("UserPromptSubmit", prompt=prompt)
        self.opened(send, url=self.pull(10))
        self.assertNotIn("decision", send("Stop") or {})
        send("UserPromptSubmit", prompt="go on")
        self.opened(send, url=self.pull(11))
        self.assertEqual(send("Stop")["decision"], "block")

    def test_sync_stops_after_the_session_cap(self):
        send = self.sync()
        state = self.binding()
        state["sync"] = {"blocks": ledger.SYNC_SESSION_CAP}
        ledger.write_json(ledger.session_path(self.root, "claude", "chat-s"), state)
        self.opened(send)
        self.assertNotIn("decision", send("Stop"))

    def test_sync_skips_plan_mode_and_inactive_goals(self):
        send = self.sync()
        self.opened(send)
        self.assertIsNone(send("Stop", permission_mode="plan"))
        self.assertEqual(self.binding()["sync"]["blocked"], [])  # plan mode records nothing as raised
        ledger.set_status(self.root, "sync", "paused", "The user asked to pause")
        self.assertIsNone(send("Stop"))

    def test_sync_warn_and_off_never_block(self):
        send = self.sync(mode="warn")
        self.opened(send)
        warned = send("Stop")
        self.assertNotIn("decision", warned)
        self.assertIn(self.PR9, warned["systemMessage"])
        ledger.write_json(self.root / ledger.STORE / "config.json", {"sync_guard": "off"})
        self.assertIsNone(self.opened(send, url=self.pull(10)))
        self.assertIsNone(send("Stop"))
        off = send("UserPromptSubmit", prompt="status?")["hookSpecificOutput"]["additionalContext"]
        for gone in ("read from disk", "Unrecorded activity", self.PR9):  # off is the 0.5.0 behaviour
            self.assertNotIn(gone, off)
        self.assertEqual(ledger.doctor(self.root, "sync")["out_of_step"], [])
        ledger.write_json(self.root / ledger.STORE / "config.json", {"sync_guard": "block"})
        send("UserPromptSubmit", prompt="carry on")
        self.opened(send, url=self.pull(11))
        with mock.patch.dict(os.environ, {"ISTACK_SYNC_GUARD": "off"}):
            self.assertIsNone(send("Stop"))
        with mock.patch.dict(os.environ, {"ISTACK_SYNC_GUARD": "nonsense"}):
            self.assertEqual(send("Stop")["decision"], "block")

    def test_sync_switch_reads_sloppy_values(self):
        for value, mode in (("Off", "off"), (" WARN ", "warn"), (False, "off"), (True, "block"), (None, "block"),
                            ("sometimes", "block"), (0, "block")):
            ledger.write_json(self.root / ledger.STORE / "config.json", {"sync_guard": value})
            self.assertEqual(ledger.load_config(self.root)["sync_guard"], mode, value)

    def test_sync_facts_ride_on_keep_going_reason(self):
        stop = self.keep()
        self.event("PostToolUse", session="chat-k", tool_name="Bash", tool_input={"command": "gh pr create --fill"},
                   tool_response={"stdout": self.PR9}, cwd=str(self.root))
        first = stop()
        self.assertEqual(first["decision"], "block")
        self.assertIn(ledger.KEEP_TAG, first["reason"])
        self.assertIn(self.PR9, first["reason"])
        ledger.track(self.root, "keep", "M0", note="progress")
        second = stop()
        self.assertEqual(second["decision"], "block")
        self.assertNotIn(self.PR9, second["reason"])  # told once

    def test_sync_reason_passes_the_prompt_guard(self):
        spec = importlib.util.spec_from_file_location("guard", ROOT / "skills/istack-mode/scripts/guard.py")
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        send = self.sync()
        ledger.track(self.root, "sync", "T1-token", title="Rotate the API token", state="doing")
        self.opened(send)
        reason = send("Stop")["reason"]
        self.assertIn("rows in doing: T1-token, W3", reason)
        self.assertEqual(guard.find_secrets(reason, include_weak=True), [])

    def test_keep_going_and_handoff_survive_a_sync_crash(self):
        stop = self.keep()
        with mock.patch.object(ledger, "sync_guard", side_effect=RuntimeError("boom")), \
                mock.patch.object(ledger, "sync_facts", side_effect=RuntimeError("boom")):
            self.assertEqual(stop()["decision"], "block")
            self.assertTrue((self.root / ledger.STORE / "tasks/keep/HANDOFF.md").exists())
            self.assertIsNone(self.event("PostToolUse", session="chat-k", tool_name="Bash",
                                         tool_input={"command": "gh pr create"}, tool_response={"stdout": self.PR9}))
        with mock.patch.object(ledger, "status_context", side_effect=RuntimeError("boom")):
            self.event("UserPromptSubmit", session="chat-k", prompt="status?")  # no exception

    def test_config_and_binding_written_by_0_5_0_still_work(self):
        send = self.sync()
        ledger.write_json(self.root / ledger.STORE / "config.json", {"remind_after_tools": 20, "stop_guard": False})
        old = self.binding()
        old.pop("sync", None)
        ledger.write_json(ledger.session_path(self.root, "claude", "chat-s"), old)
        self.assertEqual(ledger.load_config(self.root)["sync_guard"], "block")
        self.opened(send)
        self.assertEqual(send("Stop")["decision"], "block")
        (self.root / ledger.STORE / "config.json").write_text("not json")
        self.assertEqual(ledger.load_config(self.root)["remind_after_tools"], 20)

    def test_reminder_lists_unrecorded_activity(self):
        send = self.sync()
        self.opened(send)
        result = None
        for _ in range(19):
            result = send("PostToolUse", tool_name="Read", tool_input={"file_path": str(self.root / "README.md")})
        text = result["hookSpecificOutput"]["additionalContext"]
        self.assertIn("checkpoint due", text)
        self.assertIn(self.PR9, text)

    # Findings of the adversarial reviews of 0.6.0, each kept as a regression test.

    def test_rebinding_does_not_make_the_guards_forget(self):
        send = self.sync()
        self.opened(send)
        self.assertEqual(send("Stop")["decision"], "block")
        for _ in range(3):
            ledger.bind(self.root, "sync", "claude", "chat-s")
            self.assertNotEqual((send("Stop") or {}).get("decision"), "block")
        self.assertEqual([entry["pr"] for entry in self.binding()["sync"]["pending"]], [self.PR9])
        self.assertTrue(ledger.doctor(self.root, "sync")["out_of_step"])
        stop = self.keep(cap=2)
        self.assertEqual(stop()["decision"], "block")
        ledger.bind(self.root, "keep", "claude", "chat-k")
        self.assertEqual(self.binding("chat-k")["keep"]["count"], 1)
        ledger.bind(self.root, "checkout", "claude", "chat-k")  # another task starts clean
        self.assertNotIn("sync", self.binding("chat-k"))
        self.assertNotIn("keep", self.binding("chat-k"))

    def test_bound_root_never_starts_git(self):
        child = self.nested_repo()
        with tempfile.TemporaryDirectory(prefix="ledger plain ") as plain, \
                mock.patch.object(ledger, "git", side_effect=AssertionError("git was started")):
            self.assertIsNone(ledger.bound_root(child, "claude", "stranger"))
            self.assertIsNone(ledger.bound_root(Path(plain), "claude", "chat-a"))
            self.assertEqual(ledger.bound_root(child, "claude", "chat-a"), self.root)
            (Path(plain) / ".git").write_text("gitdir: /nowhere/at/all\n")
            self.assertIsNone(ledger.bound_root(Path(plain), "claude", "chat-a"))
            (Path(plain) / ".git").write_text("not a pointer\n")
            self.assertIsNone(ledger.bound_root(Path(plain), "claude", "chat-a"))

    def test_an_odd_session_file_or_config_breaks_nothing(self):
        send = self.sync()
        ledger.bind(self.root, "sync", "claude", "peer")
        peer = ledger.session_path(self.root, "claude", "peer")
        for odd in ({"pending": 7}, {"pending": [7, "x", {"kind": "pr", "pr": 9}]}, [], "text"):
            ledger.write_json(peer, {"task": "sync", "sync": odd})
            self.assertIn("Durable goal", send("SessionStart")["hookSpecificOutput"]["additionalContext"])
            self.assertEqual(ledger.doctor(self.root, "sync")["out_of_step"], [])
        peer.write_text("{ not json")
        self.assertIn("Durable goal", send("SessionStart")["hookSpecificOutput"]["additionalContext"])
        mine = ledger.session_path(self.root, "claude", "chat-s")
        ledger.write_json(mine, {**self.binding(), "sync": {"pending": 7, "blocked": "x", "told": None, "blocks": "many"}})
        self.opened(send)
        self.assertEqual(send("Stop")["decision"], "block")
        for odd in (None, "soon", -3, 10 ** 9, [20]):
            ledger.write_json(self.root / ledger.STORE / "config.json", {"remind_after_tools": odd})
            self.assertIsNone(send("PostToolUse", tool_name="Read", tool_input={}))

    def test_checkpoint_reminder_is_tagged_and_keeps_the_sync_message(self):
        send = self.sync(host="codex", session="codex-c")
        ledger.write_json(self.root / ledger.STORE / "config.json", {"stop_guard": True, "sync_guard": "warn"})
        self.opened(send)
        result = send("Stop")
        self.assertEqual(result["decision"], "block")
        self.assertIn(ledger.CHECKPOINT_TAG, result["reason"])
        self.assertIn(self.PR9, result["systemMessage"])
        state = self.binding("codex-c", "codex")
        state["sync"]["armed"] = False
        ledger.write_json(ledger.session_path(self.root, "codex", "codex-c"), state)
        send("UserPromptSubmit", prompt=result["reason"])  # the reminder, fed back as a prompt by the host
        self.assertFalse(self.binding("codex-c", "codex")["sync"]["armed"])

    def test_shortened_restore_names_everything_it_leaves_out(self):
        goal = GOAL.replace("unrelated edits.", "unrelated edits.\n- " + "Keep the public contract stable. " * 100)
        ledger.initialize(self.root, "big", goal, "claude", "chat-big")
        ledger.track(self.root, "big", "W1", title="First slice", state="doing")
        ledger.block(self.root, "big", "B1", "Sign in to the staging CLI", "deployctl login --env staging", "W1")
        state = STATE.replace("Debounce permits duplicate requests after the timer.", "Dead end. " * 600)
        ledger.checkpoint(self.root, "big", state, 0, "claude", "chat-big")
        text = self.event("SessionStart", session="chat-big")["hookSpecificOutput"]["additionalContext"]
        self.assertLessEqual(len(text), ledger.BOOTSTRAP_LIMIT)
        self.assertIn("deployctl login --env staging", text)  # the human-only step survives
        self.assertIn("Left out here: Dead ends, the repository snapshot.", text)

    def test_handoff_does_not_call_an_unreadable_tree_clean(self):
        with mock.patch.object(ledger, "git", return_value=None):
            text, warnings = ledger.render_handoff(self.root, "checkout")
        self.assertIn("Dirty: unknown", text)
        self.assertNotIn("Dirty: False", text)
        self.assertTrue(any("unavailable" in warning for warning in warnings))

if __name__ == "__main__":
    unittest.main()
