"""
Neo4j graph client for CodeMind.

Node labels  : File, Function, Class, Module
Relationship types: DEFINES, CALLS, IMPORTS, DEPENDS_ON
"""

import logging
from typing import Any, Optional

from neo4j import Driver, GraphDatabase

logger = logging.getLogger(__name__)


class GraphClient:
    """
    Thin Neo4j wrapper.

    Usage (context manager):
        with GraphClient(uri, user, password) as g:
            g.upsert_file(data)

    Usage (manual):
        g = GraphClient(uri, user, password)
        g.connect()
        g.upsert_file(data)
        g.close()
    """

    def __init__(self, uri: str, user: str, password: str) -> None:
        self._uri = uri
        self._user = user
        self._password = password
        self._driver: Optional[Driver] = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def connect(self) -> None:
        """Open the driver and verify connectivity."""
        self._driver = GraphDatabase.driver(self._uri, auth=(self._user, self._password))
        self._driver.verify_connectivity()
        logger.info("Connected to Neo4j at %s", self._uri)

    def close(self) -> None:
        """Close the driver."""
        if self._driver:
            self._driver.close()
            self._driver = None

    def __enter__(self) -> "GraphClient":
        self.connect()
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------

    def setup_schema(self) -> None:
        """
        Create uniqueness constraints and indexes.
        Safe to call repeatedly — uses IF NOT EXISTS.
        """
        constraints = [
            "CREATE CONSTRAINT file_path IF NOT EXISTS FOR (f:File) REQUIRE f.path IS UNIQUE",
            "CREATE CONSTRAINT function_id IF NOT EXISTS FOR (fn:Function) REQUIRE fn.id IS UNIQUE",
            "CREATE CONSTRAINT class_id IF NOT EXISTS FOR (c:Class) REQUIRE c.id IS UNIQUE",
        ]
        with self._driver.session() as session:
            for cypher in constraints:
                session.run(cypher)
        logger.debug("Neo4j schema setup complete")

    # ------------------------------------------------------------------
    # File nodes
    # ------------------------------------------------------------------

    def delete_file(self, path: str) -> None:
        """Remove a File node and all its relationships (compensation on write failure)."""
        with self._driver.session() as session:
            session.run("MATCH (f:File {path: $path}) DETACH DELETE f", path=path)
        logger.debug("Deleted File node for %s", path)

    def upsert_file(self, file_data: dict[str, Any]) -> None:
        """
        MERGE a File node so re-indexing is idempotent.

        Expected keys in file_data:
            path, name, extension, language, size_bytes, lines,
            last_modified, last_author, last_commit_hash, last_commit_message
        """
        cypher = """
        MERGE (f:File {path: $path})
        SET
            f.name                = $name,
            f.extension           = $extension,
            f.language            = $language,
            f.size_bytes          = $size_bytes,
            f.lines               = $lines,
            f.last_modified       = $last_modified,
            f.last_author         = $last_author,
            f.last_commit_hash    = $last_commit_hash,
            f.last_commit_message = $last_commit_message,
            f.indexed_at          = timestamp()
        RETURN f
        """
        with self._driver.session() as session:
            session.run(cypher, **file_data)

    # ------------------------------------------------------------------
    # Stats / queries
    # ------------------------------------------------------------------

    def get_file_count(self) -> int:
        """Return the total number of indexed File nodes."""
        with self._driver.session() as session:
            result = session.run("MATCH (f:File) RETURN count(f) AS n")
            return result.single()["n"]

    def get_files_by_language(self, language: str) -> list[dict[str, Any]]:
        """Return all File nodes for a given language."""
        with self._driver.session() as session:
            result = session.run(
                "MATCH (f:File {language: $lang}) RETURN f ORDER BY f.path",
                lang=language,
            )
            return [dict(record["f"]) for record in result]
