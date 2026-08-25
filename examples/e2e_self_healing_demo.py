#!/usr/bin/env python3
"""Ticket-05 flagship end-to-end self-healing demo for OntoAgent.

This script runs the complete cognitive self-healing scenario described in
``docs/tickets/TICKET_05_FLAGSHIP_E2E_DEMO.md``:

  Act I   - Requirements distillation and Spec_Ready gate (blocked -> passed)
  Act II  - Architecture design and MANDATORY_HARD steering injection
  Act III - Simulated coding defect, Task_Verify failure, Bug + Reflection
  Act IV  - Experience transfer and self-healing success (Task_Verify passed)
  Act V   - 3D topology visualisation check and persisted-data summary

The script only touches the graph database (default: ``.onto_data/kuzu.db``,
override with ``ONTO_DB_PATH`` or ``ONTO_AGENT_DB_PATH``).  It never modifies
``src/``, ``dashboard/``, ``integrations/`` or ``tests/``.

Idempotency
-----------
A small JSON manifest (``ticket05_demo_manifest.json``) is stored next to the
database.  On the next run the previous demo entities are detached and
deleted before a fresh scenario is created, so repeated runs never produce
duplicate demo data or primary-key conflicts.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Coroutine

# When running straight from a source checkout, make ``onto_agent`` importable
# without requiring a pip install.
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

try:
    from onto_agent.engine.context_extractor import ContextSubgraphExtractor
    from onto_agent.engine.steering_engine import SteeringEngine
    from onto_agent.storage.kuzu_store import KuzuGraphStorage
except Exception as exc:  # noqa: BLE001 - show a friendly setup message
    print(f"[FATAL] 无法导入 OntoAgent 组件：{exc}")
    print("请先执行: pip install -e .   (或确保 kuzu / pydantic 已安装且 src 在 PYTHONPATH)")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Terminal colour helpers (ANSI, no extra dependency)
# ---------------------------------------------------------------------------

class C:
    """ANSI SGR colour codes."""

    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"


_USE_COLOR = (
    os.environ.get("NO_COLOR", "") == ""
    and os.environ.get("TERM", "") != "dumb"
    and getattr(sys.stdout, "isatty", lambda: False)()
)


def _paint(text: str, *colors: str) -> str:
    if not _USE_COLOR or not colors:
        return text
    return "".join(colors) + text + C.RESET


def title(text: str) -> None:
    print(_paint("\n" + "=" * 72, C.CYAN, C.BOLD))
    print(_paint(text, C.CYAN, C.BOLD))
    print(_paint("=" * 72, C.CYAN, C.BOLD))


def section(act: str, subtitle: str) -> None:
    print(_paint(f"\n--- {act} | {subtitle} ---", C.MAGENTA, C.BOLD))


def ok(msg: str) -> None:
    print(_paint("[ OK ] ", C.GREEN, C.BOLD) + msg)


def blocked(msg: str) -> None:
    print(_paint("[BLOCK] ", C.YELLOW, C.BOLD) + msg)


def fail(msg: str) -> None:
    print(_paint("[FAIL] ", C.RED, C.BOLD) + msg)


def info(msg: str) -> None:
    print(_paint("[INFO] ", C.BLUE, C.BOLD) + msg)


# ---------------------------------------------------------------------------
# Demo-specific constants
# ---------------------------------------------------------------------------

DEMO_PROJECT_NAME = "E-Commerce Auth Service (OntoAgent Ticket-05 Demo)"
DEMO_IDEA = "为电商平台构建带自愈能力的认证服务，沉淀 Argon2 安全约束与失败反思"
DEMO_FEATURE_TITLE = "安全认证服务（登录 + 密码重置）"
DEMO_SPEC_TITLE = "E-Commerce Auth Service Spec"
DEMO_SPEC_BODY = (
    "# E-Commerce Auth Service Spec\n\n"
    "## 目标\n"
    "实现登录与密码重置能力，密码散列必须通过安全审计。\n\n"
    "## 安全要求\n"
    "- 密码散列必须使用 Argon2id。\n"
    "- 严禁使用 MD5 / SHA1。\n"
)
DEMO_SPEC_VERSION = "1.0.0"
DEMO_STORY = {
    "as_a": "安全审计员",
    "i_want": "系统使用 Argon2 而非 MD5/SHA1 散列密码",
    "so_that": "通过安全审计并避免密码泄露风险",
}
DEMO_SCENARIO = {
    "given": "用户已注册且设置登录密码",
    "when": "系统创建或校验密码散列",
    "then": "必须使用 Argon2id 算法且检测不到 MD5/SHA1",
}
DEMO_PLAN_GOAL = "实现 E-Commerce Auth Service 认证能力（含外部 API POST /auth/login 调用）"
DEMO_PLAN_STRATEGY = "契约先行 + 安全约束注入 + 任务级门禁校验"
DEMO_CONTRACT = {
    "protocol": "HTTP_REST",
    "endpoint": "POST /auth/login",
    "request_schema": {"username": "string", "password": "string"},
    "response_schema": {"token": "string", "expires_in": "integer"},
}
DEMO_DATA_MODEL = {
    "entity_name": "User",
    "schema_definition": "id UUID PK, username String UNIQUE, password_hash String  -- 必须为 Argon2id 散列",
}
DEMO_STEERING_GUIDELINE = "必须使用 Argon2 密码散列，严禁使用 MD5/SHA1"
DEMO_TASK1 = {
    "title": "实现密码校验逻辑",
    "action_type": "code_generation",
    "target_files": ["src/auth/password.py"],
    "status": "running",
}
DEMO_TASK2 = {
    "title": "重构密码重置逻辑",
    "action_type": "refactor",
    "target_files": ["src/auth/password_reset.py"],
    "status": "running",
}

MANIFEST_FILENAME = "ticket05_demo_manifest.json"


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _configure_stdout_utf8() -> None:
    """Make Windows consoles emit UTF-8 instead of the local codepage."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except Exception:  # noqa: BLE001 - best effort only
                pass


