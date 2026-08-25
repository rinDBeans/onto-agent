"""OntoAgent storage adapters and exception hierarchy."""
from __future__ import annotations

from onto_agent.storage.base import (
    BaseGraphStorage,
    DatabaseConnectionError,
    InvalidEntityError,
    InvalidRelationError,
    NodeNotFoundError,
    RelationAlreadyExistsError,
    RelationConstraintError,
    RelationNotFoundError,
    SchemaInitializationError,
    StorageError,
)
from onto_agent.storage.kuzu_store import KuzuGraphStorage, resolve_db_path

__all__ = [
    "BaseGraphStorage",
    "DatabaseConnectionError",
    "InvalidEntityError",
    "InvalidRelationError",
    "KuzuGraphStorage",
    "NodeNotFoundError",
    "RelationAlreadyExistsError",
    "RelationConstraintError",
    "RelationNotFoundError",
    "SchemaInitializationError",
    "StorageError",
    "resolve_db_path",
]
