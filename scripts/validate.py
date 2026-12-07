#!/usr/bin/env python3
"""Validate the istack package: skills, agents, manifests, links, hooks, evals and secret hygiene.

    python3 scripts/validate.py [--private-terms FILE]

--private-terms (or $ISTACK_PRIVATE_TERMS, or ~/.istack/private-terms.txt if it exists) names a local,
never-committed file with one word per line (company, colleague, host names) that must not appear
in the repository. CI runs without it; run it locally before publishing.
"""
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/ledger/scripts"))
sys.path.insert(0, str(ROOT / "skills/istack-mode/scripts"))
import ledger  # noqa: E402
import guard  # noqa: E402

spec = importlib.util.spec_from_file_location("package", ROOT / "scripts/package.py")
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)

REQUIRED_SECTIONS = ("## When to use", "## Steps", "## Red flags", "## Verify", "## Reply")
MAX_SKILL_LINES = 150
TEXT_SUFFIXES = {".md", ".py", ".json", ".jsonl", ".yaml", ".yml", ".toml", ".txt", ".sh", ".html", ".css", ".js"}
problems = []


def problem(message):
    problems.append(message)


def text_files():
    """Files git would commit (tracked plus untracked, minus ignored). Ignored private inboxes are skipped."""
    listed = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                            capture_output=True, check=False)
    if listed.returncode == 0:
        candidates = [ROOT / name for name in listed.stdout.decode().split("\0") if name]
    else:
        candidates = [path for path in ROOT.rglob("*") if ".git" not in path.relative_to(ROOT).parts]
    for path in candidates:
        parts = path.relative_to(ROOT).parts
        if path.is_file() and not path.is_symlink() and path.suffix in TEXT_SUFFIXES \
                and ledger.STORE not in parts and "__pycache__" not in parts:
            yield path


def check_manifests():
    for relative in ("plugin.json", ".codex-plugin/plugin.json", ".claude-plugin/plugin.json"):
        manifest = json.loads((ROOT / relative).read_text())
        if manifest.get("name") != package.NAME or manifest.get("version") != package.VERSION:
            problem(f"{relative}: name/version must be {package.NAME} {package.VERSION}")
    if ledger.VERSION != package.VERSION:
        problem(f"ledger.py VERSION {ledger.VERSION} != package VERSION {package.VERSION}")
    if "hooks" in json.loads((ROOT / ".claude-plugin/plugin.json").read_text()):
        problem("Claude auto-discovers hooks/hooks.json; don't declare hooks in .claude-plugin/plugin.json")
    for path in ROOT.rglob("*.json"):
        if ".git" not in path.parts and ledger.STORE not in path.parts:
            try:
                json.loads(path.read_text())
            except ValueError as exc:
                problem(f"{path.relative_to(ROOT)}: invalid JSON ({exc})")
    stale = [rel for rel, content in package.outputs().items()
             if not (ROOT / rel).exists() or (ROOT / rel).read_text() != content]
    if stale:
        problem("Generated files out of date, run scripts/package.py: " + ", ".join(stale))


def maintainer_skills():
    for path in sorted((ROOT / ".agents/skills").glob("*/SKILL.md")):
        meta, body = package.frontmatter(path.read_text(encoding="utf-8"))
        yield path, meta or {}, body


def check_skills():
    names = []
    for path, meta, body in package.skills():
        names.append(path.parent.name)
        check_skill(path, meta, body, package.PHASES)
    for path, meta, body in maintainer_skills():
        check_skill(path, meta, body, ("maintain",))
    check_listing_budget()
    return names


# Claude Code lists every model-invocable skill's name and description in each session and shortens the list
# past about 1% of the context window (8,000 characters on a 200k-token model). Stay under it with room to spare.
LISTING_BUDGET = 7_500
LISTING_PER_SKILL = 450


def check_listing_budget():
    total = 0
    for path, meta, _ in package.skills():
        if str(meta.get("disable-model-invocation", "")).lower() == "true":
            continue
        size = len(meta.get("name", "")) + len(meta.get("description", ""))
        total += size
        if size > LISTING_PER_SKILL:
            problem(f"{path.relative_to(ROOT)}: name and description are {size} characters; keep them under "
                    f"{LISTING_PER_SKILL} so the skill list fits Claude Code's budget")
    if total > LISTING_BUDGET:
        problem(f"model-invocable skills list {total} characters of names and descriptions; keep the total under "
                f"{LISTING_BUDGET:,} (Claude Code shortens the list past about 8,000 on 200k-token models)")
    return total


