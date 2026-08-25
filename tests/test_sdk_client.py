"""Tests for Ticket-04: high-level fluent Python SDK client."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

pytest.importorskip("kuzu")

import onto_agent  # noqa: E402
from onto_agent.client import (  # noqa: E402
    AsyncOntoClient,
    EntityView,
    GateCheckResult,
    OntoClient,
    TaskSession,
)
from onto_agent.storage.kuzu_store import KuzuGraphStorage  # noqa: E402


def test_ontoclient_initialization_and_task_crud(tmp_path: Path) -> None:
    """OntoClient initialises with a Kùzu DB and tasks CRUD works."""
    db_path = tmp_path / "kuzu.db"
    client = OntoClient(db_path=str(db_path))
    try:
        assert isinstance(client.storage, KuzuGraphStorage)
        assert client.storage.db_path == str(db_path)

        task = client.tasks.create(title="实现用户注册逻辑", action_type="implement")
        assert isinstance(task, EntityView)
        assert task.id.startswith("task_")
        uuid_suffix = task.id[len("task_"):]
        assert len(uuid_suffix) == 36
        assert task.class_name == "Task"
        assert task.title == "实现用户注册逻辑"
        # The fluent alias "implement" is normalised to the SPEC enum value.
        assert task.action_type == "code_generation"
        assert task.status == "todo"
        assert task.target_files == []

        got = client.tasks.get(task.id)
        assert got is not None
        assert got.id == task.id

        assert [t.id for t in client.tasks.list()] == [task.id]

        updated = client.tasks.update(task.id, status="running")
        assert updated.status == "running"
        assert updated.title == "实现用户注册逻辑"

        client.tasks.delete(task.id)
        assert client.tasks.get(task.id) is None
    finally:
        client.close()


def test_specs_create_and_link_accepts_entity_views(tmp_path: Path) -> None:
    """client.specs.create + client.link work with EntityView objects."""
    client = OntoClient(db_path=str(tmp_path / "kuzu.db"))
    try:
        spec = client.specs.create(
            title="Auth Spec",
            markdown_content="# Auth",
            version="1.0.0",
            status="approved",
        )
        plan = client.plans.create(
            goal="Implement JWT auth middleware",
            execution_strategy="API first",
        )
        task = client.tasks.create(
            title="Implement JWT middleware",
            action_type="code_generation",
            target_files=["src/auth.py"],
        )

        assert spec.class_name == "Spec"
        assert spec.version == "1.0.0"
        assert spec.status == "approved"
        assert plan.class_name == "Plan"
        assert task.class_name == "Task"

        link1 = client.link(spec, "DECOMPOSES_TO", plan)
        assert link1["source_id"] == spec.id
        assert link1["relation_type"] == "DECOMPOSES_TO"
        assert link1["target_id"] == plan.id

        client.link(plan, "BREAKS_DOWN_INTO", task)

        links = client.storage.get_links(source_id=spec.id)
        assert len(links) == 1
        assert links[0]["rel_type"] == "DECOMPOSES_TO"
        assert links[0]["target_id"] == plan.id

        fetched_spec = client.specs.get(spec.id)
        assert fetched_spec is not None
        assert fetched_spec.id == spec.id
        assert fetched_spec.markdown_content == "# Auth"
    finally:
        client.close()


def test_task_session_context_gates_and_reflection(tmp_path: Path) -> None:
    """TaskSession extracts 2-hop Markdown, checks gates and records reflection."""
    client = OntoClient(db_path=str(tmp_path / "kuzu.db"))
    try:
        spec = client.specs.create(
            title="支付网关规范",
            markdown_content="所有支付接口必须验签。",
            version="2.0.0",
            status="approved",
        )
        plan = client.plans.create(
            goal="对接第三方支付 API",
            execution_strategy="HTTP API 优先",
        )
        task = client.tasks.create(
            title="实现支付回调接口",
            action_type="code_generation",
            target_files=["src/payment/callback.py"],
            status="running",
        )
        contract = client.create_node(
            "Contract",
            {
                "protocol": "HTTP_REST",
                "endpoint": "/api/pay/callback",
                "request_schema": {"order_id": "string"},
                "response_schema": {"ok": "bool"},
            },
        )
        steering = client.steerings.create(
            guideline="禁止在日志中记录支付金额",
            level="MANDATORY_HARD",
            active=True,
        )

        client.link(spec, "DECOMPOSES_TO", plan)
        client.link(plan, "BREAKS_DOWN_INTO", task)
        client.link(plan, "ESTABLISHES_CONTRACT", contract)
        client.link(task, "GOVERNED_BY", steering)

        with client.task_session(task.id) as sess:
            assert isinstance(sess, TaskSession)

            ctx = sess.get_context()
            assert isinstance(ctx, str)
            assert "# Task Context" in ctx
            assert "实现支付回调接口" in ctx
            assert "支付网关规范" in ctx
            assert "禁止在日志中记录支付金额" in ctx

            gate = sess.check_gates()
            assert isinstance(gate, GateCheckResult)
            assert gate.passed is False
            assert isinstance(gate.violations, list)
            assert len(gate.violations) >= 1

            reflection = sess.record_reflection(
                trigger_event="DB Connection Pool Exhausted",
                root_cause="Missing context manager in session",
                lesson_learned="Always close DB session in finally block",
            )
            assert isinstance(reflection, EntityView)
            assert reflection.class_name == "Reflection"
            assert reflection.lesson_learned == "Always close DB session in finally block"

        # Reflection is durable and linked by CRITIQUED_BY from the Task.
        ref_node = client.get_node(reflection.id)
        assert ref_node is not None
        assert ref_node.class_name == "Reflection"

        crit_links = client.storage.get_links(source_id=task.id, rel_type="CRITIQUED_BY")
        assert any(link["target_id"] == reflection.id for link in crit_links)
    finally:
        client.close()


def test_async_ontoclient_basic_calls(tmp_path: Path) -> None:
    """AsyncOntoClient mirrors the sync SDK with awaitable CRUD/session APIs."""
    async def scenario() -> None:
        client = AsyncOntoClient(db_path=str(tmp_path / "async.db"))
        try:
            task = await client.tasks.create(title="异步任务", action_type="refactor")
            assert task.id.startswith("task_")
            assert task.title == "异步任务"

            got = await client.tasks.get(task.id)
            assert got is not None
            assert got.id == task.id

            plan = await client.plans.create(goal="重构模块结构")
            await client.link(plan, "BREAKS_DOWN_INTO", task)

            listed = await client.tasks.list()
            assert [t.id for t in listed] == [task.id]

            async with client.task_session(task.id) as sess:
                ctx = await sess.get_context()
                assert "# Task Context" in ctx
                assert "异步任务" in ctx

                gate = await sess.check_gates()
                assert isinstance(gate, GateCheckResult)
                assert gate.passed is False
                assert isinstance(gate.violations, list)

                reflection = await sess.record_reflection(
                    trigger_event="async test failed",
                    root_cause="missing await",
                    lesson_learned="await every async call",
                )
                assert reflection.class_name == "Reflection"

            node = await client.get_node(reflection.id)
            assert node is not None
            assert node.class_name == "Reflection"
        finally:
            await client.close()

    asyncio.run(scenario())


def test_package_root_exports_sdk_clients() -> None:
    """``onto_agent.__init__`` appends OntoClient/AsyncOntoClient exports."""
    assert onto_agent.__version__ == "1.0.0"
    assert onto_agent.OntoClient is OntoClient
    assert onto_agent.AsyncOntoClient is AsyncOntoClient
