# Holding a stop for a merge the tracker does not show

**Decided:** 2026-12-08. **Reason:** The idea was a second proof for the sync guard: when this session merges a branch that a tracker row names and the row does not say `merged`, hold the stop once. It was built three ways for 0.7.0 and each version drew a false hold from an independent adversarial review that ran the code:

| Version | What it took as proof | What drew a false hold |
|---|---|---|
| 1 | The command names `git merge <branch>`, and the branch sits inside HEAD | A row in another repository with a branch of that name; the words inside a here-document or a commit message; a merge git refused; `feat/login` for a branch `login` |
| 2 | Also: HEAD's reflog records a merge of that name, in a checkout of the row's repository that is on another branch, and the command is read with its quotes | A tag of the branch's name; `GIT_DIR` in the hook's environment; a reflog entry made on another branch; a forged reflog action; a merge reverted in the same command |
| 3 | Also: the newest entry of that branch's own reflog, and the commit it brought in is the row's branch tip | The finding is stored when it is seen and repeated at Stop: a merge undone by a later command, or made hours earlier, was still held on. The folder the host reports stood in for the folder the command named |

Each fix was sound and each round found another way in. A hold needs a fact that is still true when the stop is held, and a merge is a state of a repository that the next command can change. Asking git again at Stop means running it in a folder the hook only knows from an earlier event.

**What ships instead.** The hook tells the agent once, when it sees the merge, in words that claim only what git's reflog records and that the session's command names it, with the command that records it. Until the row says `merged` the finding is listed in the checkpoint reminder, in `HANDOFF.md` and in `doctor` as what was recorded at its time, and the user gets one message at the stop. It never holds a stop (evidence E38). The pull-request finding still does: it rests on an address printed alone on a line by a command that has `gh pr create` in it, and the tracker either records that address or does not.

**What would reopen this.** A check at Stop that asks git again, in the row's own repository and not in a remembered folder, whether the branch that took the merge in still holds the row's branch; and a review that fails to draw a false hold from it.
