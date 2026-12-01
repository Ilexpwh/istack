# clean-shared-hosts

Machines and repositories are shared with other agents and people. Leave their work alone and remove what you created.

## In practice
- Never `git reset --hard`, a plain force-push, `git clean -f` or a bare `git stash`. Worktrees share one stash stack. Use `--force-with-lease` only on your own branch (nobody else pushes to it), after checking the tree is unchanged.
- One worktree per change, on a `<type>/<slug>` branch (`feat`, `fix`, `docs`, `refactor`, `test`, `chore`). Never name a branch after a tool or person.
- Write message, issue and PR bodies to a file and pass the file. Inline text in shell commands gets interpreted.
- After merge: delete the branch and worktree, stop processes you started, restore temporary configuration.
