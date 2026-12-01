# Message shapes

Every shape starts with the answer or the ask. Keep chat messages to about six lines. Translate the shape, not word for word: write it the way the recipient writes.

## Review and validate request
```
@<login> could you validate <what> on <target> by <date>?
Change: <one line> (<PR link>)
Check: <URL or command> → expect <result>
Released to <target> at <time>: <release run link>
```

The same in Chinese, with identifiers left as they are:
```
@<login> 麻烦在 staging 验证一下 PR 412 的重试逻辑，今天下班前可以吗？
改动：支付回调失败时最多重试 3 次（<PR 链接>）
验证：打开 https://staging.example.com/orders/test → 预期状态为 paid
```

## Reply to a question
```
<The answer in one line: yes, no, a number, a date.>
<Why, one line, with a link.>
<Next step and its owner, if any.>
```

## It's done
```
<What> is <merged | released to <target> | verified on <target>>: <PR link>.
Checked: <check> → <result> (<link, or the decisive line quoted>)
<What they need to do, or "Nothing needed from you.">
```

## Need a decision
```
Need your call on <question> by <date>: <option A> (recommended) or <option B>.
<Why A, one line.> <link>
```

## PR review comment
```
<blocking | non-blocking | question>: <what breaks, and when>.
<The command or test that shows it, and its output line.>
<The suggested change, as a suggestion block if it is small.>
```

## Sending from files
```sh
gh pr comment <n> --body-file run/messages/<slug>.md
gh issue comment <n> --body-file run/messages/<slug>.md
gh pr review <n> --comment --body-file run/messages/<slug>.md
gh api --method POST repos/{owner}/{repo}/pulls/<n>/comments/<comment-id>/replies -F body=@run/messages/<slug>.md
```

Inline review comments go through a JSON payload built from the file, never from shell text:

```sh
jq -n --rawfile body run/messages/<slug>.md --arg path <file> --argjson line <n> --arg sha <head sha> \
  '{body: $body, path: $path, line: $line, side: "RIGHT", commit_id: $sha}' > run/messages/<slug>.json
gh api --method POST repos/{owner}/{repo}/pulls/<n>/comments --input run/messages/<slug>.json
```

For a chat tool, use its CLI's file or stdin option. If it has neither, hand the file over instead of pasting text into a command.

Only `--approve` or `--request-changes` a PR when the user asked for that verdict.