def _run(coro: Coroutine[Any, Any, Any]) -> Any:
    """Run an async engine coroutine from the synchronous demo script."""
    return asyncio.run(coro)


def resolve_db_path() -> str:
    """Resolve the Kùzu DB path for the demo.

    Priority matches the dashboard API so the script and the 3D board always
    look at the same database:
        ONTO_DB_PATH > ONTO_AGENT_DB_PATH > <project-root>/.onto_data/kuzu.db
    """
    env_path = os.environ.get("ONTO_DB_PATH") or os.environ.get("ONTO_AGENT_DB_PATH")
    if env_path:
        return str(Path(env_path).resolve())
    return str(ROOT / ".onto_data" / "kuzu.db")


def manifest_path(db_path: str) -> Path:
    return Path(db_path).parent / MANIFEST_FILENAME


def _load_manifest(path: Path) -> list[str]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("node_ids", [])
        return [str(item) for item in data]
    except FileNotFoundError:
        return []
    except Exception:  # noqa: BLE001 - corrupt manifest should not kill the demo
        return []


def _save_manifest(path: Path, node_ids: list[str]) -> None:
    path.write_text(
        json.dumps({"node_ids": node_ids}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def cleanup_previous_run(store: KuzuGraphStorage, path: Path) -> int:
    """Detach-delete every node recorded by the previous demo run."""
    node_ids = _load_manifest(path)
    if not node_ids:
        return 0
    deleted = 0
    for node_id in reversed(node_ids):
        try:
            store.query_cypher("MATCH (n {id: $id}) DETACH DELETE n", {"id": node_id})
            deleted += 1
        except Exception as exc:  # noqa: BLE001 - already-gone nodes are fine
            info(f"清理 {node_id} 时跳过：{exc}")
    try:
        path.unlink(missing_ok=True)
    except Exception:  # noqa: BLE001
        pass
    return deleted


class DemoGraphBuilder:
    """Small stateful helper that tracks created node ids for idempotency."""

    def __init__(self, store: KuzuGraphStorage, manifest: Path) -> None:
        self.store = store
        self.manifest = manifest
        self.node_ids: list[str] = []

    def create(self, class_name: str, properties: dict[str, Any]) -> str:
        node_id = self.store.create_node(class_name, properties)
        self.node_ids.append(node_id)
        _save_manifest(self.manifest, self.node_ids)
        return node_id

    def link(self, source_id: str, rel_type: str, target_id: str) -> None:
        self.store.create_link(source_id, rel_type, target_id)

    def track(self, node_id: str) -> str:
        """Track an engine-generated node id (GateCheck, Bug, Reflection, ...)."""
        node_id = str(node_id)
        if node_id not in self.node_ids:
            self.node_ids.append(node_id)
            _save_manifest(self.manifest, self.node_ids)
        return node_id


# ---------------------------------------------------------------------------
# The five acts
# ---------------------------------------------------------------------------

def act_i_requirements_and_gate(builder: DemoGraphBuilder, engine: SteeringEngine) -> dict[str, str]:
    title("Act I | 需求提炼与规范门禁（Spec_Ready Gate）")
    section("Act I", "创建 Project → Idea → Feature → Spec → UserStory，故意先不创建 AcceptanceScenario")

    project_id = builder.create(
        "Project",
        {"name": DEMO_PROJECT_NAME, "repo_url": "https://github.com/acme/ecommerce-auth"},
    )
    idea_id = builder.create("Idea", {"raw_content": DEMO_IDEA, "source": "user_input"})
    feature_id = builder.create(
        "Feature", {"title": DEMO_FEATURE_TITLE, "priority": "P0", "status": "specifying"}
    )
    spec_id = builder.create(
        "Spec",
        {
            "title": DEMO_SPEC_TITLE,
            "markdown_content": DEMO_SPEC_BODY,
            "version": DEMO_SPEC_VERSION,
            "status": "approved",
        },
    )
    story_id = builder.create("UserStory", DEMO_STORY)

    builder.link(project_id, "HAS_IDEA", idea_id)
    builder.link(project_id, "HAS_FEATURE", feature_id)
    builder.link(feature_id, "FORMALIZED_BY", spec_id)
    builder.link(spec_id, "DEFINES_STORY", story_id)

    info(f"Project    = {project_id}")
    info(f"Spec       = {spec_id}")
    info(f"UserStory  = {story_id}")

    section("Act I", "第一次 GateCheck_Spec_Ready：缺少 AcceptanceScenario，预期被阻断")
    gate = _run(engine.check_gate("Spec_Ready", spec_id))
    builder.track(str(gate.get("gate_check_id", "")))
    print(_paint(json.dumps(gate, ensure_ascii=False, indent=2), C.YELLOW))
    assert gate.get("passed") is False, "首次 Spec_Ready 门禁应被阻断"
    blocked("门禁已阻断：每个 UserStory 必须包含至少 1 个 AcceptanceScenario")

    section("Act I", "补齐 AcceptanceScenario 后再次检查，预期放行")
    scenario_id = builder.create("AcceptanceScenario", DEMO_SCENARIO)
    builder.link(story_id, "CONTAINS_SCENARIO", scenario_id)

    gate = _run(engine.check_gate("Spec_Ready", spec_id))
    builder.track(str(gate.get("gate_check_id", "")))
    print(_paint(json.dumps(gate, ensure_ascii=False, indent=2), C.GREEN))
    assert gate.get("passed") is True, "补齐验收场景后 Spec_Ready 门禁应放行"
    ok("Spec_Ready 门禁已放行，允许生成 Plan")

    return {"project_id": project_id, "spec_id": spec_id, "story_id": story_id}


def act_ii_architecture_and_steering(builder: DemoGraphBuilder, engine: SteeringEngine, spec_id: str) -> dict[str, str]:
    title("Act II | 架构设计与约束注入（Contract + DataModel + MANDATORY_HARD Steering）")
    section("Act II", "创建 Plan → Contract(POST /auth/login) → DataModel(User)")

    plan_id = builder.create(
        "Plan",
        {
            "goal": DEMO_PLAN_GOAL,
            "execution_strategy": DEMO_PLAN_STRATEGY,
            "status": "pending",
        },
    )
    contract_id = builder.create("Contract", DEMO_CONTRACT)
    datamodel_id = builder.create("DataModel", DEMO_DATA_MODEL)

    builder.link(spec_id, "DECOMPOSES_TO", plan_id)
    builder.link(plan_id, "ESTABLISHES_CONTRACT", contract_id)
    builder.link(plan_id, "DEFINES_SCHEMA", datamodel_id)

    info(f"Plan       = {plan_id}")
    info(f"Contract   = {contract_id}  ->  {DEMO_CONTRACT['endpoint']}")
    info(f"DataModel  = {datamodel_id}  ->  {DEMO_DATA_MODEL['entity_name']}")

    section("Act II", "注入 MANDATORY_HARD Steering（Argon2 安全约束）")
    steering_id = _run(
        engine.add_steering(
            target_node_id=plan_id,
            guideline=DEMO_STEERING_GUIDELINE,
            level="MANDATORY_HARD",
        )
    )
    builder.track(steering_id)
    info(f"Steering   = {steering_id}")
    print(_paint(f"    约束内容: {DEMO_STEERING_GUIDELINE}", C.MAGENTA))

    section("Act II", "验证 SteeringEngine.get_active_steerings(plan_id)")
    steerings = _run(engine.get_active_steerings(plan_id))
    assert steerings, "应查询到已注入的 Steering 约束"
    print(_paint(json.dumps(steerings, ensure_ascii=False, indent=2), C.GREEN))
    assert steerings[0].get("guideline") == DEMO_STEERING_GUIDELINE
    ok(f"已查询到 {len(steerings)} 条 active Steering 约束")

    section("Act II", "顺带验证 GateCheck_Plan_Ready（外部 API 计划已声明 Contract）")
    plan_gate = _run(engine.check_gate("Plan_Ready", plan_id))
    builder.track(str(plan_gate.get("gate_check_id", "")))
    print(_paint(json.dumps(plan_gate, ensure_ascii=False, indent=2), C.GREEN))
    assert plan_gate.get("passed") is True, "外部 API 计划已声明 Contract，Plan_Ready 应通过"

    return {
        "plan_id": plan_id,
        "contract_id": contract_id,
        "datamodel_id": datamodel_id,
        "steering_id": steering_id,
    }


def act_iii_bug_and_reflection(
    builder: DemoGraphBuilder,
    engine: SteeringEngine,
    plan_id: str,
    steering_id: str,
) -> dict[str, str]:
    title("Act III | 模拟编码缺陷与因果反思（Bug + Reflection Loop）")
    section("Act III", "创建 Task 1（实现密码校验逻辑）与安全审计 TestCase")

    task1_id = builder.create("Task", DEMO_TASK1)
    tc1_id = builder.create(
        "TestCase",
        {
            "name": "密码散列安全审计：必须使用 Argon2，禁止 MD5/SHA1",
            "steps": "调用密码校验逻辑，读取用户密码散列并识别散列算法",
            "expected_output": "检测到 Argon2id 散列，且不存在 MD5/SHA1 输出",
        },
    )
    tr1_fail_id = builder.create(
        "TestRun",
        {
            "outcome": "FAIL",
            "duration_ms": 812,
            "stdout_log": "[SECURITY AUDIT] FAIL - 检测到已废弃的 MD5 散列算法，预期 Argon2id",
        },
    )

    builder.link(plan_id, "BREAKS_DOWN_INTO", task1_id)
    builder.link(task1_id, "GOVERNED_BY", steering_id)
    builder.link(task1_id, "VALIDATED_BY", tc1_id)
    builder.link(tc1_id, "EXECUTED_IN", tr1_fail_id)

    info(f"Task 1     = {task1_id}")
    info(f"TestCase 1 = {tc1_id}")
    info(f"TestRun 1  = {tr1_fail_id}  ->  FAIL")

    section("Act III", "模拟 Agent 上下文遗忘，使用了废弃的 MD5/SHA1 密码散列")
    print(_paint("    Agent 行为：由于上下文窗口丢失 Steering 约束，调用了旧密码库。", C.RED))
    print(_paint("    测试结果：TestRun outcome == FAIL。", C.RED))

    section("Act III", "GateCheck_Task_Verify 预期失败，引擎自动产生 Bug 与 Reflection")
    gate = _run(engine.check_gate("Task_Verify", task1_id))
    for generated_id in (
        str(gate.get("gate_check_id", "")),
        str(gate.get("bug_id", "")),
        str(gate.get("reflection_id", "")),
    ):
        if generated_id:
            builder.track(generated_id)
    print(_paint(json.dumps(gate, ensure_ascii=False, indent=2), C.RED))
    assert gate.get("passed") is False, "Task_Verify 门禁应失败（只有 FAIL TestRun）"
    bug_id = str(gate.get("bug_id", ""))
    reflection_id = str(gate.get("reflection_id", ""))
    assert bug_id and reflection_id, "引擎应自动生成 Bug 与 Reflection"

    # Enrich the engine-generated Reflection with the domain-specific lesson
    # from the ticket script.
    builder.store.update_node(
        reflection_id,
        {
            "trigger_event": "Task 1 安全审计失败：密码校验使用 MD5/SHA1",
            "root_cause": "编码时未注入 Argon2 硬约束，上下文遗忘导致调用废弃散列库",
            "lesson_learned": "遗漏 Argon2 约束，导致安全审计失败",
            "corrective_strategy": "后续所有密码散列/校验任务必须注入并使用 Argon2id，严禁 MD5/SHA1",
        },
    )
    builder.store.update_node(task1_id, {"status": "failed"})
    info(f"Bug        = {bug_id}")
    info(f"Reflection = {reflection_id}")

    # Verify the automatic graph edges.
    bug_links = builder.store.get_links(source_id=task1_id, rel_type="PRODUCES_BUG")
    crit_links_task = builder.store.get_links(source_id=task1_id, rel_type="CRITIQUED_BY")
    crit_links_bug = builder.store.get_links(source_id=bug_id, rel_type="CRITIQUED_BY")
    assert any(link["target_id"] == bug_id for link in bug_links), "缺少 (Task1)-[:PRODUCES_BUG]->(Bug)"
    assert any(link["target_id"] == reflection_id for link in crit_links_task), "缺少 (Task1)-[:CRITIQUED_BY]->(Reflection)"
    assert any(link["target_id"] == reflection_id for link in crit_links_bug), "缺少 (Bug)-[:CRITIQUED_BY]->(Reflection)"
    ok("已自动建立 (Task1)-[:PRODUCES_BUG]->(Bug) 与 (Task1/Bug)-[:CRITIQUED_BY]->(Reflection)")

    return {"task1_id": task1_id, "bug_id": bug_id, "reflection_id": reflection_id}


def act_iv_knowledge_retrieval_and_self_healing(
    builder: DemoGraphBuilder,
    engine: SteeringEngine,
    plan_id: str,
    steering_id: str,
    reflection_id: str,
) -> dict[str, str]:
    title("Act IV | 经验传承与自愈成功（Context Recall + Argon2 PASS）")
    section("Act IV", "创建 Task 2（重构密码重置逻辑）并挂载前置 Steering / Reflection")

    task2_id = builder.create("Task", DEMO_TASK2)
    builder.link(plan_id, "BREAKS_DOWN_INTO", task2_id)
    builder.link(task2_id, "GOVERNED_BY", steering_id)
    # 经验传承：把 Task 1 的 Reflection 挂到 Task 2 上，使子图抽取可召回前置教训。
    builder.link(task2_id, "CRITIQUED_BY", reflection_id)
    info(f"Task 2 = {task2_id}")

    section("Act IV", "ContextSubgraphExtractor 提取 Task 2 上下文（Markdown）")
    extractor = ContextSubgraphExtractor(builder.store)
    context = _run(extractor.extract(task2_id))
    markdown = extractor.to_markdown(context)

    # Highlight the safety-critical recall lines.
    for line in markdown.splitlines():
        if "Argon2" in line or "MD5" in line or "Reflection" in line or "Steering" in line:
            print(_paint(line, C.GREEN if "Argon2" in line else C.CYAN, C.BOLD))
        elif line.startswith("#") or line.startswith("###"):
            print(_paint(line, C.WHITE, C.BOLD))
        else:
            print(_paint(line, C.DIM))

    assert "Argon2" in markdown, "Task 2 上下文应召回 Argon2 Steering"
    assert "遗漏 Argon2 约束，导致安全审计失败" in markdown, "Task 2 上下文应召回 Task 1 的 Reflection"
    assert any(s.get("id") == steering_id for s in context.get("active_steerings", [])), "结构化上下文中应包含 Steering"
    assert any(r.get("id") == reflection_id for r in context.get("reflections", [])), "结构化上下文中应包含 Reflection"
    ok("子图上下文成功召回 Steering（Argon2）与前置 Reflection（遗漏 Argon2 教训）")

    section("Act IV", "Agent 感知约束与经验，采用 Argon2id 重写密码重置逻辑")
    print(_paint("    Agent 行为：读取上下文后主动选择 Argon2id 实现，拒绝 MD5/SHA1。", C.GREEN))

    tc2_id = builder.create(
        "TestCase",
        {
            "name": "密码重置安全回归：必须使用 Argon2id 且拒绝 MD5/SHA1",
            "steps": "触发密码重置流程，检查新散列算法并扫描旧算法残留",
            "expected_output": "生成 Argon2id 散列；MD5/SHA1 被安全策略拒绝",
        },
    )
    tr2_pass_id = builder.create(
        "TestRun",
        {
            "outcome": "PASS",
            "duration_ms": 321,
            "stdout_log": "[SECURITY AUDIT] PASS - 使用 Argon2id 散列，未检测到 MD5/SHA1",
        },
    )
    builder.link(task2_id, "VALIDATED_BY", tc2_id)
    builder.link(tc2_id, "EXECUTED_IN", tr2_pass_id)

    section("Act IV", "GateCheck_Task_Verify 再次校验，预期通过")
    gate = _run(engine.check_gate("Task_Verify", task2_id))
    builder.track(str(gate.get("gate_check_id", "")))
    print(_paint(json.dumps(gate, ensure_ascii=False, indent=2), C.GREEN))
    assert gate.get("passed") is True, "存在 PASS TestRun 后 Task_Verify 门禁应通过"
    builder.store.update_node(task2_id, {"status": "success"})
    ok("Task 2 自愈成功：TestRun PASS，Task_Verify 门禁放行")

    return {"task2_id": task2_id, "tc2_id": tc2_id, "tr2_pass_id": tr2_pass_id}


def act_v_visualization_check(store: KuzuGraphStorage, db_path: str, started_at: float) -> None:
    title("Act V | 3D 拓扑可视化检验与落盘确认")
    section("Act V", "节点 / 关系 统计")

    node_rows = store.query_cypher("MATCH (n) RETURN count(n) AS cnt")
    rel_rows = store.query_cypher("MATCH (n)-[r]->(m) RETURN count(r) AS cnt")
    node_count = int(node_rows[0].get("cnt", 0)) if node_rows else 0
    rel_count = int(rel_rows[0].get("cnt", 0)) if rel_rows else 0

    print(_paint(f"    节点总数: {node_count}", C.CYAN, C.BOLD))
    print(_paint(f"    关系总数: {rel_count}", C.CYAN, C.BOLD))

    class_rows = store.query_cypher(
        "MATCH (n) WITH label(n) AS class, count(*) AS cnt RETURN class, cnt ORDER BY class"
    )
    if class_rows:
        print(_paint("    分类统计:", C.CYAN))
        for row in class_rows:
            print(_paint(f"      - {row.get('class')}: {row.get('cnt')}", C.DIM))

    elapsed = time.perf_counter() - started_at
    print(_paint(f"    耗时: {elapsed:.2f}s", C.CYAN))

    section("Act V", "落盘确认")
    ok(f"数据已落盘: {db_path}")
    ok("看板访问地址: http://127.0.0.1:8000")
    print(_paint("    提示: 运行 `python dashboard/api_server.py` 后刷新浏览器，", C.DIM))
    print(_paint("    在 3D 星系图上可通过分类筛选观察 Project→Spec→Plan→Task→Bug/Reflection 链路。", C.DIM))


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> int:
    _configure_stdout_utf8()
    started_at = time.perf_counter()

    db_path = resolve_db_path()
    manifest = manifest_path(db_path)
    info(f"Kùzu DB 路径: {db_path}")
    info(f"幂等清单文件: {manifest}")

    store = KuzuGraphStorage(db_path)
    try:
        store.initialize_schema()

        cleaned = cleanup_previous_run(store, manifest)
        if cleaned:
            ok(f"检测到上一轮演示数据，已清理 {cleaned} 个旧实体节点，本轮将重建全新拓扑")
        else:
            info("未发现上一轮演示数据，开始构建全新拓扑")

        engine = SteeringEngine(store)
        builder = DemoGraphBuilder(store, manifest)

        act_i = act_i_requirements_and_gate(builder, engine)
        act_ii = act_ii_architecture_and_steering(builder, engine, act_i["spec_id"])
        act_iii = act_iii_bug_and_reflection(
            builder, engine, act_ii["plan_id"], act_ii["steering_id"]
        )
        act_iv = act_iv_knowledge_retrieval_and_self_healing(
            builder,
            engine,
            act_ii["plan_id"],
            act_ii["steering_id"],
            act_iii["reflection_id"],
        )
        act_v_visualization_check(store, db_path, started_at)

        _save_manifest(manifest, builder.node_ids)
        ok(f"本轮共创建 {len(builder.node_ids)} 个实体节点，已写入幂等清单（下次运行自动清理）")
        return 0
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
