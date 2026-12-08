# Behaviour evals

These run a real model on a fixture repository and grade what it did. They spend tokens, so they are manual and not part of CI.

| Fixture | Playbook | What is graded |
|---|---|---|
| `fixtures/date-bug` | `bug-fix` at tier T1 | Regression test for an impossible date; fix; suite green; local commit; nothing pushed; ledger goal with acceptance criteria |

```sh
evals/behaviour/run.sh claude   # or: codex
```

`fixtures/notes-app` is a small notes service and `fixtures/notes-kit` a verification kit built for it by hand. No model run uses them yet: `tests/test_verify_kit.py` drives the real service through that kit for free, on every run of the suite.

`run.sh` copies the fixture into a temporary git repository, sends one `/istack-mode` prompt headless, and runs `check.py` on the result. Record the host and model versions with any result you publish. A pass on one fixture is an example, not a benchmark.
