# Maintaining ilex-stack

A methodology pack for coding agents: skills, a ledger engine, hooks and docs. Python 3.10+, standard library only.

## Commands
- Tests: `python3 -m unittest discover -s tests -v`
- Regenerate manifests, hook wiring and `docs/skills.md`: `python3 scripts/package.py` (never edit those files by hand)
- Validate everything: `python3 scripts/validate.py` (add `--private-terms FILE` locally before publishing)
- Routing evals: `python3 evals/routing/run.py --verbose`

## Map
- `skills/<name>/SKILL.md`: one skill each; template and rules in `docs/authoring.md`.
- `skills/ilex-mode/`: the router, `playbooks/`, `principles/`, `templates/`, `worker.md`, `scripts/guard.py`.
- `skills/ledger/scripts/ledger.py`: the ledger engine shared by every skill and both hosts' hooks.
- `agents/`: Claude Code subagents. `hooks/`: generated hook wiring. `evals/`: routing cases and behaviour fixtures.

## Rules
- Follow `docs/authoring.md` for every skill: required sections, ≤150 lines, trigger-first description, `metadata.phase`, `agents/openai.yaml`, and routing cases (≥3 positive, ≥2 negative).
- Write original prose. Credit borrowed ideas in the skill's `## Credits`.
- No private names, hosts, accounts or secret-shaped strings anywhere, including tests (build fake secrets at runtime).
- Keep one copy of the runtime: skills call `../ledger/scripts/ledger.py`; never vendor it per skill.
- Use temporary directories for hook and ledger tests. Never use real user state or transcripts as fixtures.
- Changes need an observed failure or a concrete gap (see `SCOPE.md`). Update `CHANGELOG.md`.
