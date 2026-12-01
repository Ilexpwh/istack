# Severity

Only `confirmed` findings get a severity. A `needs_validation` lead has none; it is a question, not a weak finding.

## Anchors

| Severity | The demonstrated result |
|---|---|
| critical | An unauthenticated actor gets code execution, read or write access to a whole data store, or takeover of any account they choose. |
| high | An explicit security control is fully defeated for an action with real consequences: authentication bypass, reading or writing another tenant's data, script that runs in other users' sessions, code execution by a signed-in user, an unauthenticated stop of a shared service. |
| medium | A real boundary violation with a limited blast radius: uncommon preconditions, a narrow set of records, or an effect that needs the victim to act. |
| low | Disclosure of non-secret internals (versions, internal paths, stack traces without data), or an effect that needs sustained effort for little gain. |
| informational | Confirmed but minimal on its own; worth recording because a larger finding may need it. |

## Rules
1. **Cap at what you showed.** If the reproduction reads one dummy record, the impact is one record unless the trace proves the same path reads any record. Don't extrapolate to "full database" without a trace.
2. **High or medium?** Ask whether the result fully defeats an explicit control for an action that matters, or only weakens it. Fully defeats is high; weakens is medium.
3. **No concrete damage, lower severity.** If you can't say who loses what, the severity is lower than it feels.
4. **Preconditions lower likelihood, not impact.** An attacker who must already be an admin, or must already hold the victim's session, rarely crosses a new boundary. Check what they could do without the bug.
5. **A missing layer is hardening.** No rate limit, no security header, a non-constant-time compare on a value that isn't secret, a broad but unused permission: hardening notes unless a reachable path turns them into a boundary violation.
6. **Self-impact is not a finding.** A user breaking their own data with their own authority crosses no boundary.
7. **Deployment facts you can't see don't raise severity.** If the result depends on a proxy, gateway or identity setting outside the repo, the finding is `needs_validation` until someone who can see that setting confirms it.

## Downgrade examples
- SQL built from a string, but the only caller passes a server-side enum: rejected, with a hardening note to parameterise.
- An open redirect on a page that needs a signed-in session and only redirects within the same site: low or rejected, depending on the path.
- A secret printed to a debug log that is off by default and only enabled locally: low, plus a hardening note; high if the default config ships with debug on.

## Upgrade examples
- An authorization check that compares the wrong field, so any signed-in user can update any order by changing an id: high (control fully defeated, real consequence).
- A webhook handler that skips signature verification when the signature header is missing, and the handler issues refunds: high (any caller defeats the signature check, and money moves). It is not critical: there is no code execution, full data access or account takeover.