def check_skill(path, meta, body, phases):
    rel = path.relative_to(ROOT)
    folder = path.parent.name
    text = path.read_text()
    if meta is None or not meta:
        problem(f"{rel}: missing frontmatter")
        return
    if meta.get("name") != folder:
        problem(f"{rel}: name must equal folder name {folder}")
    description = meta.get("description", "")
    if not description or len(description) > 1024:
        problem(f"{rel}: description missing or over 1,024 characters")
    if "Use when" not in description:
        problem(f"{rel}: description needs a 'Use when' clause")
    phase = (meta.get("metadata") or {}).get("phase")
    if phase not in phases:
        problem(f"{rel}: metadata.phase must be one of {', '.join(phases)}")
    if "disable-model-invocation" in meta and meta["disable-model-invocation"] not in ("true", "false"):
        problem(f"{rel}: disable-model-invocation must be true or false")
    lines = text.count("\n") + 1
    if lines > MAX_SKILL_LINES:
        problem(f"{rel}: {lines} lines; the limit is {MAX_SKILL_LINES}. Move detail to references/")
    positions = [body.find("\n" + heading + "\n") for heading in REQUIRED_SECTIONS]
    for heading, position in zip(REQUIRED_SECTIONS, positions):
        if position < 0:
            problem(f"{rel}: missing section '{heading}'")
    found = [p for p in positions if p >= 0]
    if found != sorted(found):
        problem(f"{rel}: sections must appear in the order {', '.join(REQUIRED_SECTIONS)}")
    codex = path.parent / "agents/openai.yaml"
    if not codex.is_file() or "display_name:" not in codex.read_text() or "default_prompt:" not in codex.read_text():
        problem(f"{rel}: needs agents/openai.yaml with display_name and default_prompt")


def check_agents():
    for path in sorted((ROOT / "agents").glob("*.md")):
        meta, _ = package.frontmatter(path.read_text())
        if not meta or meta.get("name") != path.stem or not meta.get("description"):
            problem(f"agents/{path.name}: needs frontmatter name={path.stem} and a description")


def check_links():
    pattern = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
    for path in text_files():
        if path.suffix != ".md":
            continue
        inside_code = False
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if line.strip().startswith("```"):
                inside_code = not inside_code
                continue
            if inside_code:
                continue
            for target in pattern.findall(line):
                if re.match(r"[a-z]+:", target) or target.startswith("#") or "$" in target or "<" in target:
                    continue
                file_part = target.split("#", 1)[0]
                if file_part and not (path.parent / file_part).exists():
                    problem(f"{path.relative_to(ROOT)}:{number}: broken link {target}")


def check_secrets_and_terms(private_file):
    terms = []
    if private_file and Path(private_file).expanduser().is_file():
        terms = [t.strip() for t in Path(private_file).expanduser().read_text().splitlines()
                 if t.strip() and not t.startswith("#")]
    term_pattern = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(map(re.escape, terms)) + r")(?![A-Za-z0-9])", re.I) \
        if terms else None
    for path in text_files():
        try:
            content = path.read_text()
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(content.splitlines(), 1):
            kinds = guard.find_secrets(line, include_weak=False)
            if kinds:
                problem(f"{path.relative_to(ROOT)}:{number}: secret-shaped string ({', '.join(kinds)})")
            if term_pattern and term_pattern.search(line):
                problem(f"{path.relative_to(ROOT)}:{number}: private term '{term_pattern.search(line).group(1)}'")
    return len(terms)


def check_evals(names):
    cases = ROOT / "evals/routing/cases"
    for name in names:
        path = cases / f"{name}.jsonl"
        if not path.is_file():
            problem(f"evals/routing/cases/{name}.jsonl is missing")
            continue
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        positive = sum(1 for r in rows if r.get("expect") == name)
        negative = sum(1 for r in rows if r.get("not") == name)
        if positive < 3 or negative < 2:
            problem(f"evals/routing/cases/{name}.jsonl: needs ≥3 positive and ≥2 negative cases ({positive}/{negative})")
        for row in rows:
            target = row.get("expect") or row.get("not")
            if target not in names or not row.get("prompt"):
                problem(f"evals/routing/cases/{name}.jsonl: bad row {row}")


