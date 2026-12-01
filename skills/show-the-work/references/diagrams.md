# Diagrams

Pick the diagram by the question the reader asked. One question per diagram.

| Question | Mermaid type |
|---|---|
| "What does it do, step by step?" (logic flow, decisions) | `flowchart TD` |
| "What talks to what when a request comes in?" | `sequenceDiagram` |
| "What are the parts and how do they connect?" (system overview) | `flowchart LR` with `subgraph` per deployable or service |
| "What states can it be in?" | `stateDiagram-v2` |

## Rules
- Name nodes the way the code names them, so the reader can search for them. Put the file in the label when it helps: `api["checkout API (api/checkout.ts)"]`.
- Label every edge with the call, event or data that crosses it.
- Mark what this change adds or alters with a `changed` class; draw removed paths dashed.
- At most 15 nodes. Split a bigger picture into an overview plus one zoomed diagram.
- External systems (payment provider, queue, identity provider) are their own nodes, outside any subgraph of yours.
- Quote labels that contain spaces, parentheses, slashes or colons. Don't use `end` as a node id.

## Logic flow

```mermaid
flowchart TD
  req["POST /orders"] --> auth{"signed in?"}
  auth -- no --> r401["401"]
  auth -- yes --> limit{"under rate limit?"}
  limit -- no --> r429["429 + Retry-After"]
  limit -- yes --> save["save order (orders/repo.ts)"]
  save --> queue[["order.created event"]]
  classDef changed fill:#fff3c4,stroke:#b8860b
  class limit,r429 changed
```

## Request across services

```mermaid
sequenceDiagram
  participant U as Browser
  participant A as acme API
  participant P as Payment provider
  U->>A: POST /checkout
  A->>P: create payment intent
  P-->>A: intent id
  A-->>U: 200 with client secret reference
  Note over A: new: idempotency key per cart
```

## System overview

```mermaid
flowchart LR
  subgraph web["web app"]
    ui["browser UI"]
  end
  subgraph api["acme API (staging)"]
    routes["routes/"] --> svc["services/"] --> db[("orders DB")]
  end
  ui -- "HTTPS JSON" --> routes
  svc -- "events" --> q[["queue"]]
  q --> worker["worker/"]
  classDef changed fill:#fff3c4,stroke:#b8860b
  class worker changed
```

## Check before sending
- Every node maps to a file, service or external system you saw in the facts.
- The changed class marks exactly what the diff changed.
- If `mmdc` (mermaid-cli) is installed, render once to catch syntax errors: `mmdc -i flow.mmd -o flow.svg`.
