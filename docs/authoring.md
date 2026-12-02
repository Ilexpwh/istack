# Writing a skill

Every skill in this pack follows one template so an agent always knows where to look. The validator (`scripts/validate.py`) enforces the parts marked **required**.

## Folder

```
skills/<name>/
  SKILL.md              required, at most 150 lines including frontmatter
  agents/openai.yaml    required, Codex display metadata
  references/*.md       optional, loaded only when a step points to it
  scripts/              optional, executed, never loaded
  assets/               optional, templates the skill copies
```

## Frontmatter

```yaml
---
name: <folder name>                      # required, must match the folder
description: <what it does>. Use when <trigger words a real request contains>. Not for <nearest wrong use>.
disable-model-invocation: true           # only for skills a person types on purpose
metadata:
  phase: build                           # required: entry, intake, charter, design, plan, build,
                                         # verify, review, ship, report, ledger, learn, workspace
                                         # (maintainer skills in .agents/skills/ use: maintain)
---
```

**Frontmatter format.** Keep every value on one line. Don't use `: ` or ` #` inside an unquoted value: real YAML rejects the first and the package script treats the second as a comment. User-invoked skills may add `argument-hint: "[what to type]"`.

**Description rules.**
- Lead with the action, then `Use when`, then `Not for`. The description is the only part loaded before the skill fires, so it is the routing signal.
- Use the words people actually type ("status", "is it deployed", "draft a reply"), including short ones.
- Never summarise the steps. An agent that reads a summary may follow it instead of the skill.
- At most 1,024 characters, and for a model-invoked skill, name plus description under 450. Claude Code lists every model-invoked skill in each session and shortens the list past about 8,000 characters on a 200k-token model, so the validator keeps the total under 7,500. Cut words a request wouldn't contain before you cut triggers, and rerun the routing evals.

**Invocation policy.**
- Model-invoked (default): craft skills that should fire on a natural request, such as `tdd` or `land`.
- User-invoked (`disable-model-invocation: true`): skills that are expensive, opinionated or start a long run, such as `istack-mode`, `charter` or `retro`. Codex ignores that flag, so these also set `policy: allow_implicit_invocation: false` in `agents/openai.yaml`.
- Playbooks call sibling skills by reading `../<name>/SKILL.md`, so invocation policy never blocks routing.

## Body (required sections, in this order)

```markdown
# <Title>

<One sentence: what the skill produces.>

## When to use
- <situation>
**Not for:** <situation, and which skill covers it>

## Steps
1. **<Step>.** <What to do.> *Done when:* <observable result>.

## Red flags
| If you're thinking | Do this instead |
|---|---|
| <a rationalization seen in real runs> | <the correction> |

## Verify
- [ ] <checkable item>

## Reply
<The exact shape of the final message: fields, order, links.>
```

A skill may add its own sections between the required ones when it needs them (for example `## Safety rules`), as long as the required ones keep their order. An optional `## Credits` section at the end names the ideas borrowed and where from. Prose in this pack is original; ideas are credited.

## Paths and working files
- Paths written in a file are relative to that file (`../../retro/references/transcripts.md` from a `references/` file).
- Call the ledger CLI as `../ledger/scripts/ledger.py` from the skill folder (Claude Code: `${CLAUDE_SKILL_DIR}/../ledger/scripts/ledger.py`).
- Drafts made before a ledger task exists go in `work/` at the workspace root. After `init`, working files go in the task's `run/` folder (`issues/`, `briefs/`, `messages/`, `evidence/`).

## Style
- Imperative, short sentences. Cut any line that doesn't change a decision.
- Cite principles by file name (`seen-working`) instead of restating them.
- Put long checklists, rubrics and examples in `references/` and point to them from a step.
- No private names, hosts, accounts or secrets. Use `example.com`, `acme`, `staging`.
