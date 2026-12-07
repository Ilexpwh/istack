# Evolving the stack

How to feed new sessions, runs and ideas into istack and get back a small, tested change. The reasoning is in [philosophy.md](philosophy.md). The maintainer skill [`evolve-stack`](../.agents/skills/evolve-stack/SKILL.md) runs this workflow when you start an agent inside this repository.

## What you can feed it

| Input | How to hand it over | What the agent extracts |
|---|---|---|
| Your sessions in any project | `--project <path>` (the agent runs the miner) | Prompt shape, commands typed, tool and agent use, repeated phrases, candidate corrections, all redacted |
| A finished run's ledger | Copy `run/SUMMARY.md`, `DECISIONS.md`, `BLOCKED.md`, `retro.md` into `evolve/inbox/` | Items that went backwards, recurring blockers, decisions worth generalising |
| An idea | A note in `evolve/inbox/idea-<slug>.md`: the problem, one example, what you'd like | One observation, rated like the rest |
| Another skill pack, article or host feature | A note in `evolve/inbox/source-<slug>.md` with the URL and what caught your eye | Borrowable ideas, each tied to a problem in the register or rejected |
| A bug in a script, hook or manifest | A GitHub issue, or a note in the inbox | A failing test first, then the fix |

`evolve/inbox/` is git-ignored. Nothing in it is ever committed.

## Copyable prompts

Start Claude Code or Codex in your istack checkout. Claude Code finds the skill through `.claude/skills` as `/evolve-stack`; in Codex, call `$evolve-stack`. Then:

```
/evolve-stack Mine my sessions in ~/work/api and ~/work/web since 2026-12-01 and update the stack.
```
```
/evolve-stack Process everything in evolve/inbox.
```
```
/evolve-stack Here is an idea: the agent should post a short status to chat every two hours on long AFK runs. Decide where it belongs.
```
```
/evolve-stack Compare https://github.com/<owner>/<pack> with istack. Borrow only what fixes a problem in docs/evidence.md.
```

To run the miner yourself:

```sh
python3 -I .agents/skills/evolve-stack/scripts/mine_sessions.py \
  --project ~/work/api --since 2026-12-01 \
  --private-terms ~/.istack/private-terms.txt \
  --out evolve/inbox/mined-api.md
```

`~/.istack/private-terms.txt` holds one word per line: employer, colleagues, hosts, products, anything that must never reach the public repo. The miner masks those words, and `validate.py` refuses a commit that contains them.

## The loop

1. **Gather** inputs into `evolve/inbox/`.
2. **Extract** one-line observations: trigger, behaviour, wanted behaviour, count, source pointer.
3. **Match** each against [evidence.md](evidence.md): it reinforces a row, contradicts one, or is new.
4. **Rate** strong, medium, weak or contradicted. Act on strong and medium. Ask the human about contradicted lessons.
5. **Place** each lesson on the ladder below.
6. **Change** on a `<type>/<slug>` branch, with routing cases, a register row and a LOG entry.
7. **Check** with tests, `package.py`, `validate.py --private-terms` and the routing evals. Run the behaviour eval too when a playbook, the router or the engine changed.
8. **Version** the change, add a CHANGELOG entry and commit. The human approves the push, tag and release.

## Where a lesson lands

Take the highest rung that can hold it.

1. **Hook or script:** it can be checked mechanically at the moment it happens (`skills/istack-mode/scripts/guard.py`, the ledger hook).
2. **Engine check:** it is about state the ledger already holds (`skills/ledger/scripts/ledger.py`, with a test in `tests/`).
3. **Validator rule:** it is about the pack's own files (`scripts/validate.py`).
4. **Principle:** it applies across most skills and the evidence is strong (`skills/istack-mode/principles/`). Keep it to about ten lines, and add it to [principles.md](principles.md) and the README.
5. **Playbook step:** skills are run in the wrong order, or one is missing for a kind of request.
6. **Skill step or red flag:** one procedure is missing a step, a check, or a known bad thought.
7. **Reference or template:** a checklist or artefact shape changes.
8. **Private profile:** the fact is about one person's environment. It goes in `~/.istack/profile.md`, not the pack.
9. **Nowhere:** record it in `.out-of-scope/` with the reason.

## Rules for each kind of change

**Editing a skill.** Follow [authoring.md](authoring.md). Keep the body under 150 lines; move detail to `references/`. If the description changes, rerun the routing evals and fix any case that moves.

**Adding a skill.** Only when nothing existing can compose the behaviour and it has three distinct trigger phrases. Add:
- the folder and `agents/openai.yaml`;
- routing cases;
- a row in the README skills table;
- a playbook step if a playbook should call it;
- a register row;
- then run `package.py` to regenerate `docs/skills.md` and the manifests.

**Renaming or removing a skill.** This is a major version. Update every playbook, skill and doc that names it (`grep -rn '<old-name>' .`), routing cases, the README and the CHANGELOG. Record removals in `.out-of-scope/`.

**Changing a shared contract** (file locations under `run/`, tracker states, the worker handback, the goal format). Find every caller with `grep`, change them in the same commit, and add an engine test when the engine enforces it.

**Changing the ledger engine.** Keep it standard-library Python 3.10+. Add tests in `tests/test_run.py` or `tests/test_ledger.py`. Keep old ledgers readable; a format break is a major version.

**Changing the guard.** Add a test case for the new pattern, and one for the false positive you're avoiding.

## Versioning and release

| Change | Version |
|---|---|
| Wording, fixes, new routing cases, docs | patch (0.1.x) |
| New skill, playbook, principle, engine feature or hook behaviour | minor (0.x.0) |
| Rename or removal, ledger format break, tier or thesis change | major |

Before 1.0, a major change bumps the minor number instead (0.1 → 0.2) and is marked **Breaking** in the CHANGELOG with upgrade steps.

1. Set the version in `scripts/package.py` and `skills/ledger/scripts/ledger.py`, then run `python3 scripts/package.py`.
2. Move the CHANGELOG's Unreleased entries under the new version.
3. Commit and push the branch, then wait for CI on that commit: it runs the suite on a disk and with settings the development machine does not have. Tag `vX.Y.Z` on the commit CI passed, push the tag, and create the GitHub release from the CHANGELOG section ([publishing.md](publishing.md)).

## Privacy checklist before every commit

- [ ] Nothing staged from `evolve/inbox/` or `work/` (`git status`).
- [ ] `python3 scripts/validate.py --private-terms ~/.istack/private-terms.txt` passes.
- [ ] Register rows and LOG entries are paraphrased: no quotes, names, hosts or secrets.
