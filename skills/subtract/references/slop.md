# Slop catalogue

Patterns agents add that make a diff longer without making the code better. For each: how to spot it, what to do, and when to keep it. Only touch lines the branch added or changed.

## Comments that narrate
- **Spot:** a comment that restates the next line (`// increment the counter`, `# loop over users`), section banners in short functions, `// added for X`, `// new:` or `// updated` notes, docstrings that repeat the signature, a comment addressed to the reviewer or the user.
- **Do:** delete.
- **Keep:** a comment that says why (a workaround with a link, a constraint like "the API rejects batches over 100", a security reason), a license header, a doc comment on a public API that the project's style requires.

## Defensive code that hides errors
- **Spot:** `try`/`catch` or `except` around code that can't fail in that way; a catch that logs and continues, returns `null`, `[]` or a default; `except Exception: pass`; optional chaining or null checks on values the types or callers guarantee; `if (!x) return` on a required argument.
- **Do:** delete the wrapper and let the error reach the caller that can act on it. Collapse redundant checks.
- **Keep:** handling at a real boundary (user input, network, file system, process exit, a third-party call) when it does something useful: retries, maps to a user-facing error, or cleans up.

## Type escapes
- **Spot:** `as any`, `: any`, `as unknown as T`, `@ts-ignore`, `@ts-expect-error` without a reason, `# type: ignore`, `cast(Any, ...)`, `interface{}` where a concrete type exists.
- **Do:** use the real type from the library, the caller or a shared contract.
- **Keep:** a documented escape where the library's types are wrong, with a one-line reason.

## Dead code
- **Spot:** unused imports, variables, parameters and functions; commented-out code; unreachable branches; feature flags that are always on; `_unused` names; old and new versions side by side.
- **Find:** the compiler or linter's unused warnings; `rg -n '<name>'` returning only the definition.
- **Do:** delete.
- **Keep:** anything exported and used outside the diff, or loaded by name (reflection, routes, plugin registries). Check before deleting.

## One-use abstractions
- **Spot:** a wrapper that only forwards its arguments, a factory that builds one thing, an interface with one implementation and no test double, a config object with one field, a new file holding one small function used once.
- **Do:** inline it at the call site.
- **Keep:** a name that explains a non-obvious step, or a seam a test uses.

## Deep nesting
- **Spot:** more than three levels of `if`, loops inside conditionals inside callbacks, nested ternaries, `else` after `return`.
- **Do:** early returns and guard clauses; split a condition into a named boolean only if it is reused.
- **Keep:** a structure the surrounding code uses everywhere; consistency beats a local improvement.

## Duplicated helpers
- **Spot:** a new function that does what an existing utility already does (date formatting, retries, path joining, string casing, deep merge).
- **Find:** `rg -n '<distinctive line from the new helper>'` and a search for its purpose in shared utility folders.
- **Do:** call the existing helper and delete the new one.
- **Keep:** a copy when the existing one has different semantics the code relies on; note it.

## Other tells
- Logging added on every step of a happy path, or log lines that print whole objects.
- Default values for arguments every caller passes.
- Re-exports and barrel files added for one import.
- Variables named for their type (`dataObj`, `resultArray`) assigned and returned on the next line.
- Style that differs from the rest of the file (quotes, naming, error handling). Match the file.
