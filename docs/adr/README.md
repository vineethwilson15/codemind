# Architecture Decision Records

This directory records the significant architectural decisions made in
CodeMind, using the [MADR](https://adr.github.io/madr/) format (Status /
Context / Decision / Consequences).

| ADR | Title | Status |
|---|---|---|
| [ADR-001](ADR-001-dual-store-design.md) | Dual-store design (Neo4j + Qdrant) | Accepted |
| [ADR-002](ADR-002-local-first-llm.md) | Local-first LLM (Ollama / codellama) | Accepted |
| [ADR-003](ADR-003-atomic-dual-write.md) | Atomic dual-write invariant (`_write_atomically`) | Accepted |

## Adding a new ADR

1. Copy the format used by an existing ADR.
2. Number it sequentially (`ADR-00N-short-title.md`).
3. Add a row to the table above.
