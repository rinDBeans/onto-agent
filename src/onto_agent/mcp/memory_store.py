"""Minimal in-memory graph storage used only as a boot fallback.

Production engine code never imports this module.  It exists so
``python -m onto_agent.mcp.server`` can still start while Track 1's
``onto_agent.storage.kuzu_store`` is not available yet.
"""

from __future__ import annotations

import uuid
from typing import Any


class InMemoryGraphStorage:
    """A tiny duck-typed BaseGraphStorage-compatible in-memory store."""

    def __init__(self) -> None:
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: list[dict[str, Any]] = []

    async def initialize(self) -> None:
        return None

    async def create_node(self, class_name: str, properties: dict[str, Any]) -> str:
        node_id = str(properties.get("id") or f"{class_name.lower()}_{uuid.uuid4()}")
        node = {"id": node_id, "class_name": class_name, **properties}
        node["id"] = node_id
        self.nodes[node_id] = node
        return node_id

    async def create_relation(
        self,
        source_id: str,
        rel_type: str,
        target_id: str,
        properties: dict[str, Any] | None = None,
    ) -> None:
        self.edges.append(
            {
                "id": f"{source_id}|{rel_type}|{target_id}",
                "source_id": source_id,
                "relation_type": rel_type,
                "target_id": target_id,
                "properties": properties or {},
            }
        )
        return None

    async def execute_cypher(
        self, cypher_query: str, params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        params = params or {}
        q = cypher_query

        if "BREAKS_DOWN_INTO" in q and "DEFINES_SCHEMA" in q:
            return self._task_context(params)
        if "GOVERNED_BY" in q and "active" in q:
            return self._active_steerings(params)
        if "DEFINES_STORY" in q and "CONTAINS_SCENARIO" in q:
            return self._spec_stories(params)
        if "ESTABLISHES_CONTRACT" in q:
            return self._plan_contracts(params)
        if "VALIDATED_BY" in q and "EXECUTED_IN" in q:
            return self._task_runs(params, "VALIDATED_BY")
        if "VERIFIED_BY" in q and "EXECUTED_IN" in q:
            return self._task_runs(params, "VERIFIED_BY")
        if "RETURN n AS node" in q:
            return self._node_lookup(params)
        if "RETURN n" in q and "MATCH (n:" in q:
            return self._node_lookup(params)
        if "MATCH (src)-[r]->(n {id: $id})" in q:
            return self._upstream_neighbors(params)
        if "MATCH (n {id: $id})-[r]->(dst)" in q:
            return self._downstream_neighbors(params)
        raise ValueError("Unsupported Cypher query in in-memory fallback")

    async def get_subgraph(
        self,
        root_id: str,
        max_depth: int = 2,
        allowed_rel_types: list[str] | None = None,
    ) -> dict[str, Any]:
        nodes = {root_id: self.nodes.get(root_id)} if root_id in self.nodes else {}
        edges = [
            e for e in self.edges
            if e["source_id"] in nodes or e["target_id"] in nodes
        ]
        return {"nodes": list(nodes.values()), "edges": edges}

    def _outgoing(self, source_id: str, rel_type: str | None = None) -> list[dict[str, Any]]:
        return [
            e for e in self.edges
            if e["source_id"] == source_id and (rel_type is None or e["relation_type"] == rel_type)
        ]

    def _incoming(self, target_id: str, rel_type: str | None = None) -> list[dict[str, Any]]:
        return [
            e for e in self.edges
            if e["target_id"] == target_id and (rel_type is None or e["relation_type"] == rel_type)
        ]

    def _targets(self, source_id: str, rel_type: str | None = None) -> list[dict[str, Any]]:
        return [self.nodes[e["target_id"]] for e in self._outgoing(source_id, rel_type)
                if e["target_id"] in self.nodes]

    def _sources(self, target_id: str, rel_type: str | None = None) -> list[dict[str, Any]]:
        return [self.nodes[e["source_id"]] for e in self._incoming(target_id, rel_type)
                if e["source_id"] in self.nodes]

    def _task_context(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        task = self.nodes.get(str(params.get("task_id", "")))
        if not task:
            return []
        plans = self._sources(task["id"], "BREAKS_DOWN_INTO")
        plan = plans[0] if plans else None
        spec = self._sources(plan["id"], "DECOMPOSES_TO")[0] if plan else None
        models = self._targets(plan["id"], "DEFINES_SCHEMA") if plan else []
        contracts = self._targets(plan["id"], "ESTABLISHES_CONTRACT") if plan else []
        steerings = [s for s in self._targets(task["id"], "GOVERNED_BY")
                     if s.get("active") in (True, "true", 1)]
        reflections = self._targets(task["id"], "CRITIQUED_BY")
        return [{
            "t": task, "p": plan, "s": spec, "models": models,
            "contracts": contracts, "steerings": steerings,
            "reflections": reflections,
        }]

    def _active_steerings(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        target = str(params.get("target_id", ""))
        return [{"st": s} for s in self._targets(target, "GOVERNED_BY")
                if s.get("active") in (True, "true", 1)]

    def _spec_stories(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        spec = self.nodes.get(str(params.get("spec_id", "")))
        if not spec:
            return []
        stories = self._targets(spec["id"], "DEFINES_STORY")
        rows: list[dict[str, Any]] = []
        for story in stories:
            rows.append({"s": spec, "us": story,
                         "scenarios": self._targets(story["id"], "CONTAINS_SCENARIO")})
        return rows

    def _plan_contracts(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        plan = self.nodes.get(str(params.get("plan_id", "")))
        if not plan:
            return []
        return [{"p": plan, "contracts": self._targets(plan["id"], "ESTABLISHES_CONTRACT")}]

    def _task_runs(self, params: dict[str, Any], rel: str) -> list[dict[str, Any]]:
        task = self.nodes.get(str(params.get("task_id", "")))
        if not task:
            return []
        runs: list[dict[str, Any]] = []
        for tc in self._targets(task["id"], rel):
            runs.extend(self._targets(tc["id"], "EXECUTED_IN"))
        return [{"t": task, "test_runs": runs}]

    def _node_lookup(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        node_id = str(params.get("id") or params.get("node_id")
                       or params.get("task_id") or "")
        node = self.nodes.get(node_id)
        return [{"node": node}] if node else []

    def _upstream_neighbors(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        node_id = str(params.get("id", ""))
        target = self.nodes.get(node_id)
        if not target:
            return []
        rows: list[dict[str, Any]] = []
        for edge in self._incoming(node_id):
            source = self.nodes.get(edge["source_id"])
            if source:
                rows.append({"source": source, "relation": edge, "target": target})
        return rows

    def _downstream_neighbors(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        node_id = str(params.get("id", ""))
        source = self.nodes.get(node_id)
        if not source:
            return []
        rows: list[dict[str, Any]] = []
        for edge in self._outgoing(node_id):
            target = self.nodes.get(edge["target_id"])
            if target:
                rows.append({"source": source, "relation": edge, "target": target})
        return rows