def check_hooks():
    """Execute every configured hook command for both hosts against a throwaway project."""
    with tempfile.TemporaryDirectory(prefix="istack validation ") as folder:
        project = Path(folder)
        goal = (ROOT / "skills/ledger/assets/goal.example.md").read_text()
        state = (ROOT / "skills/ledger/assets/state.example.md").read_text()
        ledger.initialize(project, "fixture", goal)
        ledger.checkpoint(project, "fixture", state, 0)
        runs = 0
        for host, filename in (("claude", "hooks.json"), ("codex", "codex.json")):
            ledger.bind(project, "fixture", host, host + "-fixture")
            wiring = json.loads((ROOT / "hooks" / filename).read_text())["hooks"]
            if wiring.get("PreToolUse", [{}])[0].get("matcher") != "Bash":
                problem(f"hooks/{filename}: guard must match Bash on PreToolUse")
            for event, groups in wiring.items():
                for group in groups:
                    for handler in group["hooks"]:
                        payload = {"hook_event_name": event, "session_id": host + "-fixture", "cwd": str(project),
                                   "trigger": "manual", "source": "compact", "stop_hook_active": False,
                                   "prompt": "continue", "tool_name": "Bash",
                                   "tool_input": {"command": "git push --force"}}
                        env = dict(os.environ, PLUGIN_ROOT=str(ROOT), CLAUDE_PLUGIN_ROOT=str(ROOT))
                        env.pop("ISTACK_GUARD", None)
                        # nosec B602: runs the plugin's own hook commands from hooks/*.json, as the hosts do
                        result = subprocess.run(handler["command"], shell=True, executable="/bin/sh", cwd=project,  # nosec B602
                                                input=json.dumps(payload), text=True, capture_output=True,
                                                timeout=handler["timeout"], env=env)
                        runs += 1
                        if result.returncode != 0:
                            problem(f"{host}/{event}: exit {result.returncode}: {result.stderr.strip()}")
                            continue
                        is_guard = "guard.py" in handler["command"]
                        if is_guard and event == "PreToolUse":
                            decision = json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"]
                            if decision != "deny":
                                problem(f"{host}: guard did not deny a force-push")
                        elif event in ("SessionStart", "UserPromptSubmit", "PostToolUse", "Stop") \
                                and result.stdout.strip() and not isinstance(json.loads(result.stdout), dict):
                            problem(f"{host}/{event}: hook output must be a JSON object")
                        if not is_guard and host == "codex" and event == "PreCompact" and result.stdout:
                            problem("Codex PreCompact must be silent")
            if not (project / ledger.STORE / "tasks/fixture/HANDOFF.md").is_file():
                problem("PreCompact did not write HANDOFF.md")
            # A hook's cwd follows cd: the wired command must still find the session's store from a nested repository.
            nested = project / ("nested-" + host)
            nested.mkdir()
            subprocess.run(["git", "-C", str(nested), "init", "-q"], check=True, capture_output=True)
            session = ledger.session_path(project, host, host + "-fixture")
            before = ledger.read_json(session).get("tools", 0)
            payload = {"hook_event_name": "PostToolUse", "session_id": host + "-fixture", "cwd": str(nested),
                       "tool_name": "Read", "tool_input": {"file_path": str(nested / "README.md")}}
            env = dict(os.environ, PLUGIN_ROOT=str(ROOT), CLAUDE_PLUGIN_ROOT=str(ROOT))
            env.pop("CLAUDE_PROJECT_DIR", None)
            handler = wiring["PostToolUse"][0]["hooks"][0]
            # nosec B602: the plugin's own hook command again, run from the nested folder
            subprocess.run(handler["command"], shell=True, executable="/bin/sh", cwd=nested,  # nosec B602
                           input=json.dumps(payload), text=True, capture_output=True, timeout=handler["timeout"], env=env)
            runs += 1
            if ledger.read_json(session).get("tools", 0) != before + 1:
                problem(f"{host}: the ledger hook did not find its store from inside a nested repository")
        return runs


def main(argv):
    private = None
    if "--private-terms" in argv:
        private = argv[argv.index("--private-terms") + 1]
    private = private or os.environ.get("ISTACK_PRIVATE_TERMS")
    if not private and Path("~/.istack/private-terms.txt").expanduser().is_file():
        private = "~/.istack/private-terms.txt"
    check_manifests()
    names = check_skills()
    check_agents()
    check_links()
    terms = check_secrets_and_terms(private)
    check_evals(names)
    runs = check_hooks()
    if problems:
        print(f"{len(problems)} problem(s):", file=sys.stderr)
        for item in problems:
            print("  - " + item, file=sys.stderr)
        return 1
    print(f"Validated {len(names)} skills (+{len(list(maintainer_skills()))} maintainer), {len(list((ROOT / 'agents').glob('*.md')))} agents, 3 manifests, "
          f"{runs} hook executions, links, evals coverage, secret scan"
          + (f" and {terms} private terms." if terms else " (no private-terms file)."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
