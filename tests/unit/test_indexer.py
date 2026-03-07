"""
Unit tests for core/indexer.

All Neo4j and Qdrant clients are mocked — no Docker services required.
Run with:  pytest tests/unit/test_indexer.py -v
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from core.indexer import RepoIndexer, _deterministic_id, detect_language

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_indexer(tmp_path: Path) -> RepoIndexer:
    """Create a RepoIndexer pointing at a temp directory."""
    return RepoIndexer(
        repo_path=str(tmp_path),
        neo4j_uri="bolt://mock:7687",
        neo4j_user="neo4j",
        neo4j_password="test",
        qdrant_host="mock",
        qdrant_port=6333,
        collection_name="test_collection",
        embed_model="all-MiniLM-L6-v2",
    )


# ---------------------------------------------------------------------------
# detect_language
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "ext, expected",
    [
        (".py", "python"),
        (".ts", "typescript"),
        (".js", "javascript"),
        (".java", "java"),
        (".go", "go"),
        (".rs", "rust"),
        (".md", "markdown"),
        (".yaml", "yaml"),
        (".yml", "yaml"),
        (".css", "css"),
        (".xyz", "unknown"),
        ("", "unknown"),
    ],
)
def test_detect_language(ext: str, expected: str) -> None:
    assert detect_language(ext) == expected


# ---------------------------------------------------------------------------
# _deterministic_id
# ---------------------------------------------------------------------------


def test_deterministic_id_is_stable() -> None:
    """Same path must always produce the same ID."""
    path = "src/main.py"
    assert _deterministic_id(path) == _deterministic_id(path)


def test_deterministic_id_differs_for_different_paths() -> None:
    assert _deterministic_id("a/b.py") != _deterministic_id("a/c.py")


def test_deterministic_id_positive_63bit() -> None:
    result = _deterministic_id("some/path.py")
    assert 0 <= result < 2**63


# ---------------------------------------------------------------------------
# _should_skip
# ---------------------------------------------------------------------------


def test_should_skip_binary_extension(tmp_path: Path) -> None:
    f = tmp_path / "image.png"
    f.write_bytes(b"\x00\x01\x02")
    indexer = make_indexer(tmp_path)
    assert indexer._should_skip(f) is True


def test_should_skip_large_file(tmp_path: Path) -> None:
    from core.indexer import MAX_FILE_BYTES

    f = tmp_path / "huge.py"
    f.write_bytes(b"x" * (MAX_FILE_BYTES + 1))
    indexer = make_indexer(tmp_path)
    assert indexer._should_skip(f) is True


def test_should_not_skip_normal_py_file(tmp_path: Path) -> None:
    f = tmp_path / "main.py"
    f.write_text("print('hello')")
    indexer = make_indexer(tmp_path)
    assert indexer._should_skip(f) is False


# ---------------------------------------------------------------------------
# _build_file_data
# ---------------------------------------------------------------------------


def test_build_file_data_basic(tmp_path: Path) -> None:
    f = tmp_path / "module.py"
    f.write_text("def foo():\n    pass\n")
    indexer = make_indexer(tmp_path)
    indexer._repo = None  # no git

    data = indexer._build_file_data(f, f.relative_to(tmp_path))

    assert data is not None
    assert data["path"] == "module.py"
    assert data["language"] == "python"
    assert data["lines"] == 2  # "def foo():\n    pass\n" → 2 lines via splitlines()
    assert data["last_author"] == ""
    assert "_content" in data
    assert "def foo" in data["_content"]


def test_build_file_data_normalises_path_separators(tmp_path: Path) -> None:
    subdir = tmp_path / "pkg" / "sub"
    subdir.mkdir(parents=True)
    f = subdir / "file.py"
    f.write_text("x = 1")
    indexer = make_indexer(tmp_path)
    indexer._repo = None

    data = indexer._build_file_data(f, f.relative_to(tmp_path))

    assert "\\" not in data["path"]
    assert data["path"] == "pkg/sub/file.py"


def test_build_file_data_returns_none_on_unreadable(tmp_path: Path) -> None:
    f = tmp_path / "ghost.py"
    # File does not exist → should return None, not raise
    indexer = make_indexer(tmp_path)
    indexer._repo = None
    result = indexer._build_file_data(f, f.relative_to(tmp_path))
    assert result is None


# ---------------------------------------------------------------------------
# _write_atomically
# ---------------------------------------------------------------------------


def test_write_atomically_calls_both_stores(tmp_path: Path) -> None:
    """Verify both graph.upsert_file and qdrant.upsert are called."""
    indexer = make_indexer(tmp_path)

    mock_graph = MagicMock()
    mock_qdrant = MagicMock()
    mock_embedder = MagicMock()
    mock_embedder.encode.return_value = MagicMock(tolist=lambda: [0.1] * 384)

    indexer._graph = mock_graph
    indexer._qdrant = mock_qdrant
    indexer._embedder = mock_embedder
    indexer._collection = "test_collection"

    file_data = {
        "path": "src/app.py",
        "name": "app.py",
        "extension": ".py",
        "language": "python",
        "size_bytes": 100,
        "lines": 10,
        "last_modified": "2026-01-01T00:00:00",
        "last_author": "alice",
        "last_commit_hash": "abc12345",
        "last_commit_message": "initial commit",
        "_content": "print('hello')",
    }

    indexer._write_atomically(file_data)

    mock_graph.upsert_file.assert_called_once()
    mock_qdrant.upsert.assert_called_once_with(
        collection_name="test_collection",
        points=mock_qdrant.upsert.call_args.kwargs["points"],
    )
    # _content must be stripped before graph write
    call_kwargs = mock_graph.upsert_file.call_args[0][0]
    assert "_content" not in call_kwargs


def test_write_atomically_strips_content_from_graph(tmp_path: Path) -> None:
    indexer = make_indexer(tmp_path)
    mock_graph = MagicMock()
    mock_qdrant = MagicMock()
    mock_embedder = MagicMock()
    mock_embedder.encode.return_value = MagicMock(tolist=lambda: [0.0] * 384)
    indexer._graph = mock_graph
    indexer._qdrant = mock_qdrant
    indexer._embedder = mock_embedder
    indexer._collection = "c"

    data = {
        "path": "x.py",
        "name": "x.py",
        "extension": ".py",
        "language": "python",
        "size_bytes": 5,
        "lines": 1,
        "last_modified": "2026-01-01T00:00:00",
        "last_author": "",
        "last_commit_hash": "",
        "last_commit_message": "",
        "_content": "x = 1",
    }
    indexer._write_atomically(data)
    passed = mock_graph.upsert_file.call_args[0][0]
    assert "_content" not in passed


def test_write_atomically_compensates_on_qdrant_failure(tmp_path: Path) -> None:
    """If Qdrant upsert raises, the Neo4j node must be deleted to keep stores in sync."""
    indexer = make_indexer(tmp_path)
    mock_graph = MagicMock()
    mock_qdrant = MagicMock()
    mock_embedder = MagicMock()
    mock_embedder.encode.return_value = MagicMock(tolist=lambda: [0.0] * 384)
    mock_qdrant.upsert.side_effect = RuntimeError("qdrant down")
    indexer._graph = mock_graph
    indexer._qdrant = mock_qdrant
    indexer._embedder = mock_embedder
    indexer._collection = "c"

    data = {
        "path": "x.py",
        "name": "x.py",
        "extension": ".py",
        "language": "python",
        "size_bytes": 5,
        "lines": 1,
        "last_modified": "2026-01-01T00:00:00",
        "last_author": "",
        "last_commit_hash": "",
        "last_commit_message": "",
        "_content": "x = 1",
    }
    with pytest.raises(RuntimeError, match="qdrant down"):
        indexer._write_atomically(data)

    # Neo4j write must be compensated to restore dual-store consistency
    mock_graph.upsert_file.assert_called_once()
    mock_graph.delete_file.assert_called_once_with("x.py")


def test_write_atomically_raises_original_exc_when_rollback_also_fails(tmp_path: Path) -> None:
    """Original Qdrant exception must propagate even if the Neo4j rollback also fails."""
    indexer = make_indexer(tmp_path)
    mock_graph = MagicMock()
    mock_qdrant = MagicMock()
    mock_embedder = MagicMock()
    mock_embedder.encode.return_value = MagicMock(tolist=lambda: [0.0] * 384)
    mock_qdrant.upsert.side_effect = RuntimeError("qdrant down")
    mock_graph.delete_file.side_effect = RuntimeError("neo4j also down")
    indexer._graph = mock_graph
    indexer._qdrant = mock_qdrant
    indexer._embedder = mock_embedder
    indexer._collection = "c"

    data = {
        "path": "x.py",
        "name": "x.py",
        "extension": ".py",
        "language": "python",
        "size_bytes": 5,
        "lines": 1,
        "last_modified": "2026-01-01T00:00:00",
        "last_author": "",
        "last_commit_hash": "",
        "last_commit_message": "",
        "_content": "x = 1",
    }
    # Original Qdrant error must still be raised, not swallowed by rollback failure
    with pytest.raises(RuntimeError, match="qdrant down"):
        indexer._write_atomically(data)


# ---------------------------------------------------------------------------
# index() — integration stub (all external calls mocked)
# ---------------------------------------------------------------------------


@patch("core.indexer.SentenceTransformer")
@patch("core.indexer.QdrantClient")
@patch("core.indexer.GraphClient")
def test_index_returns_stats_dict(
    mock_graph: MagicMock,
    mock_qdrant: MagicMock,
    mock_transformer: MagicMock,
    tmp_path: Path,
) -> None:
    # Write a small Python file to the temp repo
    (tmp_path / "hello.py").write_text("print('hi')\n")

    # Wire up mocks
    mock_graph_instance = mock_graph.return_value
    mock_qdrant_instance = mock_qdrant.return_value
    mock_qdrant_instance.get_collections.return_value.collections = []
    mock_embedder = mock_transformer.return_value
    mock_embedder.get_sentence_embedding_dimension.return_value = 384
    mock_embedder.encode.return_value = MagicMock(tolist=lambda: [0.1] * 384)

    indexer = RepoIndexer(
        repo_path=str(tmp_path),
        embed_model="all-MiniLM-L6-v2",
    )

    stats = indexer.index()

    assert stats["indexed"] >= 1
    assert stats["errors"] == 0
    mock_graph_instance.upsert_file.assert_called()
    mock_qdrant_instance.upsert.assert_called()
