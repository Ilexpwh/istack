# Interface checklist

Mark each item pass or not applicable for the chosen shape. A fail changes the sketch before any code.

## Shape
- [ ] **Small interface, deep module.** Callers see few functions and few parameters; the complexity lives behind them.
- [ ] **One owner per piece of state.** Each value is written by exactly one module; others read it through that module.
- [ ] **One way to do each task.** No two public paths that do the same thing.
- [ ] **No leaked implementation.** Transport, storage and framework types stay out of the public surface.
- [ ] **Dependencies point one way.** No cycles between modules; if two modules need each other, they are one module.

## Types
- [ ] **Illegal states are unrepresentable.** Variants are a tagged (discriminated) union, not a bag of optional fields.
- [ ] **Distinct IDs have distinct types.** An order ID can't be passed where a user ID is expected.
- [ ] **Input and output are separate types.** Server-set fields (ID, timestamps) appear only on the output.
- [ ] **Types derive from the schema that owns them.** No hand-written copy of a shape an API spec, database schema or protobuf already defines.
- [ ] **Every variant is handled.** Switches over a union are exhaustive and the compiler checks it.

## Boundaries
- [ ] **Parse at the edge.** Request bodies, CLI args, config, environment variables, third-party responses and database rows become typed values in one place.
- [ ] **Trust inside.** No re-validation between internal functions that share a type.
- [ ] **Pure core, thin shell.** Business rules are plain functions with no framework or I/O; the shell calls them.

## Behaviour
- [ ] **One error strategy.** The same failure always surfaces the same way (one error shape, one status mapping, or one result type).
- [ ] **Additive change.** Existing fields keep their names and types; new fields are optional. Anything observable is a promise someone depends on.
- [ ] **Lists are paginated** where they can grow without bound.
- [ ] **Side effects are idempotent.** A retried call with the same key produces one effect; the key comes from the caller's intent, not the attempt; the claim is atomic.
- [ ] **Three outcomes for remote calls.** Success, failure and unknown (timeout) are all handled; the intent is recorded before the call.

## Naming
- [ ] **Names come from the glossary.** One word per concept, the one the ledger's `GLOSSARY.md` or the domain uses.
- [ ] **Booleans read as questions** (`isActive`, `hasAccess`); functions are verbs; types are nouns.
