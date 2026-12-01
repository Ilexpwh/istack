# Cleanup proofs and commands

## Record as you go
Cleanup can only remove what the run recorded. Whenever the run creates something that must not outlive it, add a line to the checkpoint's **Current state** under `Created:`:

```
Created:
- worktree ../.worktrees/fix-retry (branch fix/retry, PR 412)
- process 48213 `kubectl port-forward svc/api 8080:80` → port 8080
- config kube context staging (was: dev)
- temp /path/to/scratch/payloads/
```

## Branches
```sh
gh pr view <pr> --json state,mergedAt,headRefName,headRefOid
git rev-parse refs/heads/<branch>                     # must equal headRefOid
git branch --merged origin/main --format='%(refname:short)'
git branch -d <branch>                                # -D only with the PR proof above
git ls-remote --heads origin <branch>                 # still on the remote?
git push origin --delete <branch>                     # only if the tier allows and nobody else pushes to it
```

A squash or rebase merge leaves the branch out of `--merged`. The PR state plus a matching head commit is the proof in that case.

## Worktrees
```sh
git worktree list --porcelain
git -C <path> status --porcelain --untracked-files=all   # must print nothing
git -C <path> log --oneline <headRefOid>..HEAD           # must print nothing
lsof -d cwd -Fn 2>/dev/null | grep -F "n<path>"          # a process working inside it means in use
git worktree remove <path>                               # no --force
git worktree prune
```

If removal leaves a folder behind because of ignored build output, delete that folder only after `git worktree list` no longer shows it.

## Processes and ports
```sh
ps -p <pid> -o pid,command          # confirm it is still the process you started (ids get reused)
kill <pid>
kill -0 <pid> 2>/dev/null && echo alive || echo gone
lsof -nP -iTCP:<port> -sTCP:LISTEN  # prints nothing when the port is free
```

For background tasks the host started (a Claude Code background shell, a Codex task), stop them through the host, by task id.

## Disk, when the user asked about space
```sh
df -h .
du -sh <path>
```
Report before and after.
