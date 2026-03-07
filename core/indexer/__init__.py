"""
Core indexer: walks a Git repository, extracts file metadata,
and writes File nodes to Neo4j + vector embeddings to Qdrant.

Atomic guarantee: both stores are updated per file, or neither is.
Re-indexing is fully idempotent (MERGE in Neo4j, upsert in Qdrant).
"""

import hashlib
import logging
import os
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from git import InvalidGitRepositoryError, Repo
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from sentence_transformers import SentenceTransformer

from core.config import settings
from core.graph import GraphClient

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Language detection
# ---------------------------------------------------------------------------

LANGUAGE_MAP: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".ts": "typescript",
    ".jsx": "javascript",
    ".tsx": "typescript",
    ".java": "java",
    ".go": "go",
    ".rs": "rust",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".c": "c",
    ".h": "c",
    ".cs": "csharp",
    ".rb": "ruby",
    ".php": "php",
    ".swift": "swift",
    ".kt": "kotlin",
    ".scala": "scala",
    ".md": "markdown",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".json": "json",
    ".toml": "toml",
    ".ini": "ini",
    ".cfg": "ini",
    ".sql": "sql",
    ".sh": "bash",
    ".bash": "bash",
    ".zsh": "bash",
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".scss": "css",
    ".xml": "xml",
    ".tf": "terraform",
    ".dockerfile": "docker",
}

# Directories that are always skipped during os.walk
SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".svn",
        ".hg",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        "env",
        ".env",
        "dist",
        "build",
        "target",
        ".idea",
        ".vscode",
        "vendor",
        "bin",
        "obj",
        ".pytest_cache",
        ".mypy_cache",
    }
)

# File extensions that are always skipped (binary / generated)
SKIP_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".pyc",
        ".pyo",
        ".class",
        ".so",
        ".dll",
        ".exe",
        ".bin",
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".bmp",
        ".ico",
        ".svg",
        ".woff",
        ".woff2",
        ".ttf",
        ".eot",
        ".zip",
        ".tar",
        ".gz",
        ".rar",
        ".7z",
        ".lock",
        ".sum",
    }
)

MAX_FILE_BYTES = 1 * 1024 * 1024  # 1 MB — skip very large generated files
EMBED_TRUNCATE_CHARS = 8_192  # truncate content before embedding


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _deterministic_id(path: str) -> int:
    """Return a stable 63-bit integer ID from a file path (for Qdrant)."""
    digest = hashlib.sha256(path.encode()).hexdigest()
    return int(digest, 16) % (2**63)


def detect_language(extension: str) -> str:
    """Map a file extension to a canonical language name."""
    return LANGUAGE_MAP.get(extension.lower(), "unknown")


# ---------------------------------------------------------------------------
# RepoIndexer
# ---------------------------------------------------------------------------


