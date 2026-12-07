# Auditing skill and plugin sprawl

Every installed skill puts its description into the agent's context and competes for routing. Count what loads, find duplicates and overlaps, then propose removals. Remove nothing without the human's approval.

## Count and find duplicates
Run from the project root. It prints a count per source, then every skill name found in more than one place.

```sh
python3 -I - "$PWD" <<'PY'
import json, sys
from collections import defaultdict
from pathlib import Path
home, project = Path.home(), Path(sys.argv[1])
sources = {
    "claude user": home / ".claude/skills",
    "agents user": home / ".agents/skills",
    "codex user": home / ".codex/skills",
    "claude project": project / ".claude/skills",
    "agents project": project / ".agents/skills",
}
seen = defaultdict(list)
for label, folder in sources.items():
    names = sorted(p.parent.name for p in folder.glob("*/SKILL.md"))
    print(f"{label:16} {len(names):4}  {folder}")
    for n in names:
        seen[n].append(label)
registry = home / ".claude/plugins/installed_plugins.json"
plugins = json.loads(registry.read_text()).get("plugins", {}) if registry.exists() else {}
for plugin, installs in plugins.items():
    for item in installs:
        scope = item.get("projectPath") or item.get("scope", "user")
        names = sorted(p.parent.name for p in Path(item.get("installPath", "/nonexistent")).glob("skills/*/SKILL.md"))
        print(f"plugin           {len(names):4}  {plugin} ({scope})")
        for n in names:
            seen[n].append(f"plugin {plugin}")
for plugin_dir in sorted((home / ".codex/plugins").glob("*/")):
    names = sorted(p.parent.name for p in plugin_dir.rglob("skills/*/SKILL.md"))
    if names:
        print(f"codex plugin     {len(names):4}  {plugin_dir.name}")
        for n in names:
            seen[n].append(f"codex plugin {plugin_dir.name}")
print("\nskills found in more than one place:")
for name, where in sorted(seen.items()):
    if len(set(where)) > 1:
        print(f"  {name}: {', '.join(sorted(set(where)))}")
PY
```

A plugin installed for one project loads only there; count it against that project.

## Judge overlap
- **Exact duplicate:** the same skill from two sources, or two versions of one plugin. Keep the newest, from one source.
- **Overlap with istack:** another skill that does the job of `handoff`, `pickup`, `retro`, `workspace`, `istack-setup`, `ledger` or the `istack-mode` router (names like `resume`, `checkpoint`, `session-*`, `reflect`, `setup-*`, `*-mode`). Two routers or two handoff skills split the routing signal; keep one.
- **Unused:** no transcript in the last 30 days mentions it (count with `grep -l '<name>' <transcripts> | wc -l` over the paths in `../../retro/references/transcripts.md`).

Read each flagged skill's description before proposing anything. Keep a skill the human relies on, even if it overlaps.

## Remove, after approval
- A user skill folder: move it to `~/.istack/removed-skills/<date>/` rather than deleting, so it can be restored.
- A plugin: use the host's plugin manager (`/plugin` in Claude Code; the plugin settings in Codex).
- Re-run the count and report before and after.
