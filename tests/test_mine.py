"""Session miner: human turns only, injected text dropped, slash commands decoded, redaction applied."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("mine", ROOT / ".agents/skills/evolve-stack/scripts/mine_sessions.py")
mine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mine)

TOKEN = "ghp_" + "Zz9" * 12  # assembled at runtime; no secret-shaped literal in the repository


def claude_user(text, when="2026-12-01T10:00:00Z", **extra):
    return {"type": "user", "timestamp": when, "message": {"role": "user", "content": text}, **extra}


class MineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, records):
        path = self.dir / name
        path.write_text("\n".join(json.dumps(r) for r in records) + "\n")
        return path

    def test_claude_turns_filters_and_tools(self):
        path = self.write("a.jsonl", [
            claude_user("continue"),
            claude_user("you should run the deploy yourself instead of giving me steps"),
            claude_user([{"type": "tool_result", "content": "ok"}]),
            claude_user("<system-reminder>injected</system-reminder>"),
            claude_user("Caveat: the messages below were generated", isMeta=True),
            claude_user("This session is being continued from a previous conversation that ran out of context."),
            claude_user("<command-name>/istack-mode</command-name><command-args>fix the parser</command-args>"),
            {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "name": "Bash", "input": {}},
                {"type": "tool_use", "name": "Agent", "input": {"subagent_type": "worker"}}]}},
        ])
        turns, tools = mine.read_turns(path)
        self.assertEqual([t for _, _, t in turns], [
            "continue", "you should run the deploy yourself instead of giving me steps", "/istack-mode fix the parser"])
        self.assertEqual(tools, {"Bash": 1, "Agent:worker": 1})

    def test_codex_turns(self):
        path = self.write("rollout-x.jsonl", [
            {"type": "session_meta", "payload": {"cwd": "/work/api"}},
            {"type": "response_item", "payload": {"role": "user", "content": [{"type": "input_text", "text": "<environment_context>x"}]}},
            {"type": "response_item", "payload": {"role": "user", "content": [{"type": "input_text", "text": "why did you skip the tests"}]}},
            {"type": "response_item", "payload": {"type": "function_call", "name": "shell"}},
        ])
        turns, tools = mine.read_turns(path)
        self.assertEqual([t for _, _, t in turns], ["why did you skip the tests"])
        self.assertEqual(tools["shell"], 1)

    def test_digest_redacts_and_reports(self):
        path = self.write("b.jsonl", [
            claude_user(f"stop, use this token {TOKEN} for the push"),
            claude_user("don't email ops@example.com or touch 10.1.2.3 on acmecorp again"),
            claude_user("old turn, never mind", when="2026-11-01T00:00:00Z"),
            claude_user("<command-name>/istack-mode</command-name>"),
        ])
        text = mine.digest([path], since="2026-12-01", terms=["acmecorp"])
        self.assertNotIn(TOKEN, text)
        self.assertIn("[redacted turn: GitHub token]", text)
        self.assertIn("[email]", text)
        self.assertIn("[ip]", text)
        self.assertIn("[private]", text)
        self.assertNotIn("acmecorp", text)
        self.assertNotIn("old turn", text)
        self.assertIn("`/istack-mode` × 1", text)
        self.assertIn("Human turns: 3", text)

    def test_project_key_matches_claude_folder_naming(self):
        self.assertEqual(mine.project_key("/tmp/a b/c.d"), mine.re.sub(r"[^A-Za-z0-9]", "-", str(Path("/tmp/a b/c.d").resolve())))


if __name__ == "__main__":
    unittest.main()
