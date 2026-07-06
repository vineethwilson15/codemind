# ADR-003: Atomic dual-write invariant (`_write_atomically`)

## Status

Accepted

## Context

With two independent stores (Neo4j and Qdrant, see
[ADR-001](ADR-001-dual-store-design.md)), every indexed file must be written
to both — a file recorded in the graph but missing its embedding (or vice
versa) makes that file invisible to one half of CodeMind's queries.

Neo4j and Qdrant are separate services with no shared transaction coordinator,
so there is no way to get true ACID semantics (e.g. two-phase commit) across
both without significant added infrastructure. The project needs a pragmatic
consistency guarantee instead of a theoretically perfect one.

## Decision

`RepoIndexer._write_atomically()` (`core/indexer/__init__.py`) writes each
file in a fixed order with a compensating action on failure:

1. Compute the embedding vector from file content (truncated to
   `EMBED_TRUNCATE_CHARS`).
2. Write the file node to Neo4j via `GraphClient.upsert_file` (`MERGE`,
   idempotent).
3. Upsert the vector into Qdrant, keyed by a deterministic ID
   (`sha256(path) % 2**63`, also idempotent).
4. **If step 3 fails**, compensate by deleting the Neo4j node just written
   (`GraphClient.delete_file`) so the graph doesn't retain a file with no
   corresponding vector.

This is a compensating-transaction pattern, not a two-phase commit: Neo4j is
committed before Qdrant is attempted, so there is a real (if narrow) window
where the two stores disagree. The compensation step narrows that window by
rolling back Neo4j on Qdrant failure.

`CONTRIBUTING.md` codifies this as an enforced rule: "Always write Neo4j
**and** Qdrant together" — scoped explicitly to this function — plus "All
Neo4j writes must use `MERGE`, not `CREATE`," which is what makes retries and
compensation safe to repeat.

## Consequences

**Positive:**
- Simple to reason about and implement — no distributed transaction
  coordinator needed.
- Idempotent writes on both sides (`MERGE` / deterministic-ID upsert) mean
  a failed-and-retried `index()` run converges to a consistent state.
- Per-file error isolation: `RepoIndexer.index()` catches exceptions per file
  and continues, tracking `indexed`/`skipped`/`errors` counts rather than
  aborting the whole run.

**Negative — known gap:** if the compensating Neo4j delete
(`self._graph.delete_file`) itself fails after a Qdrant write failure, the
code only logs
`"Compensation failed for %s — Neo4j may be inconsistent"` and re-raises the
original exception. There is no retry or alerting on that path, so a File
node can be left in Neo4j with no corresponding Qdrant vector, silently,
until the file is re-indexed. Anyone extending this invariant (e.g. adding a
third store, or moving to an async/queued indexer) should treat this
double-failure case as the primary risk to close, not the common
single-failure path.
