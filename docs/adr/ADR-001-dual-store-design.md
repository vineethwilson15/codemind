# ADR-001: Dual-store design (Neo4j + Qdrant)

## Status

Accepted

## Context

CodeMind needs to answer two very different kinds of questions about an indexed
codebase:

1. **Structural questions** — "what calls this function?", "what does this
   module import?", "what depends on this class?" These are naturally graph
   traversals: nodes (`File`, `Function`, `Class`, `Module`) connected by
   relationships (`DEFINES`, `CALLS`, `IMPORTS`, `DEPENDS_ON`).
2. **Semantic questions** — "what code looks like this snippet?", "find files
   similar in intent to this one." These require nearest-neighbor search over
   embeddings, not graph traversal.

A single database is a poor fit for both. Relational/graph databases don't do
approximate nearest-neighbor vector search efficiently, and vector databases
don't model relationships or support multi-hop traversal queries.

## Decision

Use two purpose-built stores side by side:

- **Neo4j** holds the structural graph: `File`, `Function`, `Class`, `Module`
  nodes and `DEFINES`/`CALLS`/`IMPORTS`/`DEPENDS_ON` relationships
  (`core/graph/__init__.py`, `GraphClient`). All writes use `MERGE` rather than
  `CREATE` so re-indexing is idempotent — this is an enforced project rule
  (see `CONTRIBUTING.md`).
- **Qdrant** holds vector embeddings of file contents, generated locally via
  `sentence-transformers` (`all-MiniLM-L6-v2`), keyed by a deterministic ID
  derived from `sha256(path) % 2**63` so upserts are also idempotent
  (`core/indexer/__init__.py`, `_deterministic_id`).

The indexer (`RepoIndexer`) writes both stores per file it processes; see
[ADR-003](ADR-003-atomic-dual-write.md) for how consistency between the two is
maintained.

## Consequences

**Positive:**
- Each store is used for what it's best at — no forcing graph queries into a
  vector index or vector search into a graph engine.
- Both stores support idempotent writes (`MERGE` / deterministic-ID upsert),
  so re-indexing a repo is always safe to re-run.

**Negative:**
- Two stores means two things that must stay in sync, and two services to run
  locally (`docker-compose.yml` provisions both `neo4j` and `qdrant`
  containers) or in production.
- Queries that need both structural and semantic information (e.g. "find
  functions semantically similar to X, then show what calls them") require the
  application layer to join results from both stores — there's no single
  query language spanning both.
- Operational cost: schema/version upgrades, backups, and health checks are
  now needed for two databases instead of one.
