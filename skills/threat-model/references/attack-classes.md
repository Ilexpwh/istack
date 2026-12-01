# Attack classes for a threat model

Use the classes that fit the feature's entry points. Each row gives the question to ask at the design stage and the kind of control that answers it. A cell in the matrix needs a named principal and a concrete result; a class with neither is left out.

## Ordinary classes

| Class | Ask | Typical control |
|---|---|---|
| Access control | Can a principal reach a resource they don't own by changing an id, a field in the body, or by using a bulk, export or admin path that checks less? | One authorization check per resource, at the handler, scoped by owner or tenant in the query itself |
| Authentication and sessions | Can someone act without signing in, keep acting after sign-out or a password change, or reuse a token meant for another audience? | Server-side session checks, token audience and expiry checks, revocation |
| Injection | Does input reach SQL, a shell, a template, a file path, a regex or HTML without the sink's own encoding? Data stored safely today may be used unsafely later. | Parameterised queries, argument arrays, encoding at the sink, allowlists |
| Files and URLs | Can input choose a path outside a folder, an archive entry that escapes, or a URL the server fetches (including after redirects)? | Path normalisation then containment check, archive entry checks, outbound URL allowlist |
| Secrets and crypto | Where do secrets live, who can read them, do they reach logs, URLs, the client or prompts? Are tokens random enough and compared safely? | Secret store referenced by name, short-lived credentials, vetted libraries |
| Business logic | Can steps be skipped, replayed or run twice at once? What happens with zero, negative or huge amounts? What is the posture when a dependency or flag is missing? | State machines with server-side checks, idempotency keys, fail-closed defaults |
| Abuse and leakage | Can search, export, preview, error messages or response timing reveal what a principal can't read? Can a webhook or callback URL make the server call internal hosts? | Same authorization on every read path, uniform errors, outbound URL checks |
| Resource exhaustion | Can one principal's input consume shared CPU, memory, queue slots, quota or money without a bound? | Per-principal limits, size caps, timeouts, budgets |
| Supply chain and CI | Does the feature add a dependency, a build step, a workflow or a release path that untrusted input can influence? | Pinned and locked inputs, least-privilege CI tokens, no untrusted code in privileged jobs |

## Agent authority

Use this section whenever an agent acts for a person: reads their data, calls tools, writes, spends or sends messages.

| Class | Ask | Typical control |
|---|---|---|
| Excessive agency | Which identity do the agent's tool calls run as? Can it do more than the person who asked could do through the normal product? | Tool handlers re-check the requesting person's permission on the named resource; credentials scoped to the task and short-lived |
| Approval binding | When a person approves an action, is the approval tied to the exact tool, full arguments, target, amount and expiry? Can a later model turn, a retry or a resumed session reuse it for something else? | Store a normalised copy of the approved action and compare it at execution; any change needs a new approval; one approval, one execution |
| Prompt injection from content | Which untrusted text reaches the model's context: web pages, emails, issues, documents, tool results, other users' records? What could the model do with its tools if that text told it to? | Deterministic checks between the model and each side effect; untrusted content can't widen tool access; side effects need the person's approval |
| Tool and MCP trust | Who runs each tool or MCP server? Are its descriptions, schemas or results treated as policy? Can two servers claim the same tool name? | Allowlist of servers and tools by authenticated identity; metadata guides the model but grants nothing; results treated as untrusted input |
| Memory and retrieval | Can one principal write into memory, an index or a shared cache that another principal's session later reads? | Tenant and permission filters in every retrieval query and cache key; provenance on stored memories |
| Unbounded loops and spend | Can one request make the agent repeat a paid or side-effecting action without a cap? | Per-request budgets, step limits, idempotency, a stop control |
| Output handling | Does model output reach HTML, Markdown with auto-loaded links, a shell, SQL or a file path? | The sink's normal encoding and validation, applied to model output like any other input |

Prompt injection on its own is not a threat to record. Record it when injected text can reach a capability, another principal's data or a side effect that the person did not ask for.
