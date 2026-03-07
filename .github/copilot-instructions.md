# CodeMind – AI Coding Agent Instructions

## Project Overview
CodeMind is a Python-based codebase intelligence tool that indexes codebases into a knowledge graph and enables natural-language querying.

**Current state:** Phase 1 Step 1 is implemented — `core/indexer`, `core/graph`, `core/config`, and `cli` are live. `core/ast_parsers` and `core/chat` are empty stubs awaiting implementation.

## Architecture Pipeline
Data flows strictly in one direction:

```
Codebase + Git History
      ↓
core/ast_parsers/   — tree-sitter: parse source into AST nodes/symbols
      ↓
core/indexer/       — walk repo files, extract entities, write to stores
      ↓
core/graph/         — Neo4j: store code entities + relationships as a knowledge graph
      +
(vector embeddings) — Qdrant: semantic search over code/docs via sentence-transformers
      ↓
core/chat/          — LLM query engine (Ollama/OpenAI/Anthropic) over graph+vector
      ↓
cli/  or  api/      — CLI (Click + Rich) or FastAPI HTTP surface
```

## Tech Stack
| Concern | Library |
|---|---|
| CLI | `click` + `rich` |
| HTTP API | `fastapi` + `uvicorn` |
| AST parsing | `tree-sitter` |
| Graph DB | `neo4j` (bolt: `neo4j://localhost:7687`, user `neo4j`, pass `codemind123`) |
| Vector DB | `qdrant-client` (HTTP: `localhost:6333`) |
| LLM (local) | `ollama` (model: `codellama`) |
| Embeddings | `sentence-transformers` (free, local) |
| Git | `gitpython` |
| Config | `python-dotenv` + `.env` file (copy from `.env.example`) |
| Testing | `pytest` + `pytest-asyncio` |

## Developer Setup
```bash
# 1. Start Neo4j + Qdrant
docker-compose up -d

# 2. Install dependencies (Python 3.9+)
pip install -r requirements.txt

# 3. Install pre-commit hooks (runs ruff, secret detection on every commit)
pip install pre-commit && pre-commit install

# 4. Copy and edit env vars
cp .env.example .env

# 5. Index a repo
python -m cli index --repo /path/to/project

# 6. Chat
python -m cli chat
```

Run tests: `pytest tests/unit/` (unit, no Docker) · `pytest tests/integration/` (needs Docker)

## Module Conventions

### `core/config.py`
Single `Settings` class reading from env vars via `os.getenv`. Import the singleton: `from core.config import settings`.

### `core/graph/__init__.py` — `GraphClient`
Context-manager Neo4j wrapper. Call `setup_schema()` once per session before any writes. Key method: `upsert_file(file_data: dict)` — uses `MERGE` so re-index is idempotent.

### `core/indexer/__init__.py` — `RepoIndexer`
Main indexer. Calls `_setup()` then walks the repo with `_collect_files()`. Each file goes through `_write_atomically()` which embeds → upserts Neo4j → upserts Qdrant without a transaction, so errors are caught per-file in the stats loop. Key constants: `LANGUAGE_MAP`, `SKIP_DIRS`, `SKIP_EXTENSIONS`, `MAX_FILE_BYTES`. File paths stored with `/` separators (OS-independent).

### `core/ast_parsers/` *(stub — Phase 1 Step 2)*
One parser class per language implementing a shared interface. Uses `tree-sitter` grammars.

### `core/chat/` *(stub — Phase 1 Step 4)*
LLM prompt construction + response handling. Must query both Neo4j (structured) and Qdrant (semantic) and merge results before LLM call.

### `integrations/`
Each subdirectory wraps an external service:
- `git_providers/`: GitHub, GitLab, Bitbucket, Azure Repos
- `issue_trackers/`: Jira, Azure Boards, Linear, GitHub Issues
- `chat_platforms/`: Slack, Microsoft Teams

Follow the adapter pattern — one class per provider, common base class per category.

### `api/`
FastAPI app exposing the same capabilities as the CLI over HTTP.

### `cli/__init__.py` + `cli/__main__.py`
Click command group invoked via `python -m cli`. Use `rich.console.Console` for all output. Add new commands to the `cli` group in `cli/__init__.py`.

## Key Design Decisions
- **Dual-store query**: Every query hits Neo4j (graph traversal for relationships) _and_ Qdrant (vector similarity for semantic match); `core/chat/` merges results before sending to LLM.
- **LLM-agnostic**: `core/chat/` should abstract over Ollama/OpenAI/Anthropic — select via env var `LLM_PROVIDER`.
- **Local-first**: Default LLM is Ollama (`codellama`) with no API key required; cloud LLMs are opt-in.
- **Immutable indexing**: The indexer writes to both stores atomically per file — do not write graph without also writing vectors.

## Testing Layout
- `tests/unit/` — pure logic tests, no external services
- `tests/integration/` — requires Docker services (`docker-compose up -d`)

Always mock Neo4j and Qdrant clients in unit tests using `pytest` fixtures.
