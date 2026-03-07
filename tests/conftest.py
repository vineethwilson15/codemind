"""
Shared pytest fixtures available to all tests.
Import automatically via pytest's conftest discovery.
"""
import pytest


# ── Markers ──────────────────────────────────────────────────────────────────


def pytest_configure(config: pytest.Config) -> None:
    """Register custom markers so --strict-markers doesn't reject them."""
    config.addinivalue_line("markers", "unit: fast unit tests with no external services")
    config.addinivalue_line(
        "markers",
        "integration: requires Docker services (docker-compose up -d)",
    )


# ── Common mock fixtures ──────────────────────────────────────────────────────


@pytest.fixture()
def mock_graph_client(mocker):  # type: ignore[no-untyped-def]
    """Return a MagicMock that mimics GraphClient."""
    return mocker.MagicMock()


@pytest.fixture()
def mock_qdrant_client(mocker):  # type: ignore[no-untyped-def]
    """Return a MagicMock that mimics QdrantClient."""
    client = mocker.MagicMock()
    client.get_collections.return_value.collections = []
    return client


@pytest.fixture()
def mock_embedder(mocker):  # type: ignore[no-untyped-def]
    """Return a MagicMock that mimics SentenceTransformer."""
    embedder = mocker.MagicMock()
    embedder.get_sentence_embedding_dimension.return_value = 384
    embedder.encode.return_value = mocker.MagicMock(tolist=lambda: [0.1] * 384)
    return embedder
