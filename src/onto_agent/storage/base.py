"""Abstract graph-storage interface and exception hierarchy.

Other tracks should program against :class:`BaseGraphStorage` rather than a
concrete adapter so the storage backend remains replaceable (Kùzu, Neo4j,
SQLite, ...).
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional


class StorageError(Exception):
    """Base class for all storage-layer errors."""


class DatabaseConnectionError(StorageError):
    """Raised when the underlying graph database cannot be opened/closed."""


class SchemaInitializationError(StorageError):
    """Raised when DDL schema initialisation fails."""


class InvalidEntityError(StorageError):
    """Raised when an entity class name or property bag is invalid."""


class InvalidRelationError(StorageError):
    """Raised when a relation type or its source/target types are invalid."""


class NodeNotFoundError(StorageError):
    """Raised when a requested node does not exist."""


class RelationNotFoundError(StorageError):
    """Raised when a requested relation does not exist."""


class RelationAlreadyExistsError(StorageError):
    """Raised when attempting to create a duplicate relation."""


class RelationConstraintError(StorageError):
    """Raised when an operation violates an ontology cardinality/cascade rule."""


class BaseGraphStorage(ABC):
    """Stable public interface implemented by all graph storage adapters.

    All methods are synchronous.  Kùzu's embedded Python API is synchronous
    and single-connection; asynchronous callers can wrap calls with
    ``asyncio.to_thread``.
    """

    def __init__(self, db_path: str) -> None:
        self.db_path = str(db_path)

    @abstractmethod
    def initialize_schema(self) -> None:
        """Create node/rel tables for every SPEC entity and relation."""

    @abstractmethod
    def create_node(self, class_name: str, properties: dict[str, Any]) -> str:
        """Create an entity node and return its generated ``node_id``.

        ``properties`` must match the SPEC fields for ``class_name``.  The
        ``id`` property may be omitted; it is generated as
        ``{class_prefix}_{uuid4}``.  If supplied, it must already carry the
        class prefix.
        """

    @abstractmethod
    def get_node(self, node_id: str) -> Optional[dict[str, Any]]:
        """Return a single node dict (with ``_label``) or ``None``."""

    @abstractmethod
    def update_node(self, node_id: str, properties: dict[str, Any]) -> dict[str, Any]:
        """Update mutable fields of an existing node and return the full node."""

    @abstractmethod
    def delete_node(self, node_id: str) -> None:
        """Delete a node, applying SPEC relation cascade semantics."""

    @abstractmethod
    def create_link(
        self,
        source_id: str,
        rel_type: str,
        target_id: str,
        properties: Optional[dict[str, Any]] = None,
    ) -> None:
        """Create a directed relation edge ``source -[:rel_type]-> target``."""

    @abstractmethod
    def get_links(
        self,
        source_id: Optional[str] = None,
        target_id: Optional[str] = None,
        rel_type: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Return relation edges matching the given filters."""

    def query_links(
        self,
        source_id: Optional[str] = None,
        target_id: Optional[str] = None,
        rel_type: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Alias for :meth:`get_links`."""
        return self.get_links(source_id=source_id, target_id=target_id, rel_type=rel_type)

    def initialize(self) -> None:
        """Alias for :meth:`initialize_schema` (compatibility naming)."""
        return self.initialize_schema()

    def create_relation(
        self,
        source_id: str,
        rel_type: str,
        target_id: str,
        properties: Optional[dict[str, Any]] = None,
    ) -> None:
        """Alias for :meth:`create_link` (compatibility naming)."""
        return self.create_link(source_id, rel_type, target_id, properties)

    def execute_cypher(
        self, cypher_query: str, params: Optional[dict[str, Any]] = None
    ) -> list[dict[str, Any]]:
        """Alias for :meth:`query_cypher` (compatibility naming)."""
        return self.query_cypher(cypher_query, params)

    @abstractmethod
    def query_cypher(
        self, cypher_query: str, params: Optional[dict[str, Any]] = None
    ) -> list[dict[str, Any]]:
        """Execute an openCypher query and return ``list[dict]`` records."""

    @abstractmethod
    def close(self) -> None:
        """Close the underlying database connection."""
