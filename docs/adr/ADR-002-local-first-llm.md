# ADR-002: Local-first LLM (Ollama / codellama)

## Status

Accepted

## Context

CodeMind needs an LLM for code-related chat/reasoning, plus an embedding model
for the vector store described in [ADR-001](ADR-001-dual-store-design.md).
Both could be provided by a hosted API (OpenAI, Anthropic, etc.) or run
locally.

Relying on a hosted API by default would mean:
- Every new contributor needs an API key and an account before they can run
  the project at all.
- Source code is sent to a third-party service unless the user actively
  opts out — a real concern for anyone indexing a private or proprietary
  repository.
- Running costs scale with usage, which is a poor fit for a free/open-source
  tool aimed at individual developers and small teams.

## Decision

Default to a fully local stack, configurable via `core/config.py`:

- `LLM_PROVIDER=ollama`, `OLLAMA_MODEL=codellama`,
  `OLLAMA_BASE_URL=http://localhost:11434` — chat/reasoning runs against a
  local Ollama server, no API key required out of the box.
- `EMBED_MODEL=all-MiniLM-L6-v2` — embeddings for the Qdrant vector store
  (ADR-001) run locally via `sentence-transformers`, marked in
  `requirements.txt` as `# free local embeddings`.

All of these are environment-variable overridable, so a user or a future
integration can point at a hosted provider instead — but the out-of-the-box
experience requires no external account, no API key, and no code leaving the
user's machine.

## Consequences

**Positive:**
- Zero-friction quick start: `docker-compose up -d` plus a local Ollama
  install is enough to run the full stack, no signup required.
- Private-by-default: code and embeddings never leave the user's machine
  unless they explicitly reconfigure the provider.
- No per-token cost, which matters for a tool that re-embeds/re-indexes an
  entire repository, potentially repeatedly.

**Negative:**
- Local LLM quality/speed depends on the user's hardware and the chosen
  Ollama model; results may be weaker than a large hosted model for complex
  reasoning tasks.
- Contributors and users still need to separately install and run Ollama
  (it isn't bundled in `docker-compose.yml` the way Neo4j/Qdrant are) — this
  is an extra manual setup step worth calling out in onboarding docs.
- Because the provider is swappable via env vars but only the local path is
  exercised by default, hosted-provider code paths risk bit-rotting if not
  covered by tests or used regularly.
