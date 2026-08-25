"""Kùzu-backed implementation of :class:`BaseGraphStorage`.

Database directory: ``.onto_data/kuzu.db`` (resolved from the project root,
or taken from ``db_path`` / ``ONTO_AGENT_DB_PATH``).

The adapter creates one ``NODE TABLE`` per SPEC entity class and one typed
``REL TABLE`` (or ``REL TABLE GROUP`` for the star predicates ``GOVERNED_BY``
and ``CRITIQUED_BY``) per SPEC relation predicate.  Primary keys use the
canonical ``{class_prefix}_{uuid4}`` string form, while Pydantic model ids
remain ``UUID`` typed.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Optional
from uuid import UUID, uuid4

import kuzu

from onto_agent.models.entities import ENTITY_CLASSES, get_entity_class
from onto_agent.storage.base import (
    BaseGraphStorage,
    DatabaseConnectionError,
    InvalidEntityError,
    InvalidRelationError,
    NodeNotFoundError,
    RelationAlreadyExistsError,
    RelationConstraintError,
    SchemaInitializationError,
    StorageError,
)
from onto_agent.storage.schema import (
    JSON_FIELDS,
    NODE_SCHEMA,
    RELATION_SCHEMA,
    class_prefix,
    relation_source_classes,
)

DEFAULT_DB_RELATIVE_PATH = Path(".onto_data") / "kuzu.db"


def _find_project_root(start: Optional[Path] = None) -> Path:
    """Return the nearest ancestor directory that contains ``SPEC.md``."""
    current = (start or Path.cwd()).resolve()
    for parent in (current, *current.parents):
        if (parent / "SPEC.md").is_file():
            return parent
    return current


def resolve_db_path(db_path: Optional[str | os.PathLike[str]] = None) -> str:
    """Resolve the Kùzu database directory.

    Priority: explicit ``db_path`` > ``ONTO_AGENT_DB_PATH`` environment
    variable > ``<project-root>/.onto_data/kuzu.db`` > ``cwd/.onto_data/kuzu.db``.
    """
    if db_path is not None:
        return str(db_path)
    env_path = os.environ.get("ONTO_AGENT_DB_PATH")
    if env_path:
        return env_path
    return str(_find_project_root() / DEFAULT_DB_RELATIVE_PATH)


class KuzuGraphStorage(BaseGraphStorage):
    """Embedded Kùzu graph storage adapter."""

    def __init__(
        self,
        db_path: Optional[str | os.PathLike[str]] = None,
        read_only: bool = False,
    ) -> None:
        resolved = resolve_db_path(db_path)
        super().__init__(str(resolved))
        self.read_only = read_only
        try:
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
            self._db = kuzu.Database(self.db_path, read_only=read_only)
            self._conn = kuzu.Connection(self._db)
        except Exception as exc:  # noqa: BLE001 - normalise all backend errors
            raise DatabaseConnectionError(
                f"Failed to open Kùzu database at {self.db_path!r}: {exc}"
            ) from exc
        self._schema_initialized = False

    # ------------------------------------------------------------------
    # Public BaseGraphStorage interface
    # ------------------------------------------------------------------

    def initialize_schema(self) -> None:
        """Create missing node/rel tables idempotently."""
        try:
            self._create_node_tables()
            self._create_rel_tables()
            self._schema_initialized = True
        except Exception as exc:  # noqa: BLE001
            if isinstance(exc, SchemaInitializationError):
                raise
            raise SchemaInitializationError(f"Failed to initialize graph schema: {exc}") from exc

    def create_node(self, class_name: str, properties: dict[str, Any]) -> str:
        """Create an entity node and return its prefixed ``node_id``.

        ``properties`` must conform to the matching SPEC entity class.  The
        ``id`` key may be omitted (it is generated as ``{class_prefix}_{uuid4}``)
        or supplied as a bare UUID / prefixed id string.
        """
        self._ensure_initialized()
        try:
            entity_class = get_entity_class(class_name)
        except KeyError as exc:
            raise InvalidEntityError(str(exc)) from exc

        props = dict(properties)
        node_id, uuid_obj = self._resolve_node_id(class_name, props.pop("id", None))
        try:
            model = entity_class.model_validate({**props, "id": uuid_obj})
        except Exception as exc:  # noqa: BLE001 - pydantic ValidationError
            raise InvalidEntityError(
                f"Invalid properties for {class_name}: {exc}"
            ) from exc

        data = self._serialize_model(model, node_id)
        query = self._build_create_node_query(class_name, data)
        try:
            self._conn.execute(query)
        except Exception as exc:  # noqa: BLE001
            raise StorageError(f"Failed to create node {class_name}: {exc}") from exc
        return node_id

    def get_node(self, node_id: str) -> Optional[dict[str, Any]]:
        """Return a node dict (with ``_label``) or ``None`` if not found."""
        self._ensure_initialized()
        try:
            result = self._conn.execute("MATCH (n) WHERE n.id = $id RETURN n", {"id": str(node_id)})
        except Exception as exc:  # noqa: BLE001
            raise StorageError(f"Failed to read node {node_id!r}: {exc}") from exc
        rows = self._result_to_rows(result)
        if not rows:
            return None
        raw_node = rows[0].get("n")
        if not isinstance(raw_node, dict):
            return None
        return self._format_node(raw_node)

    def update_node(self, node_id: str, properties: dict[str, Any]) -> dict[str, Any]:
        """Update fields of an existing node and return the full node."""
        self._ensure_initialized()
        existing = self.get_node(node_id)
        if existing is None:
            raise NodeNotFoundError(f"Node {node_id!r} does not exist")
        if not properties:
            return existing

        label = existing["_label"]
        if "id" in properties and properties["id"] != existing["id"]:
            raise InvalidEntityError("Changing the id of an existing node is not allowed")

        entity_class = get_entity_class(label)
        prefix = class_prefix(label)
        id_str = existing["id"]
        uuid_obj = self._parse_node_id_to_uuid(id_str, prefix)

        merged = {k: v for k, v in existing.items() if k not in ("_label", "id")}
        merged.update(properties)

        try:
            model = entity_class.model_validate({**merged, "id": uuid_obj})
        except Exception as exc:  # noqa: BLE001
            raise InvalidEntityError(f"Invalid update for {label}: {exc}") from exc

        data = self._serialize_model(model, id_str)
        # id is immutable
        data.pop("id", None)
        set_query = self._build_update_node_query(label, id_str, data)
        try:
            result = self._conn.execute(set_query)
        except Exception as exc:  # noqa: BLE001
            raise StorageError(f"Failed to update node {node_id!r}: {exc}") from exc
        rows = self._result_to_rows(result)
        if rows:
            raw_node = rows[0].get("n")
            if isinstance(raw_node, dict):
                return self._format_node(raw_node)
        return self.get_node(node_id)

    def delete_node(self, node_id: str) -> None:
        """Delete a node, applying SPEC cascade semantics on outgoing edges."""
        self._ensure_initialized()
        node = self.get_node(node_id)
        if node is None:
            raise NodeNotFoundError(f"Node {node_id!r} does not exist")

        label = node["_label"]
        self._cascade_outgoing_relations(label, node_id)

        try:
            self._conn.execute(
                f"MATCH (n:{self._quote(label)} {{`id`: {self._literal(str(node_id), 'STRING')}}}) "
                "DETACH DELETE n"
            )
        except Exception as exc:  # noqa: BLE001
            raise StorageError(f"Failed to delete node {node_id!r}: {exc}") from exc

    def create_link(
        self,
        source_id: str,
        rel_type: str,
        target_id: str,
        properties: Optional[dict[str, Any]] = None,
    ) -> None:
        """Create ``source -[:rel_type]-> target`` after validating types."""
        self._ensure_initialized()
        if properties:
            raise InvalidRelationError(
                f"Relation {rel_type} does not define edge properties in SPEC; "
                "got properties={properties!r}"
            )
        if rel_type not in RELATION_SCHEMA:
            raise InvalidRelationError(f"Unknown relation type: {rel_type!r}")

        source = self.get_node(source_id)
        target = self.get_node(target_id)
        if source is None:
            raise NodeNotFoundError(f"Source node {source_id!r} does not exist")
        if target is None:
            raise NodeNotFoundError(f"Target node {target_id!r} does not exist")

        source_label = source["_label"]
        target_label = target["_label"]
        allowed_sources = relation_source_classes(rel_type)
        expected_target = RELATION_SCHEMA[rel_type]["target"]

        if source_label not in allowed_sources:
            raise InvalidRelationError(
                f"Relation {rel_type} cannot start from {source_label}; "
                f"allowed source types: {list(allowed_sources)}"
            )
        if target_label != expected_target:
            raise InvalidRelationError(
                f"Relation {rel_type} must target {expected_target}; got {target_label}"
            )

        if self._link_exists(source_id, target_id, rel_type):
            raise RelationAlreadyExistsError(
                f"Relation {rel_type} from {source_id!r} to {target_id!r} already exists"
            )

        query = (
            f"MATCH (a:{self._quote(source_label)} {{`id`: {self._literal(str(source_id), 'STRING')}}}),"
            f"(b:{self._quote(target_label)} {{`id`: {self._literal(str(target_id), 'STRING')}}}) "
            f"CREATE (a)-[:{rel_type}]->(b)"
        )
        try:
            self._conn.execute(query)
        except Exception as exc:  # noqa: BLE001
            raise StorageError(
                f"Failed to create relation {rel_type} ({source_id} -> {target_id}): {exc}"
            ) from exc

    def get_links(
        self,
        source_id: Optional[str] = None,
        target_id: Optional[str] = None,
        rel_type: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Return relation edges matching the given filters."""
        self._ensure_initialized()
        rel_pattern = f":{rel_type}" if rel_type else ""
        clauses = []
        if source_id is not None:
            clauses.append("a.id = " + self._literal(str(source_id), "STRING"))
        if target_id is not None:
            clauses.append("b.id = " + self._literal(str(target_id), "STRING"))
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        query = (
            f"MATCH (a)-[r{rel_pattern}]->(b){where} "
            "RETURN r, a.id AS source_id, b.id AS target_id"
        )
        try:
            result = self._conn.execute(query)
        except Exception as exc:  # noqa: BLE001
            raise StorageError(f"Failed to query links: {exc}") from exc
        rows = self._result_to_rows(result)
        links: list[dict[str, Any]] = []
        for row in rows:
            rel = row.get("r") if isinstance(row.get("r"), dict) else {}
            links.append(
                {
                    "rel_type": rel.get("_label", rel_type),
                    "source_id": row.get("source_id"),
                    "target_id": row.get("target_id"),
                }
            )
        return links

    def query_cypher(
        self, cypher_query: str, params: Optional[dict[str, Any]] = None
    ) -> list[dict[str, Any]]:
        """Execute an openCypher query and return records as ``list[dict]``."""
        self._ensure_initialized()
        try:
            result = self._conn.execute(cypher_query, params or {})
        except Exception as exc:  # noqa: BLE001
            raise StorageError(f"Cypher query failed: {exc}") from exc
        return self._result_to_rows(result)

    def close(self) -> None:
        """Close the Kùzu connection and database."""
        try:
            if getattr(self, "_conn", None) is not None:
                self._conn.close()
                self._conn = None
            if getattr(self, "_db", None) is not None:
                self._db.close()
                self._db = None
        except Exception as exc:  # noqa: BLE001
            raise DatabaseConnectionError(f"Failed to close Kùzu database: {exc}") from exc

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _ensure_initialized(self) -> None:
        if not self._schema_initialized:
            self.initialize_schema()

    def _table_names(self) -> set[str]:
        result = self._conn.execute("CALL show_tables() RETURN name")
        names = set()
        while result.has_next():
            row = result.get_next()
            if row:
                names.add(str(row[0]))
        return names

    def _create_node_tables(self) -> None:
        existing = self._table_names()
        for class_name, columns in NODE_SCHEMA.items():
            if class_name in existing:
                continue
            col_defs = ", ".join(
                f"{self._quote(col)} {ktype}" for col, ktype in columns.items()
            )
            query = (
                f"CREATE NODE TABLE {self._quote(class_name)} "
                f"({col_defs}, PRIMARY KEY ({self._quote('id')}))"
            )
            self._conn.execute(query)

    def _create_rel_tables(self) -> None:
        existing = self._table_names()
        for rel_type, spec in RELATION_SCHEMA.items():
            if rel_type in existing:
                continue
            target = spec["target"]
            sources = relation_source_classes(rel_type)
            if len(sources) == 1:
                query = (
                    f"CREATE REL TABLE {self._quote(rel_type)} "
                    f"(FROM {self._quote(sources[0])} TO {self._quote(target)})"
                )
            else:
                from_pairs = ", ".join(
                    f"FROM {self._quote(src)} TO {self._quote(target)}" for src in sources
                )
                query = (
                    f"CREATE REL TABLE GROUP {self._quote(rel_type)} "
                    f"({from_pairs})"
                )
            self._conn.execute(query)

    def _resolve_node_id(self, class_name: str, id_value: Any) -> tuple[str, UUID]:
        prefix = class_prefix(class_name)
        if id_value is None:
            uuid_obj = uuid4()
            return f"{prefix}_{uuid_obj}", uuid_obj

        if isinstance(id_value, UUID):
            return f"{prefix}_{id_value}", id_value

        id_str = str(id_value)
        if id_str.startswith(f"{prefix}_"):
            try:
                uuid_obj = UUID(id_str[len(prefix) + 1:])
            except ValueError as exc:
                raise InvalidEntityError(
                    f"Invalid {class_name} id {id_str!r}: expected "
                    f"{prefix}_<uuid4>"
                ) from exc
            return id_str, uuid_obj

        try:
            uuid_obj = UUID(id_str)
        except ValueError as exc:
            raise InvalidEntityError(
                f"Invalid {class_name} id {id_str!r}: expected a UUID or "
                f"{prefix}_<uuid4>"
            ) from exc
        return f"{prefix}_{uuid_obj}", uuid_obj

    def _parse_node_id_to_uuid(self, node_id: str, prefix: str) -> UUID:
        if node_id.startswith(f"{prefix}_"):
            suffix = node_id[len(prefix) + 1:]
        else:
            suffix = node_id
        try:
            return UUID(suffix)
        except ValueError as exc:
            raise InvalidEntityError(
                f"Node id {node_id!r} cannot be parsed as a UUID"
            ) from exc

    def _serialize_model(self, model: Any, node_id: str) -> dict[str, Any]:
        data = model.model_dump()
        class_name = type(model).__name__
        json_fields = JSON_FIELDS.get(class_name, set())
        serialized: dict[str, Any] = {}
        for field, value in data.items():
            if field == "id":
                serialized[field] = node_id
            elif isinstance(value, Enum):
                serialized[field] = value.value
            elif isinstance(value, UUID):
                serialized[field] = str(value)
            elif field in json_fields:
                serialized[field] = (
                    value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
                )
            else:
                serialized[field] = value
        return serialized

    def _build_create_node_query(self, class_name: str, data: dict[str, Any]) -> str:
        prop_pairs = []
        for field in NODE_SCHEMA[class_name]:
            if field not in data:
                continue
            ktype = NODE_SCHEMA[class_name][field]
            prop_pairs.append(f"{self._quote(field)}: {self._literal(data[field], ktype)}")
        return (
            f"CREATE (:{self._quote(class_name)} {{"
            + ", ".join(prop_pairs)
            + "})"
        )

    def _build_update_node_query(
        self, class_name: str, node_id: str, data: dict[str, Any]
    ) -> str:
        set_items = []
        for field, value in data.items():
            ktype = NODE_SCHEMA[class_name][field]
            set_items.append(
                f"n.{self._quote(field)} = {self._literal(value, ktype)}"
            )
        if not set_items:
            return (
                f"MATCH (n:{self._quote(class_name)} "
                f"{{`id`: {self._literal(node_id, 'STRING')}}}) RETURN n"
            )
        return (
            f"MATCH (n:{self._quote(class_name)} "
            f"{{`id`: {self._literal(node_id, 'STRING')}}}) SET "
            + ", ".join(set_items)
            + " RETURN n"
        )

    def _link_exists(self, source_id: str, target_id: str, rel_type: str) -> bool:
        query = (
            f"MATCH (a)-[r:{rel_type}]->(b) "
            "WHERE a.id = "
            + self._literal(source_id, "STRING")
            + " AND b.id = "
            + self._literal(target_id, "STRING")
            + " RETURN count(r) AS cnt"
        )
        try:
            result = self._conn.execute(query)
            if result.has_next():
                row = result.get_next()
                return bool(row and row[0] and int(row[0]) > 0)
        except Exception as exc:  # noqa: BLE001
            raise StorageError(
                f"Failed while checking relation existence {rel_type!r}: {exc}"
            ) from exc
        return False

    def _cascade_outgoing_relations(self, label: str, node_id: str) -> None:
        """Apply SPEC source-side cascade semantics before deleting a node."""
        for rel_type, spec in RELATION_SCHEMA.items():
            allowed_sources = relation_source_classes(rel_type)
            if label not in allowed_sources:
                continue
            targets = self._outgoing_targets(label, node_id, rel_type)
            if not targets:
                continue
            semantic = spec["cascade"]
            if semantic == "CASCADE":
                for target_id in targets:
                    self.delete_node(str(target_id))
            elif semantic == "RESTRICT":
                raise RelationConstraintError(
                    f"Cannot delete {label} node {node_id!r}: it still has "
                    f"{len(targets)} outgoing {rel_type} relation(s); "
                    "delete or reassign them first."
                )
            # SET_NULL and DISCONNECT are handled by DETACH DELETE.

    def _outgoing_targets(self, label: str, node_id: str, rel_type: str) -> list[str]:
        query = (
            f"MATCH (a:{self._quote(label)} {{`id`: {self._literal(node_id, 'STRING')}}})"
            f"-[r:{rel_type}]->(b) RETURN b.id AS target_id"
        )
        try:
            result = self._conn.execute(query)
        except Exception as exc:  # noqa: BLE001
            raise StorageError(f"Failed to inspect relation {rel_type}: {exc}") from exc
        targets: list[str] = []
        while result.has_next():
            row = result.get_next()
            if row and row[0] is not None:
                targets.append(str(row[0]))
        return targets

    def _format_node(self, raw: dict[str, Any]) -> dict[str, Any]:
        label = raw.get("_label") or "Unknown"
        node: dict[str, Any] = {"_label": label}
        fields = NODE_SCHEMA.get(label)
        if fields is None:
            # Unknown/custom table: pass through all non-internal fields.
            for key, value in raw.items():
                if key not in ("_id", "_label"):
                    node[key] = value
            return node

        json_fields = JSON_FIELDS.get(label, set())
        for field in fields:
            value = raw.get(field)
            if field in json_fields and isinstance(value, str):
                try:
                    value = json.loads(value)
                except (TypeError, ValueError):
                    pass
            node[field] = value
        return node

    @staticmethod
    def _quote(identifier: str) -> str:
        """Backtick-quote a Kùzu identifier (table/column names)."""
        return f"`{identifier}`"

    @staticmethod
    def _escape_string(value: str) -> str:
        return value.replace("\\", "\\\\").replace("'", "\\'")

    def _literal(self, value: Any, kuzu_type: str) -> str:
        """Render a Python value as a Cypher literal."""
        if value is None:
            return "null"
        if kuzu_type == "STRING":
            if isinstance(value, Enum):
                value = value.value
            if isinstance(value, UUID):
                value = str(value)
            return "'" + self._escape_string(str(value)) + "'"
        if kuzu_type == "BOOLEAN":
            return "true" if bool(value) else "false"
        if kuzu_type == "INT64":
            return str(int(value))
        if kuzu_type == "DOUBLE":
            return repr(float(value))
        if kuzu_type == "TIMESTAMP":
            if isinstance(value, datetime):
                return "TIMESTAMP('" + value.strftime("%Y-%m-%d %H:%M:%S.%f") + "')"
            if isinstance(value, str):
                return "TIMESTAMP('" + self._escape_string(value) + "')"
            raise InvalidEntityError(f"Cannot render {value!r} as TIMESTAMP")
        if kuzu_type == "STRING[]":
            if isinstance(value, (list, tuple)):
                items = [self._literal(v, "STRING") for v in value]
                return "[" + ", ".join(items) + "]"
            raise InvalidEntityError(f"Cannot render {value!r} as STRING[]")
        return "'" + self._escape_string(str(value)) + "'"

    def _result_to_rows(self, result: Any) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        if result is None:
            return rows
        columns = result.get_column_names()
        while result.has_next():
            raw_row = result.get_next()
            record: dict[str, Any] = {}
            for idx, column in enumerate(columns):
                value = raw_row[idx] if idx < len(raw_row) else None
                record[column] = self._format_value(value)
            rows.append(record)
        return rows

    def _format_value(self, value: Any) -> Any:
        if isinstance(value, dict) and "_label" in value:
            if "_src" in value and "_dst" in value:
                return {
                    k: v
                    for k, v in value.items()
                    if k not in ("_id", "_src", "_dst")
                }
            return self._format_node(value)
        if isinstance(value, list):
            return [self._format_value(item) for item in value]
        return value
