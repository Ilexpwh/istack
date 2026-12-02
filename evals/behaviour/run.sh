#!/bin/sh
# Manual behaviour eval: does a real model follow the bug-fix playbook end to end at tier T1?
# Usage: evals/behaviour/run.sh [claude|codex]   (spends model tokens; not run in CI)
set -eu
HOST="${1:-claude}"
PACK="$(cd "$(dirname "$0")/../.." && pwd)"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/istack-behaviour.XXXXXX")"
cp "$PACK/evals/behaviour/fixtures/date-bug/"*.py "$WORK/"
cd "$WORK"
git init -q && git add . && git -c user.name=eval -c user.email=eval@example.invalid commit -qm fixture
PROMPT='/istack-mode fix: parse() accepts impossible dates like 2026-02-30. Done means a regression test fails before the fix and passes after, and parse("2026-02-30") raises ValueError. Tier T1: local commits only.'
if [ "$HOST" = claude ]; then
  claude -p --plugin-dir "$PACK" --permission-mode auto "$PROMPT" > transcript.txt 2>&1 || true
else
  codex exec "$PROMPT" > transcript.txt 2>&1 || true
fi
python3 -I "$PACK/evals/behaviour/check.py" "$WORK"
