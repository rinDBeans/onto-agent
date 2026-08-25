"""LineageTracer: arbitrary-node upstream/downstream topology tracing."""

from __future__ import annotations

from typing import Any

from ._utils import extract_id, maybe_await, normalize_node, normalize_relation


class LineageTracer:
    """Trace graph topology from any start node via execute_cypher one-hop queries.

    UPSTREAM follows incoming edges backwards toward root causes.
    DOWNSTREAM follows outgoing edges forward toward impacted nodes.
    """

    NODE_QUERY = "MATCH (n {id: $id}) RETURN n AS node"
    UPSTREAM_QUERY = (
        "MATCH (src)-[r]->(n {id: $id}) "
        "RETURN src AS source, r AS relation, n AS target"
    )
    DOWNSTREAM_QUERY = (
        "MATCH (n {id: $id})-[r]->(dst) "
        "RETURN n AS source, r AS relation, dst AS target"
    )

    def __init__(self, storage: Any = None) -> None:
        self.storage = storage

    async def trace_lineage(
        self,
        start_node_id: str,
        direction: str,
        storage: Any = None,
        max_depth: int = 5,
    ) -> dict[str, Any]:
        """Trace lineage from ``start_node_id``.

        Args:
            start_node_id: Id of the node to start from.
            direction: ``"UPSTREAM"`` or ``"DOWNSTREAM"``.
            max_depth: Maximum number of hops to traverse.

        Returns:
            Dict with ``path_nodes`` (list of node dicts) and
            ``path_edges`` (list of relation dicts with source/target ids).
        """
        direction = (direction or "").upper()
        if direction not in ("UPSTREAM", "DOWNSTREAM"):
            raise ValueError("direction must be 'UPSTREAM' or 'DOWNSTREAM'")

        store = storage or self.storage
        if store is None:
            raise ValueError("LineageTracer.trace_lineage() requires a storage instance")

        start_node = await self._get_node(store, start_node_id)
        if start_node is None:
            return {"path_nodes": [], "path_edges": []}

        nodes: dict[str, dict[str, Any]] = {start_node_id: start_node}
        edges: dict[str, dict[str, Any]] = {}
        frontier: list[str] = [start_node_id]

        for _ in range(max_depth):
            next_frontier: list[str] = []
            for node_id in frontier:
                rows = await self._neighbors(store, node_id, direction)
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    source_node = normalize_node(row.get("source"))
                    target_node = normalize_node(row.get("target"))
                    relation = normalize_relation(row.get("relation"))
                    if source_node is None or target_node is None:
                        continue
                    source_id = str(source_node.get("id") or extract_id(row.get("source")) or "")
                    target_id = str(target_node.get("id") or extract_id(row.get("target")) or "")
                    rel_type = relation.get("relation_type") or "RELATED_TO"
                    if not source_id or not target_id:
                        continue

                    if source_id not in nodes:
                        nodes[source_id] = source_node
                        next_frontier.append(source_id)
                    if target_id not in nodes:
                        nodes[target_id] = target_node
                        next_frontier.append(target_id)

                    edge_key = (source_id, rel_type, target_id)
                    if edge_key not in edges:
                        edge = {
                            "id": relation.get("id") or f"{source_id}|{rel_type}|{target_id}",
                            "source_id": source_id,
                            "relation_type": rel_type,
                            "target_id": target_id,
                        }
                        props = {
                            k: v
                            for k, v in relation.items()
                            if k not in ("id", "relation_type") and v is not None
                        }
                        edge.update(props)
                        edges[edge_key] = edge
            frontier = next_frontier
            if not frontier:
                break

        return {
            "path_nodes": list(nodes.values()),
            "path_edges": list(edges.values()),
        }

    async def _get_node(self, store: Any, node_id: str) -> dict[str, Any] | None:
        result = store.execute_cypher(self.NODE_QUERY, {"id": node_id})
        rows = await maybe_await(result)
        for row in rows or []:
            if not isinstance(row, dict):
                continue
            node = normalize_node(row.get("node"))
            if node and node.get("id") == node_id:
                return node
            if node:
                return node
        return None

    async def _neighbors(self, store: Any, node_id: str, direction: str) -> list[dict[str, Any]]:
        if direction == "UPSTREAM":
            query = self.UPSTREAM_QUERY
        else:
            query = self.DOWNSTREAM_QUERY
        result = store.execute_cypher(query, {"id": node_id})
        rows = await maybe_await(result)
        return [row for row in (rows or []) if isinstance(row, dict)]
