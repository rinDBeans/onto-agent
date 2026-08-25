"""OntoMCPServer: standard MCP server exposing SPEC 4.2 onto_* tools.

The server is storage-agnostic: pass any ``BaseGraphStorage``-compatible
instance (KuzuGraphStorage from Track 1, or a test fake) to the constructor.
"""

from __future__ import annotations

import argparse
import asyncio
import inspect
from typing import Any, Literal, Optional

from onto_agent.engine import (
    ArchitectureGuard,
    ContextSubgraphExtractor,
    LineageTracer,
    ReflectionEngine,
    SteeringEngine,
)
from onto_agent.engine._utils import maybe_await, utc_now_iso
from onto_agent.engine.ontology import ENTITY_CLASSES, RELATION_TYPES

ALLOWED_STEERING_LEVELS = ("MANDATORY_HARD", "ADVISORY_SOFT")
ALLOWED_LINEAGE_DIRECTIONS = ("UPSTREAM", "DOWNSTREAM")


def _create_default_storage() -> Any:
    """Create the best available storage adapter.

    Track 1 provides ``KuzuGraphStorage``.  If that module is not available
    yet, a small in-memory store keeps the server bootable (mainly for local
    development / smoke tests).
    """
    try:
        from onto_agent.storage.kuzu_store import KuzuGraphStorage

        storage = KuzuGraphStorage()
        initialize = getattr(storage, "initialize", None)
        if callable(initialize):
            result = initialize()
            if inspect.isawaitable(result):
                asyncio.run(result)
        return storage
    except Exception:
        from .memory_store import InMemoryGraphStorage

        return InMemoryGraphStorage()


