# Secrets hygiene

Run this on every security check. A secret is anything that grants access by itself: passwords, API keys, tokens, session cookies, private keys, signing secrets, connection strings with credentials, cloud access keys.

Never paste a found value into the report, the ledger, a commit message or chat. Refer to it by file, line and kind ("a cloud access key in `config/dev.yaml:12`"). Never test whether it works; that sends it to a service and proves nothing you need (`secrets-stay-out`).

Set `BASE` to the merge base and `HEAD` to the reviewed commit before running the commands below.

## 1. Files that should never be tracked

```sh
git ls-files | grep -Ei '(^|/)\.env($|\.)|\.pem$|\.key$|\.p12$|\.pfx$|\.jks$|(^|/)id_(rsa|ecdsa|ed25519)$|credentials|\.npmrc$|\.pypirc$|\.netrc$|kubeconfig|\.tfstate'
git diff --name-only --diff-filter=A "$BASE" "$HEAD" | grep -Ei '\.env|\.pem$|\.key$|secret|credential'
for f in .env .env.local id_rsa terraform.tfstate; do git check-ignore -q "$f" || echo "not ignored: $f"; done
```

An `.env.example` with placeholder values is fine. Check that the values really are placeholders.

## 2. Secret-shaped values added in the diff

```sh
git diff -U0 "$BASE" "$HEAD" | grep -nEi '^\+.*(password|passwd|secret|token|api[_-]?key|private[_-]?key|client[_-]?secret|auth[_-]?header|bearer|connection[_-]?string)[^,;]{0,20}[:=]'
git diff -U0 "$BASE" "$HEAD" | grep -nE '^\+.*://[^/[:space:]:@]+:[^/[:space:]@]+@'
```

The second line finds credentials inside URLs: a user name, a colon and a password between the scheme and an at sign before the host.

Keyword search misses provider tokens with no keyword next to them. Those have fixed prefixes: cloud access key ids (`AKIA<16 chars>`), source-host personal tokens, chat-platform bot tokens, payment-provider live keys, PEM private-key headers, and JSON web tokens (three base64url parts). Use a maintained local scanner rather than a home-made regex list:

```sh
gitleaks git --log-opts="$BASE..$HEAD"     # older versions: gitleaks detect --log-opts="$BASE..$HEAD"
```

Choose a scanner mode that does not contact the provider to verify a hit.

## 3. Secrets in history, not only in the tip

Deleting a secret in a later commit doesn't remove it. Scan the whole branch range (the `gitleaks` line above does). If a secret was committed and then removed, it is still exposed to anyone who can read the repository.

## 4. Secrets in logs, errors and responses

Look at added lines that log, print or return:

```sh
git diff -U0 "$BASE" "$HEAD" | grep -nEi '^\+.*(log|logger|print|console\.|fmt\.Print|warn|error)\b.*(token|secret|password|authorization|cookie|headers|env|config|request)'
```

Then read each hit. Common leaks: logging a whole request (headers carry tokens), logging a config or environment object, an error message that includes a connection string, an exception handler that returns `str(err)` to the client, a debug endpoint that dumps the environment.

## 5. Secrets in URLs

Tokens in query strings end up in proxy logs, browser history and referrer headers. Look for `?token=`, `?api_key=`, `?access_token=`, `?sig=` built from a secret, and redirects that copy them.

## 6. Secrets in build artifacts

- **Packages:** list what ships. `npm pack --dry-run`, `python -m build` then `tar -tzf dist/*.tar.gz`, `cargo package --list`.
- **Containers:** check `.dockerignore` covers `.env`, keys and `.git`. A secret passed as a build argument or copied in an early layer stays in the image history even if a later layer deletes it.
- **Client bundles:** variables with a public prefix are compiled into browser code. A server secret behind such a prefix is exposed to every visitor.
- **CI logs:** `set -x`, `env`, `printenv` or echoing a variable prints values. Masking only hides values registered as secrets, and only in their exact form.

## 7. Secrets in prompts, transcripts and agent records

A secret pasted into an agent prompt is stored in the session transcript on disk, may be sent to every tool the agent runs, and can be copied into ledgers, PR bodies, issue comments and evidence files.
- Check the diff, the PR body and the evidence files this run wrote for pasted values.
- If a secret appears in the conversation, stop, say so once without repeating it, and recommend rotation. Tell the user which transcript or file holds it; clearing history is their decision.
- Fixtures and tests use dummy values built at runtime, never real or real-looking keys.

## Verdicts
- A live-looking credential committed to a reachable branch: `confirmed`. Severity follows what the credential can do (`severity.md`); if that is unknown, `needs_validation` with "owner confirms the key's scope and whether it is active".
- A placeholder, a test value or a revoked key: `rejected`, with the reason.
- A logging path that could print a secret: `confirmed` only with a trace showing a secret reaches it; otherwise a hardening note.

## Fix order
1. Rotate the credential. Removing it from the code does not undo the exposure.
2. Remove it from the tip and move it to the secret store or environment, referenced by name.
3. Rewriting shared history is a T3 step: prepare it, and hand the exact command to the human.
4. Add the scanner to CI or a pre-commit hook so it can't recur.
