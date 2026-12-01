# secrets-stay-out

Secrets never go into prompts, commits, logs, ledgers or messages.

## Why
A password pasted into a prompt is stored in plain text in the session history and transcripts, and may be sent to every tool the agent runs.

## In practice
- The human signs in through the tool's own login (`gh auth login`, `aws login`, a password manager CLI), run as a `!` command or in their own terminal.
- Reference secrets by name (`$DB_PASSWORD`, a vault path), never by value.
- If a secret appears in the conversation, stop, say so, and recommend rotating it. Don't repeat it.
- Use dummy values in tests and fixtures.