class OntoMCPServer:
    """Build and run the OntoAgent MCP server.

    Parameters
    ----------
    storage:
        A ``BaseGraphStorage``-compatible instance.  When omitted, the
        default Kuzu adapter is used if Track 1 is importable.
    """

    def __init__(
        self,
        storage: Any = None,
        *,
        name: str = "onto-agent",
        version: str = "1.0.0",
        host: str = "127.0.0.1",
        port: int = 8000,
    ) -> None:
        self.storage = storage if storage is not None else _create_default_storage()
        self.host = host
        self.port = port
        self.name = name
        self.version = version

        self.extractor = ContextSubgraphExtractor(self.storage)
        self.reflection = ReflectionEngine(self.storage)
        self.steering = SteeringEngine(self.storage, reflection_engine=self.reflection)
        self.lineage = LineageTracer(self.storage)

        self._backend = "mcpserver"
        self._mcp = self._build_mcp_server()
        self._register_tools()

    # ------------------------------------------------------------------
    def _build_mcp_server(self) -> Any:
        try:
            from mcp.server.mcpserver import MCPServer

            self._backend = "mcpserver"
            return MCPServer(
                name=self.name,
                version=self.version,
                title="OntoAgent MCP Server",
                description=(
                    "OntoAgent SE-Ontology Cognitive Engine: create entities, link "
                    "relations, retrieve task context, record reflections, add "
                    "steering constraints, trace lineage and execute Cypher."
                ),
            )
        except ImportError:
            from mcp.server.fastmcp import FastMCP

            self._backend = "fastmcp"
            return FastMCP(
                name=self.name,
                instructions=(
                    "OntoAgent SE-Ontology Cognitive Engine MCP server exposing "
                    "the SPEC 4.2 onto_* tool suite."
                ),
            )

    # ------------------------------------------------------------------
    # Tool registration
    # ------------------------------------------------------------------
    def _register_tools(self) -> None:
        mcp = self._mcp

        @mcp.tool()
        async def onto_create_entity(class_name: str, properties: dict) -> dict:
            """在软件工程本体图谱中创建一个新的实体节点（如 Spec, Task, DataModel, Bug 等）"""
            if class_name not in ENTITY_CLASSES:
                return {"success": False, "error": f"Unknown class_name: {class_name}"}
            node_id = await maybe_await(self.storage.create_node(class_name, properties))
            return {
                "success": True,
                "node_id": str(node_id),
                "class_name": class_name,
                "created_at": utc_now_iso(),
            }

        @mcp.tool()
        async def onto_link_entities(
            source_id: str,
            relation_type: str,
            target_id: str,
            properties: Optional[dict] = None,
        ) -> dict:
            """在两个本体实体之间建立符合领域规范的关系边"""
            if relation_type not in RELATION_TYPES:
                return {"success": False, "error": f"Unknown relation_type: {relation_type}"}
            await maybe_await(
                self.storage.create_relation(source_id, relation_type, target_id, properties)
            )
            return {"success": True}

        @mcp.tool()
        async def onto_get_task_context(
            task_id: str, include_historical_reflections: bool = True
        ) -> dict:
            """获取指定 Task 的精准上下文子图，包含上游 Spec、契约接口、硬性约束与历史避坑经验"""
            context = await self.extractor.extract(task_id, self.storage)
            output = {
                "task": context.get("task"),
                "plan": context.get("plan"),
                "spec": context.get("spec"),
                "data_models": context.get("data_models", []),
                "contracts": context.get("contracts", []),
                "active_steerings": context.get("active_steerings", []),
            }
            if include_historical_reflections:
                output["reflections"] = context.get("reflections", [])
                output["lessons"] = context.get("lessons", [])
            else:
                output["reflections"] = []
                output["lessons"] = []
            return output

        @mcp.tool()
        async def onto_record_reflection(
            target_node_id: str,
            trigger_event: str,
            root_cause: str,
            lesson_learned: str,
        ) -> dict:
            """当遇到错误、测试失败或纠偏时，生成反思节点并关联到对应 Task/Bug/Spec"""
            reflection_id = await self.reflection.record_reflection(
                target_node_id=target_node_id,
                trigger_event=trigger_event,
                root_cause=root_cause,
                lesson_learned=lesson_learned,
                corrective_strategy="",
                storage=self.storage,
            )
            return {"reflection_id": str(reflection_id)}

        @mcp.tool()
        async def onto_add_steering(
            target_node_id: str,
            guideline: str,
            level: Literal["MANDATORY_HARD", "ADVISORY_SOFT"],
        ) -> dict:
            """为目标实体挂载一条 active Steering 约束（硬性/建议）"""
            if level not in ALLOWED_STEERING_LEVELS:
                return {"success": False, "error": f"Invalid level: {level}"}
            steering_id = await self.steering.add_steering(
                target_node_id=target_node_id,
                guideline=guideline,
                level=level,
                storage=self.storage,
            )
            return {"steering_id": str(steering_id)}

        @mcp.tool()
        async def onto_trace_lineage(
            start_node_id: str,
            direction: Literal["UPSTREAM", "DOWNSTREAM"],
        ) -> dict:
            """从指定实体出发，进行多跳因果全链路溯源或影响面分析"""
            if direction not in ALLOWED_LINEAGE_DIRECTIONS:
                return {"path_nodes": [], "path_edges": [], "error": f"Invalid direction: {direction}"}
            result = await self.lineage.trace_lineage(
                start_node_id=start_node_id,
                direction=direction,
                storage=self.storage,
            )
            return result

        @mcp.tool()
        async def onto_execute_cypher(
            cypher_query: str, params: Optional[dict] = None
        ) -> dict:
            """执行底层原生 Cypher 查询并返回 records 列表"""
            try:
                rows = await maybe_await(
                    self.storage.execute_cypher(cypher_query, params or None)
                )
                return {"records": rows or []}
            except Exception as exc:  # noqa: BLE001 - MCP tool must not crash
                return {"records": [], "error": str(exc)}

        @mcp.tool()
        async def onto_get_blast_radius(file_path: str) -> dict:
            """获取修改某文件或符号后的爆炸半径：直接调用者、间接影响模块、API 契约与必跑测试"""
            guard = ArchitectureGuard(storage=self.storage)
            return guard.get_blast_radius(file_path)

        @mcp.tool()
        async def onto_check_architecture_compliance(strict: bool = True) -> dict:
            """检查当前工作区架构合规性：循环 import、跨层违规调用、未被测试覆盖的核心类"""
            guard = ArchitectureGuard(storage=self.storage)
            return guard.check_architecture_compliance(strict=strict)

        @mcp.tool()
        async def onto_get_smart_context(query_or_symbol: str) -> dict:
            """生成代码重构/生成前的高信噪比全仓图谱上下文（定义、调用、依赖、Spec 文档）"""
            guard = ArchitectureGuard(storage=self.storage)
            return guard.get_smart_context(query_or_symbol, include_graph=True)

    # ------------------------------------------------------------------
    # Run modes
    # ------------------------------------------------------------------
    async def run_stdio_async(self) -> None:
        """Run the MCP server over stdio (for Cursor / Claude Desktop)."""
        if self._backend == "mcpserver":
            await self._mcp.run_stdio_async()
        else:
            runner = getattr(self._mcp, "run_stdio_async", None)
            if runner is not None:
                await runner()
            else:
                await self._mcp.run(transport="stdio")

    async def run_sse_async(self) -> None:
        """Run the MCP server over SSE/HTTP at http://host:port/sse."""
        if self._backend == "mcpserver":
            await self._mcp.run_sse_async(host=self.host, port=self.port)
        else:
            runner = getattr(self._mcp, "run_sse_async", None)
            if runner is not None:
                await runner(host=self.host, port=self.port)
            else:
                await self._mcp.run(transport="sse", host=self.host, port=self.port)

    def sse_app(self) -> Any:
        """Return an ASGI app for HTTP/SSE hosting (uvicorn/gunicorn)."""
        if self._backend == "mcpserver":
            return self._mcp.sse_app(host=self.host)
        app_factory = getattr(self._mcp, "sse_app", None)
        if app_factory is not None:
            return app_factory()
        raise RuntimeError("The installed mcp version does not expose an SSE app factory")

    def run_stdio(self) -> None:
        """Synchronous wrapper around :meth:`run_stdio_async`."""
        asyncio.run(self.run_stdio_async())

    def run_sse(self) -> None:
        """Synchronous wrapper around :meth:`run_sse_async`."""
        asyncio.run(self.run_sse_async())


def main() -> None:
    """CLI entry point: python -m onto_agent.mcp.server [--transport stdio|sse]."""
    parser = argparse.ArgumentParser(description="OntoAgent MCP Server")
    parser.add_argument("--transport", choices=["stdio", "sse"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    server = OntoMCPServer(host=args.host, port=args.port)
    if args.transport == "sse":
        server.run_sse()
    else:
        server.run_stdio()


if __name__ == "__main__":
    main()
