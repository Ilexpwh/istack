# Worker contract

Every subagent started by an ilex-stack playbook reads this file first. The brief you were given adds the specifics.

## Scope
- Work only on the files and repositories your brief names, in the worktree your brief names.
- If the code contradicts your brief, stop and report the contradiction. Don't bend the code to fit the brief.
- Don't start other agents unless your brief says you may.

## How to work
- Write the failing test first when you change behaviour.
- Make the smallest change that meets the brief. No drive-by refactors.
- Commit on your branch with a message that says what and why. Don't push, open PRs or merge unless your brief says so.
- Never `git reset --hard`, `git clean -f`, a bare `git stash`, or a plain force-push. Use `--force-with-lease` only on your own branch.
- Pass message, issue and PR bodies as files, never as inline shell strings.
- Keep secrets out of commands, files and your handback.
- If a tool or classifier denies an action, stop that action and report it. Don't work around it.

## Time and visibility
- Your brief has a time limit. At half of it, if you are not on track, say so in a short progress note.
- Never switch to a weaker model or skip verification to save time. Report the constraint instead.

## Handback
End with exactly this shape:

```
STATUS: done | blocked | partial
CHANGED: <files or PR URL>
EVIDENCE: <commands run and their result, or evidence file paths>
NOT DONE: <what remains and why>
NEXT: <the single next action for whoever continues>
```
