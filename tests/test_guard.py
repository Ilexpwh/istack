"""Guard hook: secret detection in prompts and commands, destructive git commands."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "skills/istack-mode/scripts/guard.py"
sys.path.insert(0, str(GUARD.parent))
import guard

# Fake secrets are assembled at runtime so no literal secret-shaped string lives in the repository.
AWS = "AKIA" + "ABCDEFGHIJKLMNOP"
GITHUB = "ghp_" + "a1B2" * 9
PRIVATE = "-----BEGIN " + "RSA PRIVATE KEY-----"


def prompt(text):
    return {"hook_event_name": "UserPromptSubmit", "prompt": text}


def bash(command):
    return {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}}


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.env = dict(os.environ)
        os.environ.pop("ISTACK_GUARD", None)
        os.environ.pop("ISTACK_GUARD_SECRETS", None)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env)

    def assertBlocked(self, data, fragment=""):
        result = guard.respond("", data)
        self.assertIsNotNone(result, data)
        text = json.dumps(result)
        self.assertTrue("block" in text or "deny" in text, text)
        self.assertIn(fragment, text)
        return result

    def assertAllowed(self, data):
        self.assertIsNone(guard.respond("", data), data)

    def test_prompt_with_strong_secrets_is_blocked_without_echo(self):
        for secret, kind in ((AWS, "AWS access key"), (GITHUB, "GitHub token"), (PRIVATE, "private key")):
            result = self.assertBlocked(prompt(f"use this {secret} for the deploy"), kind)
            self.assertNotIn(secret, json.dumps(result))

    def test_prompt_with_password_value_is_blocked(self):
        self.assertBlocked(prompt("the ssh password is Tr0ub4dor&3 for the box"), "password value")
        scheme = "postgres"  # assembled here so the source holds no credential-shaped URL
        url = scheme + "://app:" + "s3cretPass" + "@db.example.com/app"
        self.assertBlocked(prompt("connect to " + url), "credentials in a URL")

    def test_placeholders_and_prose_are_allowed(self):
        self.assertAllowed(prompt("set password: $DB_PASSWORD in the env file"))
        self.assertAllowed(prompt("the token is <your-token-here>"))
        self.assertAllowed(prompt("rotate the api key please, it leaked yesterday"))
        self.assertAllowed(prompt("password: changeme123 is the example default"))
        self.assertAllowed(prompt("continue"))

    def test_warn_mode_lets_prompt_through_with_context(self):
        os.environ["ISTACK_GUARD_SECRETS"] = "warn"
        result = guard.respond("", prompt(f"key {AWS}"))
        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertNotIn(AWS, json.dumps(result))

    def test_guard_off(self):
        os.environ["ISTACK_GUARD"] = "off"
        self.assertAllowed(prompt(f"key {AWS}"))
        self.assertAllowed(bash("git reset --hard"))

    def test_destructive_git_is_denied(self):
        for command in ("git reset --hard origin/main", "git push --force origin feat/x", "git push -f",
                        "git push origin +feat/x", "git clean -fdx", "git stash", "git stash push",
                        "git -C /tmp/repo reset --hard", "cd repo && git stash && git pull",
                        "git checkout -- .", "git restore ."):
            self.assertBlocked(bash(command), "istack guard")

    def test_safe_git_is_allowed(self):
        for command in ("git push --force-with-lease origin feat/x", "git push -u origin feat/x",
                        "git stash list", "git stash -m 'wip on parser'", "git stash push -m wip",
                        "git reset --soft HEAD~1", "git clean -n", "git checkout -b feat/x",
                        "git restore --staged .", "git status && git log --oneline -5",
                        "echo 'git reset --hard' > notes.txt"):
            if command.startswith("echo"):
                # Quoted text inside another command is not a git call.
                self.assertAllowed(bash(command))
                continue
            self.assertAllowed(bash(command))

    def test_literal_secret_in_command_is_denied(self):
        self.assertBlocked(bash(f"curl -H 'Authorization: token {GITHUB}' https://api.example.com"), "GitHub token")
        self.assertAllowed(bash('curl -H "Authorization: token $GH_TOKEN" https://api.example.com'))

    def test_other_tools_are_ignored(self):
        self.assertAllowed({"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": "x"}})

    def test_cli_contract_and_fail_open(self):
        def run(payload):
            return subprocess.run([sys.executable, "-I", str(GUARD)], input=payload, capture_output=True,
                                  text=True, check=False, env={k: v for k, v in os.environ.items()
                                                                if not k.startswith("ISTACK_")})
        result = run(json.dumps(bash("git push --force")))
        self.assertEqual(result.returncode, 0)
        decision = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(decision["permissionDecision"], "deny")
        result = run("not json")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("allowed", result.stderr)


if __name__ == "__main__":
    unittest.main()