class RepoIndexer:
    """
    Indexes a Git repository into Neo4j (graph) and Qdrant (vectors).

    Example::

        indexer = RepoIndexer("/path/to/repo")
        stats = indexer.index()
        print(stats)  # {"indexed": 120, "skipped": 5, "errors": 0}
    """

    def __init__(
        self,
        repo_path: str,
        neo4j_uri: str = settings.NEO4J_URI,
        neo4j_user: str = settings.NEO4J_USER,
        neo4j_password: str = settings.NEO4J_PASSWORD,
        qdrant_host: str = settings.QDRANT_HOST,
        qdrant_port: int = settings.QDRANT_PORT,
        collection_name: str = settings.QDRANT_COLLECTION,
        embed_model: str = settings.EMBED_MODEL,
    ) -> None:
        self.repo_path = Path(repo_path).resolve()

        self._graph = GraphClient(neo4j_uri, neo4j_user, neo4j_password)
        self._qdrant = QdrantClient(host=qdrant_host, port=qdrant_port)
        self._collection = collection_name
        self._embed_model_name = embed_model

        # Lazily initialised in _setup()
        self._embedder: Optional[SentenceTransformer] = None
        self._embed_dim: Optional[int] = None
        self._repo: Optional[Repo] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def index(self) -> dict[str, int]:
        """
        Index the entire repository.

        Returns a stats dict with keys ``indexed``, ``skipped``, ``errors``.
        """
        logger.info("Starting index of %s", self.repo_path)

        stats: dict[str, int] = {"indexed": 0, "skipped": 0, "errors": 0}

        with self._graph:
            self._setup()
            for file_data in self._collect_files():
                try:
                    self._write_atomically(file_data)
                    stats["indexed"] += 1
                    logger.debug("Indexed %s", file_data["path"])
                except Exception as exc:  # noqa: BLE001
                    stats["errors"] += 1
                    logger.warning("Failed to index %s: %s", file_data.get("path"), exc)

        logger.info(
            "Index complete — indexed=%d  skipped=%d  errors=%d",
            stats["indexed"],
            stats["skipped"],
            stats["errors"],
        )
        return stats

    # ------------------------------------------------------------------
    # Setup
    # ------------------------------------------------------------------

    def _setup(self) -> None:
        """Set up stores and load the embedding model.

        The caller is responsible for opening the graph connection
        (e.g. via ``with self._graph:``) before calling this method.
        """
        self._graph.setup_schema()

        logger.info("Loading embedding model '%s'...", self._embed_model_name)
        self._embedder = SentenceTransformer(self._embed_model_name)
        self._embed_dim = self._embedder.get_sentence_embedding_dimension()

        self._ensure_qdrant_collection()

        try:
            self._repo = Repo(str(self.repo_path), search_parent_directories=False)
            logger.info("Git repo detected — will enrich with commit metadata")
        except InvalidGitRepositoryError:
            logger.warning("No git repo at %s — skipping commit metadata", self.repo_path)

    def _ensure_qdrant_collection(self) -> None:
        existing_names = {c.name for c in self._qdrant.get_collections().collections}
        if self._collection not in existing_names:
            self._qdrant.create_collection(
                collection_name=self._collection,
                vectors_config=VectorParams(
                    size=self._embed_dim,
                    distance=Distance.COSINE,
                ),
            )
            logger.info("Created Qdrant collection '%s'", self._collection)

    # ------------------------------------------------------------------
    # File collection
    # ------------------------------------------------------------------

    def _collect_files(self) -> Iterator[dict[str, Any]]:
        """Yield a metadata dict for every indexable file in the repo."""
        for root, dirs, files in os.walk(self.repo_path):
            # Prune traversal — modifying dirs[:] prevents os.walk from
            # descending into skipped directories.
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]

            for filename in sorted(files):
                abs_path = Path(root) / filename
                if self._should_skip(abs_path):
                    continue
                rel_path = abs_path.relative_to(self.repo_path)
                file_data = self._build_file_data(abs_path, rel_path)
                if file_data is not None:
                    yield file_data

    def _should_skip(self, path: Path) -> bool:
        """Return True if the file should not be indexed."""
        if path.suffix.lower() in SKIP_EXTENSIONS:
            return True
        # Skip Dockerfile (no extension) only if named exactly "Dockerfile"
        try:
            size = path.stat().st_size
        except OSError:
            return True
        return size > MAX_FILE_BYTES

    def _build_file_data(self, abs_path: Path, rel_path: Path) -> Optional[dict[str, Any]]:
        """Read a file and assemble its metadata dict."""
        try:
            stat = abs_path.stat()
            content = abs_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            logger.debug("Cannot read %s: %s", abs_path, exc)
            return None

        lines = len(content.splitlines())
        git_info = self._get_git_info(rel_path)

        # Normalise path separators so the graph is OS-independent
        normalised_path = str(rel_path).replace("\\", "/")

        return {
            "path": normalised_path,
            "name": abs_path.name,
            "extension": abs_path.suffix.lower(),
            "language": detect_language(abs_path.suffix),
            "size_bytes": stat.st_size,
            "lines": lines,
            "last_modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            # Git enrichment (empty strings when no git repo)
            "last_author": git_info.get("author", ""),
            "last_commit_hash": git_info.get("commit_hash", ""),
            "last_commit_message": git_info.get("commit_message", ""),
            # Raw content for embedding — stripped before graph write
            "_content": content,
        }

    def _get_git_info(self, rel_path: Path) -> dict[str, str]:
        """Return the most recent commit metadata for a file."""
        if self._repo is None:
            return {}
        try:
            commits = list(self._repo.iter_commits(paths=str(rel_path), max_count=1))
            if not commits:
                return {}
            commit = commits[0]
            return {
                "author": commit.author.name,
                "commit_hash": commit.hexsha[:8],
                "commit_message": commit.message.strip().splitlines()[0],
            }
        except Exception as exc:  # noqa: BLE001
            logger.debug("Git info unavailable for %s: %s", rel_path, exc)
            return {}

    # ------------------------------------------------------------------
    # Atomic dual-store write
    # ------------------------------------------------------------------

    def _write_atomically(self, file_data: dict[str, Any]) -> None:
        """
        Write one file to Neo4j and Qdrant.

        The ``_content`` key is extracted and used only for embedding —
        it is never persisted to the graph.
        Raises on any failure so the caller's stats loop captures it.
        """
        # Pop content so it isn't stored as a graph property
        content: str = file_data.pop("_content", "")

        # 1. Produce embedding (truncate to avoid hitting model limits)
        vector = self._embedder.encode(
            content[:EMBED_TRUNCATE_CHARS], show_progress_bar=False
        ).tolist()

        # 2. Write to Neo4j (MERGE — idempotent)
        self._graph.upsert_file(file_data)

        # 3. Write to Qdrant (upsert — idempotent via deterministic ID).
        # If Qdrant fails, compensate by removing the Neo4j node so both
        # stores stay in sync (dual-store invariant).
        try:
            self._qdrant.upsert(
                collection_name=self._collection,
                points=[
                    PointStruct(
                        id=_deterministic_id(file_data["path"]),
                        vector=vector,
                        payload={
                            "path": file_data["path"],
                            "name": file_data["name"],
                            "language": file_data["language"],
                            "last_author": file_data["last_author"],
                            "last_commit_message": file_data["last_commit_message"],
                        },
                    )
                ],
            )
        except Exception:
            # Roll back the Neo4j write to keep both stores consistent.
            try:
                self._graph.delete_file(file_data["path"])
            except Exception as rollback_exc:  # noqa: BLE001
                logger.error(
                    "Compensation failed for %s — Neo4j may be inconsistent: %s",
                    file_data["path"],
                    rollback_exc,
                )
            raise
