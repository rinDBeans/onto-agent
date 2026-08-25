"""Track 2 tests: engines + MCP tool protocol.

The test suite is intentionally self-contained: if Track 1's
``onto_agent.storage`` package is not available yet, ``FakeStorage`` below is
a minimal in-memory implementation of the documented ``BaseGraphStorage``
interface.
"""

from __future__ import annotations

import asyncio
import sys
import uuid
from pathlib import Path
from typing import Any

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from onto_agent.engine import (  # noqa: E402
    ContextSubgraphExtractor,
    LineageTracer,
    ReflectionEngine,
    SteeringEngine,
)
from onto_agent.mcp import OntoMCPServer  # noqa: E402


class FakeStorage:
    """Minimal in-memory BaseGraphStorage implementation for Track 2 tests.

    It intentionally implements the public storage interface documented in
    docs/02 (async methods) and supports exactly the Cypher query shapes that
    the Track 2 engines emit.
    """

    def __init__(self) -> None:
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: list[dict[str, Any]] = []

    async def initialize(self) -> None:
        return None

    async def create_node(self, class_name: str, properties: dict[str, Any]) -> str:
        node_id = str(properties.get("id") or f"{class_name.lower()}_{uuid.uuid4().hex[:8]}")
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

        # SPEC 3.2.1 task-subgraph primitive
        if "BREAKS_DOWN_INTO" in q and "DEFINES_SCHEMA" in q:
            return self._task_context(params)
        # SteeringEngine active-steering injection
        if "GOVERNED_BY" in q and "active" in q:
            return self._active_steerings(params)
        # GateCheck_Spec_Ready
        if "DEFINES_STORY" in q and "CONTAINS_SCENARIO" in q:
            return self._spec_stories(params)
        # GateCheck_Plan_Ready
        if "ESTABLISHES_CONTRACT" in q:
            return self._plan_contracts(params)
        # GateCheck_Task_Verify (both predicate spellings)
        if "VALIDATED_BY" in q and "EXECUTED_IN" in q:
            return self._task_runs(params, "VALIDATED_BY")
        if "VERIFIED_BY" in q and "EXECUTED_IN" in q:
            return self._task_runs(params, "VERIFIED_BY")
        # LineageTracer generic one-hop queries
        if "RETURN n AS node" in q:
            return self._node_lookup(params)
        if "MATCH (src)-[r]->(n {id: $id})" in q:
            return self._upstream_neighbors(params)
        if "MATCH (n {id: $id})-[r]->(dst)" in q:
            return self._downstream_neighbors(params)
        # Generic node lookup used by onto_execute_cypher smoke tests
        if "RETURN n" in q and "MATCH (n:" in q:
            return self._node_lookup(params)
        raise ValueError(f"Unsupported Cypher query in FakeStorage: {q[:120]}")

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

    # -- helpers -------------------------------------------------------
    def node(self, node_id: str) -> dict[str, Any] | None:
        return self.nodes.get(node_id)

    def _outgoing(self, source_id: str, rel_type: str | None = None) -> list[dict[str, Any]]:
        return [
            e for e in self.edges
            if e["source_id"] == source_id
            and (rel_type is None or e["relation_type"] == rel_type)
        ]

    def _incoming(self, target_id: str, rel_type: str | None = None) -> list[dict[str, Any]]:
        return [
            e for e in self.edges
            if e["target_id"] == target_id
            and (rel_type is None or e["relation_type"] == rel_type)
        ]

    def _targets(self, source_id: str, rel_type: str | None = None) -> list[dict[str, Any]]:
        return [
            self.nodes[e["target_id"]]
            for e in self._outgoing(source_id, rel_type)
            if e["target_id"] in self.nodes
        ]

    def _sources(self, target_id: str, rel_type: str | None = None) -> list[dict[str, Any]]:
        return [
            self.nodes[e["source_id"]]
            for e in self._incoming(target_id, rel_type)
            if e["source_id"] in self.nodes
        ]

    # -- Cypher subset -------------------------------------------------
    def _task_context(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        task = self.nodes.get(str(params.get("task_id", "")))
        if not task:
            return []
        plans = self._sources(task["id"], "BREAKS_DOWN_INTO")
        plan = plans[0] if plans else None
        spec = self._sources(plan["id"], "DECOMPOSES_TO")[0] if plan else None
        models = self._targets(plan["id"], "DEFINES_SCHEMA") if plan else []
        contracts = self._targets(plan["id"], "ESTABLISHES_CONTRACT") if plan else []
        steerings = [
            s for s in self._targets(task["id"], "GOVERNED_BY")
            if s.get("active") in (True, "true", 1)
        ]
        reflections = self._targets(task["id"], "CRITIQUED_BY")
        return [{
            "t": task,
            "p": plan,
            "s": spec,
            "models": models,
            "contracts": contracts,
            "steerings": steerings,
            "reflections": reflections,
        }]

    def _active_steerings(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        target = str(params.get("target_id", ""))
        return [
            {"st": s} for s in self._targets(target, "GOVERNED_BY")
            if s.get("active") in (True, "true", 1)
        ]

    def _spec_stories(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        spec = self.nodes.get(str(params.get("spec_id", "")))
        if not spec:
            return []
        rows: list[dict[str, Any]] = []
        for story in self._targets(spec["id"], "DEFINES_STORY"):
            rows.append({
                "s": spec,
                "us": story,
                "scenarios": self._targets(story["id"], "CONTAINS_SCENARIO"),
            })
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
        node_id = str(params.get("id") or params.get("node_id") or params.get("task_id") or "")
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


def run(coro: Any) -> Any:
    """Run an async test body synchronously (no pytest-asyncio needed)."""
    return asyncio.run(coro)


async def _build_task_graph(store: FakeStorage) -> dict[str, str]:
    """Create Spec -> Plan -> Task with DataModel, Contract, Steering, Reflection."""
    await store.create_node("Spec", {"id": "spec_1", "title": "Auth Spec", "markdown_content": "All APIs need Bearer tokens", "version": "v1"})
    await store.create_node("Plan", {"id": "plan_1", "goal": "Implement JWT auth middleware", "execution_strategy": "API first"})
    await store.create_node("Task", {"id": "task_1", "title": "Implement JWT middleware", "action_type": "code_generation", "status": "in_progress"})
    await store.create_node("DataModel", {"id": "dm_1", "entity_name": "User", "schema_definition": "{}"})
    await store.create_node("Contract", {"id": "contract_1", "protocol": "HTTP", "endpoint": "/api/v1/auth", "request_schema": "{}", "response_schema": "{}"})
    await store.create_node("Steering", {"id": "steering_1", "guideline": "Never log tokens", "level": "MANDATORY_HARD", "active": True})
    await store.create_node("Reflection", {"id": "reflection_1", "trigger_event": "token leak", "root_cause": "logged headers", "lesson_learned": "Never log Authorization header", "corrective_strategy": "sanitize logs"})

    await store.create_relation("spec_1", "DECOMPOSES_TO", "plan_1")
    await store.create_relation("plan_1", "BREAKS_DOWN_INTO", "task_1")
    await store.create_relation("plan_1", "DEFINES_SCHEMA", "dm_1")
    await store.create_relation("plan_1", "ESTABLISHES_CONTRACT", "contract_1")
    await store.create_relation("task_1", "GOVERNED_BY", "steering_1")
    await store.create_relation("task_1", "CRITIQUED_BY", "reflection_1")
    return {"spec": "spec_1", "plan": "plan_1", "task": "task_1"}


def test_context_subgraph_extractor() -> None:
    async def _test() -> None:
        store = FakeStorage()
        await _build_task_graph(store)
        extractor = ContextSubgraphExtractor(store)
        context = await extractor.extract("task_1")
        assert context["task"]["id"] == "task_1"
        assert context["plan"]["id"] == "plan_1"
        assert context["spec"]["title"] == "Auth Spec"
        assert [n["id"] for n in context["data_models"]] == ["dm_1"]
        assert [n["id"] for n in context["contracts"]] == ["contract_1"]
        assert [n["id"] for n in context["active_steerings"]] == ["steering_1"]
        assert [n["id"] for n in context["reflections"]] == ["reflection_1"]
        assert context["lessons"][0]["lesson"] == "Never log Authorization header"

        markdown = extractor.to_markdown(context)
        for section in ("Task", "Plan", "Spec", "DataModel", "Contract", "Active Steering", "Reflection"):
            assert section in markdown
        assert "Never log tokens" in markdown

    run(_test())


def test_reflection_engine_record_reflection() -> None:
    async def _test() -> None:
        store = FakeStorage()
        await store.create_node("Task", {"id": "task_1", "title": "Fix login"})
        engine = ReflectionEngine(store)
        reflection_id = await engine.record_reflection(
            target_node_id="task_1",
            trigger_event="pytest failed: test_login",
            root_cause="wrong password encoding",
            lesson_learned="Always use UTF-8 for password bytes",
            corrective_strategy="enforce UTF-8",
        )
        assert store.node(reflection_id) is not None
        assert store.node(reflection_id)["class_name"] == "Reflection"
        assert store.node(reflection_id)["lesson_learned"] == "Always use UTF-8 for password bytes"
        edge = next(e for e in store.edges
                    if e["source_id"] == "task_1"
                    and e["relation_type"] == "CRITIQUED_BY"
                    and e["target_id"] == reflection_id)
        assert edge is not None

    run(_test())


def test_steering_engine_inject_active_constraints() -> None:
    async def _test() -> None:
        store = FakeStorage()
        await store.create_node("Task", {"id": "task_1", "title": "Implement payment"})
        engine = SteeringEngine(store)
        steering_id = await engine.add_steering(
            "task_1", "Never log card numbers", "MANDATORY_HARD"
        )
        assert store.node(steering_id)["active"] is True
        assert store.node(steering_id)["level"] == "MANDATORY_HARD"
        steerings = await engine.get_active_steerings("task_1")
        assert [s["id"] for s in steerings] == [steering_id]
        prompt = await engine.inject_steering_prompt("task_1")
        assert "Never log card numbers" in prompt

    run(_test())


def test_gate_spec_ready_pass_and_block() -> None:
    async def _test() -> None:
        store = FakeStorage()
        engine = SteeringEngine(store)

        # Failing: no UserStory at all
        await store.create_node("Spec", {"id": "spec_no_story", "title": "Empty spec"})
        result = await engine.check_gate("Spec_Ready", "spec_no_story")
        assert result["passed"] is False
        assert "UserStory" in result["reason"]
        assert store.node(result["gate_check_id"])["passed"] is False

        # Failing: story without AcceptanceScenario
        await store.create_node("Spec", {"id": "spec_bad", "title": "Bad spec"})
        await store.create_node("UserStory", {"id": "story_1", "as_a": "user", "i_want": "login", "so_that": "access"})
        await store.create_relation("spec_bad", "DEFINES_STORY", "story_1")
        result = await engine.check_gate("Spec_Ready", "spec_bad")
        assert result["passed"] is False
        assert "AcceptanceScenario" in result["reason"]

        # Passing
        await store.create_node("Spec", {"id": "spec_ok", "title": "Good spec"})
        await store.create_node("UserStory", {"id": "story_ok", "as_a": "user", "i_want": "login", "so_that": "access"})
        await store.create_node("AcceptanceScenario", {"id": "scenario_1", "given": "valid creds", "when": "login", "then": "token"})
        await store.create_relation("spec_ok", "DEFINES_STORY", "story_ok")
        await store.create_relation("story_ok", "CONTAINS_SCENARIO", "scenario_1")
        result = await engine.check_gate("Spec_Ready", "spec_ok")
        assert result["passed"] is True

    run(_test())


def test_gate_plan_ready_creates_compliance_violation() -> None:
    async def _test() -> None:
        store = FakeStorage()
        engine = SteeringEngine(store)

        # Passing: external API plan + explicit Contract
        await store.create_node("Plan", {"id": "plan_with_contract", "goal": "Integrate external payment API"})
        await store.create_node("Contract", {"id": "contract_1", "endpoint": "/payments"})
        await store.create_relation("plan_with_contract", "ESTABLISHES_CONTRACT", "contract_1")
        result = await engine.check_gate("Plan_Ready", "plan_with_contract")
        assert result["passed"] is True

        # Passing: internal plan, no Contract required
        await store.create_node("Plan", {"id": "plan_internal", "goal": "Refactor module structure"})
        result = await engine.check_gate("Plan_Ready", "plan_internal")
        assert result["passed"] is True

        # Failing: external API plan without Contract -> ComplianceViolation
        await store.create_node("Plan", {"id": "plan_api_no_contract", "goal": "Call third-party REST API"})
        result = await engine.check_gate("Plan_Ready", "plan_api_no_contract")
        assert result["passed"] is False
        assert "Contract" in result["reason"]
        violation = store.node(result["violation_id"])
        assert violation is not None
        assert violation["class_name"] == "ComplianceViolation"
        assert store.node(result["gate_check_id"])["passed"] is False
        edge = next(e for e in store.edges
                    if e["source_id"] == result["gate_check_id"]
                    and e["relation_type"] == "DETECTS_VIOLATION"
                    and e["target_id"] == result["violation_id"])
        assert edge is not None

    run(_test())


def test_gate_task_verify_creates_bug_and_reflection() -> None:
    async def _test() -> None:
        store = FakeStorage()
        engine = SteeringEngine(store)

        # Passing: Task with a PASS TestRun
        await store.create_node("Task", {"id": "task_pass", "title": "Already tested"})
        await store.create_node("TestCase", {"id": "tc_1", "name": "auth works"})
        await store.create_node("TestRun", {"id": "tr_1", "outcome": "PASS", "duration_ms": 10})
        await store.create_relation("task_pass", "VALIDATED_BY", "tc_1")
        await store.create_relation("tc_1", "EXECUTED_IN", "tr_1")
        result = await engine.check_gate("Task_Verify", "task_pass")
        assert result["passed"] is True

        # Failing: no TestRun -> Bug + Reflection mounted
        await store.create_node("Task", {"id": "task_fail", "title": "Not tested"})
        result = await engine.check_gate("Task_Verify", "task_fail")
        assert result["passed"] is False
        assert "PASS" in result["reason"]
        bug = store.node(result["bug_id"])
        assert bug is not None and bug["class_name"] == "Bug"
        reflection = store.node(result["reflection_id"])
        assert reflection is not None and reflection["class_name"] == "Reflection"
        assert any(
            e["source_id"] == "task_fail" and e["relation_type"] == "PRODUCES_BUG" and e["target_id"] == result["bug_id"]
            for e in store.edges
        )
        assert any(
            e["source_id"] == "task_fail" and e["relation_type"] == "CRITIQUED_BY" and e["target_id"] == result["reflection_id"]
            for e in store.edges
        )
        assert any(
            e["source_id"] == result["bug_id"] and e["relation_type"] == "CRITIQUED_BY" and e["target_id"] == result["reflection_id"]
            for e in store.edges
        )

    run(_test())


def test_lineage_tracer_upstream_downstream() -> None:
    async def _test() -> None:
        store = FakeStorage()
        await store.create_node("Spec", {"id": "spec_1", "title": "Auth spec"})
        await store.create_node("Plan", {"id": "plan_1", "goal": "Auth"})
        await store.create_node("Task", {"id": "task_1", "title": "JWT"})
        await store.create_node("Bug", {"id": "bug_1", "title": "Token leak"})
        await store.create_relation("spec_1", "DECOMPOSES_TO", "plan_1")
        await store.create_relation("plan_1", "BREAKS_DOWN_INTO", "task_1")
        await store.create_relation("task_1", "PRODUCES_BUG", "bug_1")

        tracer = LineageTracer(store)
        up = await tracer.trace_lineage("bug_1", "UPSTREAM")
        up_ids = {n["id"] for n in up["path_nodes"]}
        assert up_ids == {"bug_1", "task_1", "plan_1", "spec_1"}
        up_edges = {(e["source_id"], e["relation_type"], e["target_id"]) for e in up["path_edges"]}
        assert ("task_1", "PRODUCES_BUG", "bug_1") in up_edges
        assert ("plan_1", "BREAKS_DOWN_INTO", "task_1") in up_edges
        assert ("spec_1", "DECOMPOSES_TO", "plan_1") in up_edges

        down = await tracer.trace_lineage("spec_1", "DOWNSTREAM")
        down_ids = {n["id"] for n in down["path_nodes"]}
        assert down_ids == {"spec_1", "plan_1", "task_1", "bug_1"}

    run(_test())


def _mcp_tool_names_and_schemas(server: OntoMCPServer) -> Any:
    async def _list() -> list[dict[str, Any]]:
        from mcp.client._memory import InMemoryTransport
        from mcp.client.session import ClientSession

        async with InMemoryTransport(server._mcp) as (cr, cw):
            async with ClientSession(cr, cw) as session:
                await session.initialize()
                listed = await session.list_tools()
                return [
                    {"name": t.name, "input_schema": t.input_schema}
                    for t in listed.tools
                ]

    return run(_list())


def test_mcp_tool_registration_and_schemas() -> None:
    store = FakeStorage()
    server = OntoMCPServer(storage=store)
    tools = _mcp_tool_names_and_schemas(server)

    expected = {
        "onto_create_entity",
        "onto_link_entities",
        "onto_get_task_context",
        "onto_record_reflection",
        "onto_add_steering",
        "onto_trace_lineage",
        "onto_execute_cypher",
        "onto_get_blast_radius",
        "onto_check_architecture_compliance",
        "onto_get_smart_context",
    }
    names = {t["name"] for t in tools}
    assert names == expected

    by_name = {t["name"]: t["input_schema"] for t in tools}

    create_schema = by_name["onto_create_entity"]
    assert set(create_schema["required"]) == {"class_name", "properties"}
    assert create_schema["properties"]["class_name"]["type"] == "string"
    assert create_schema["properties"]["properties"]["type"] == "object"

    context_schema = by_name["onto_get_task_context"]
    assert context_schema["required"] == ["task_id"]
    assert context_schema["properties"]["include_historical_reflections"]["default"] is True

    steering_schema = by_name["onto_add_steering"]
    assert steering_schema["properties"]["level"]["enum"] == ["MANDATORY_HARD", "ADVISORY_SOFT"]

    lineage_schema = by_name["onto_trace_lineage"]
    assert lineage_schema["properties"]["direction"]["enum"] == ["UPSTREAM", "DOWNSTREAM"]

    cypher_schema = by_name["onto_execute_cypher"]
    assert cypher_schema["required"] == ["cypher_query"]
    assert "params" in cypher_schema["properties"]

    blast_schema = by_name["onto_get_blast_radius"]
    assert blast_schema["required"] == ["file_path"]

    compliance_schema = by_name["onto_check_architecture_compliance"]
    assert compliance_schema["properties"]["strict"]["default"] is True

    smart_schema = by_name["onto_get_smart_context"]
    assert smart_schema["required"] == ["query_or_symbol"]


def _tool_result_json(result: Any) -> Any:
    """Return the JSON payload of a MCP CallToolResult (mcp >=2 text content)."""
    if getattr(result, "structured_content", None) is not None:
        return result.structured_content
    for item in result.content:
        if getattr(item, "type", None) == "text":
            import json

            return json.loads(item.text)
    return {}


def test_mcp_end_to_end_tool_calls() -> None:
    async def _test() -> None:
        from mcp.client._memory import InMemoryTransport
        from mcp.client.session import ClientSession

        store = FakeStorage()
        server = OntoMCPServer(storage=store)

        async with InMemoryTransport(server._mcp) as (cr, cw):
            async with ClientSession(cr, cw) as session:
                await session.initialize()

                plan = await session.call_tool(
                    "onto_create_entity",
                    {"class_name": "Plan", "properties": {"id": "plan_mcp", "goal": "Implement external API"}},
                )
                plan_data = _tool_result_json(plan)
                assert plan_data["node_id"] == "plan_mcp"
                assert "created_at" in plan_data

                await session.call_tool(
                    "onto_create_entity",
                    {"class_name": "Spec", "properties": {"id": "spec_mcp", "title": "Auth spec"}},
                )
                await session.call_tool(
                    "onto_create_entity",
                    {"class_name": "Task", "properties": {"id": "task_mcp", "title": "Write auth middleware"}},
                )
                link1 = await session.call_tool(
                    "onto_link_entities",
                    {"source_id": "spec_mcp", "relation_type": "DECOMPOSES_TO", "target_id": "plan_mcp"},
                )
                assert _tool_result_json(link1)["success"] is True
                await session.call_tool(
                    "onto_link_entities",
                    {"source_id": "plan_mcp", "relation_type": "BREAKS_DOWN_INTO", "target_id": "task_mcp"},
                )
                steering = await session.call_tool(
                    "onto_add_steering",
                    {"target_node_id": "task_mcp", "guideline": "Never log tokens", "level": "MANDATORY_HARD"},
                )
                steering_data = _tool_result_json(steering)
                assert steering_data["steering_id"].startswith("steering_")

                reflection = await session.call_tool(
                    "onto_record_reflection",
                    {
                        "target_node_id": "task_mcp",
                        "trigger_event": "pytest failed",
                        "root_cause": "leaked header",
                        "lesson_learned": "redact Authorization",
                    },
                )
                assert "reflection_id" in _tool_result_json(reflection)

                context = await session.call_tool(
                    "onto_get_task_context",
                    {"task_id": "task_mcp"},
                )
                ctx = _tool_result_json(context)
                assert ctx["task"]["id"] == "task_mcp"
                assert ctx["spec"]["id"] == "spec_mcp"
                assert ctx["active_steerings"][0]["guideline"] == "Never log tokens"
                assert ctx["lessons"][0]["lesson"] == "redact Authorization"

                lineage = await session.call_tool(
                    "onto_trace_lineage",
                    {"start_node_id": "task_mcp", "direction": "UPSTREAM"},
                )
                lineage_data = _tool_result_json(lineage)
                path_ids = {n["id"] for n in lineage_data["path_nodes"]}
                assert "plan_mcp" in path_ids and "spec_mcp" in path_ids

                cypher = await session.call_tool(
                    "onto_execute_cypher",
                    {"cypher_query": "MATCH (n {id: $id}) RETURN n AS node", "params": {"id": "task_mcp"}},
                )
                assert len(_tool_result_json(cypher)["records"]) == 1

    run(_test())
