"""SteeringEngine: constraint injection and SPEC 5.1 gate checks."""

from __future__ import annotations

from typing import Any

from ._utils import as_list, maybe_await, normalize_node
from .reflection_engine import ReflectionEngine


class SteeringEngine:
    """Query active Steering constraints and evaluate cognitive gate rules.

    Gate rules follow SPEC 5.1:
    * GateCheck_Spec_Ready  -- Spec must have >=1 UserStory and every
      UserStory must have >=1 AcceptanceScenario.  Failure blocks Plan
      generation.
    * GateCheck_Plan_Ready  -- A Plan that involves external API calls must
      define >=1 Contract.  Failure creates a ComplianceViolation.
    * GateCheck_Task_Verify -- A Task can only move to success when a
      TestRun with outcome == 'PASS' exists.  Failure creates a Bug and a
      Reflection mounted on the Task/Bug.
    """

    SPEC_READY = "GateCheck_Spec_Ready"
    PLAN_READY = "GateCheck_Plan_Ready"
    TASK_VERIFY = "GateCheck_Task_Verify"

    SPEC_STORIES_QUERY = """
MATCH (s:Spec {id: $spec_id})-[:DEFINES_STORY]->(us:UserStory)
OPTIONAL MATCH (us)-[:CONTAINS_SCENARIO]->(ac:AcceptanceScenario)
RETURN s, us, collect(DISTINCT ac) as scenarios
"""

    PLAN_CONTRACTS_QUERY = """
MATCH (p:Plan {id: $plan_id})
OPTIONAL MATCH (p)-[:ESTABLISHES_CONTRACT]->(c:Contract)
RETURN p, collect(DISTINCT c) as contracts
"""

    TASK_RUNS_QUERY = """
MATCH (t:Task {id: $task_id})
OPTIONAL MATCH (t)-[:VALIDATED_BY]->(tc:TestCase)-[:EXECUTED_IN]->(tr:TestRun)
RETURN t, collect(DISTINCT tr) as test_runs
"""

    TASK_RUNS_VERIFIED_BY_QUERY = """
MATCH (t:Task {id: $task_id})
OPTIONAL MATCH (t)-[:VERIFIED_BY]->(tc:TestCase)-[:EXECUTED_IN]->(tr:TestRun)
RETURN t, collect(DISTINCT tr) as test_runs
"""

    ACTIVE_STEERING_QUERY = """
MATCH (n {id: $target_id})-[:GOVERNED_BY]->(st:Steering {active: true})
RETURN st
"""

    def __init__(self, storage: Any = None, reflection_engine: ReflectionEngine | None = None) -> None:
        self.storage = storage
        self.reflection_engine = reflection_engine or ReflectionEngine(storage)

    # ------------------------------------------------------------------
    # Constraint injection
    # ------------------------------------------------------------------
    async def get_active_steerings(self, target_id: str, storage: Any = None) -> list[dict[str, Any]]:
        """Return active Steering nodes linked to ``target_id`` by GOVERNED_BY."""
        store = storage or self.storage
        if store is None:
            raise ValueError("SteeringEngine.get_active_steerings() requires storage")
        result = store.execute_cypher(self.ACTIVE_STEERING_QUERY, {"target_id": target_id})
        rows = await maybe_await(result)
        steerings: list[dict[str, Any]] = []
        for row in rows or []:
            if not isinstance(row, dict):
                continue
            node = normalize_node(row.get("st"), default_class="Steering")
            if node and not any(n.get("id") == node.get("id") for n in steerings):
                steerings.append(node)
        return steerings

    async def inject_steering_prompt(self, target_id: str, storage: Any = None) -> str:
        """Build a Markdown steering prompt block for prompt injection."""
        steerings = await self.get_active_steerings(target_id, storage)
        if not steerings:
            return "_No active steering constraints._\n"
        lines = ["## Active Steering Constraints", ""]
        for item in steerings:
            lines.append(f"- **[{item.get('level', 'ADVISORY_SOFT')}]** {item.get('guideline', '')}")
        lines.append("")
        return "\n".join(lines)

    async def add_steering(
        self,
        target_node_id: str,
        guideline: str,
        level: str = "MANDATORY_HARD",
        storage: Any = None,
    ) -> str:
        """Create an active Steering node and link it via GOVERNED_BY."""
        if level not in ("MANDATORY_HARD", "ADVISORY_SOFT"):
            raise ValueError("level must be MANDATORY_HARD or ADVISORY_SOFT")
        store = storage or self.storage
        if store is None:
            raise ValueError("SteeringEngine.add_steering() requires storage")
        result = store.create_node(
            "Steering", {"guideline": guideline, "level": level, "active": True}
        )
        steering_id = await maybe_await(result)
        link_result = store.create_relation(target_node_id, "GOVERNED_BY", steering_id)
        await maybe_await(link_result)
        return str(steering_id)

    # ------------------------------------------------------------------
    # Gate checks
    # ------------------------------------------------------------------
    async def check_gate(self, rule_name: str, target_id: str, storage: Any = None) -> dict[str, Any]:
        """Run a SPEC 5.1 gate check and persist the GateCheck result node.

        Returns a dict with at least ``rule_name``, ``passed`` and ``reason``.
        On failure the side effects follow the corresponding SPEC rule
        (ComplianceViolation for Plan_Ready, Bug + Reflection for
        Task_Verify).
        """
        store = storage or self.storage
        if store is None:
            raise ValueError("SteeringEngine.check_gate() requires storage")

        rule = rule_name if rule_name.startswith("GateCheck_") else f"GateCheck_{rule_name}"
        if rule == self.SPEC_READY:
            return await self._check_spec_ready(store, target_id)
        if rule == self.PLAN_READY:
            return await self._check_plan_ready(store, target_id)
        if rule == self.TASK_VERIFY:
            return await self._check_task_verify(store, target_id)
        raise ValueError(f"Unknown gate rule: {rule_name}")

    async def _create_gatecheck(self, store: Any, rule_name: str, passed: bool, reason: str) -> str:
        result = store.create_node(
            "GateCheck", {"rule_name": rule_name, "passed": passed, "reason": reason}
        )
        return str(await maybe_await(result))

    async def _check_spec_ready(self, store: Any, spec_id: str) -> dict[str, Any]:
        result = store.execute_cypher(self.SPEC_STORIES_QUERY, {"spec_id": spec_id})
        rows = await maybe_await(result)
        rows = rows or []

        if not rows:
            reason = (
                "Spec 必须至少关联 1 个 UserStory，当前 Spec 未通过 DEFINES_STORY "
                "关联任何 UserStory。"
            )
            gate_id = await self._create_gatecheck(store, self.SPEC_READY, False, reason)
            return {
                "rule_name": self.SPEC_READY,
                "passed": False,
                "reason": reason,
                "target_node_id": spec_id,
                "gate_check_id": gate_id,
                "blocked_action": "Plan 生成已被阻止",
            }

        missing: list[str] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            story = normalize_node(row.get("us"), default_class="UserStory")
            scenarios = as_list(row.get("scenarios"))
            if not scenarios:
                story_id = (story or {}).get("id", "?")
                missing.append(str(story_id))

        if missing:
            reason = (
                "Spec 的每个 UserStory 都必须包含至少 1 个 AcceptanceScenario；"
                f"以下 UserStory 缺少 AcceptanceScenario: {', '.join(missing)}。"
            )
            gate_id = await self._create_gatecheck(store, self.SPEC_READY, False, reason)
            return {
                "rule_name": self.SPEC_READY,
                "passed": False,
                "reason": reason,
                "target_node_id": spec_id,
                "gate_check_id": gate_id,
                "blocked_action": "Plan 生成已被阻止",
                "violating_story_ids": missing,
            }

        reason = "Spec 已关联至少 1 个 UserStory，且每个 UserStory 都包含 AcceptanceScenario。"
        gate_id = await self._create_gatecheck(store, self.SPEC_READY, True, reason)
        return {
            "rule_name": self.SPEC_READY,
            "passed": True,
            "reason": reason,
            "target_node_id": spec_id,
            "gate_check_id": gate_id,
        }

    async def _check_plan_ready(self, store: Any, plan_id: str) -> dict[str, Any]:
        result = store.execute_cypher(self.PLAN_CONTRACTS_QUERY, {"plan_id": plan_id})
        rows = await maybe_await(result)
        rows = rows or []

        if not rows:
            reason = f"未找到 Plan: {plan_id}"
            gate_id = await self._create_gatecheck(store, self.PLAN_READY, False, reason)
            return {
                "rule_name": self.PLAN_READY,
                "passed": False,
                "reason": reason,
                "target_node_id": plan_id,
                "gate_check_id": gate_id,
            }

        plan = normalize_node(rows[0].get("p"), default_class="Plan") if isinstance(rows[0], dict) else None
        contracts: list[dict[str, Any]] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            for item in as_list(row.get("contracts")):
                node = normalize_node(item, default_class="Contract")
                if node and not any(n.get("id") == node.get("id") for n in contracts):
                    contracts.append(node)

        if not self._plan_requires_contract(plan):
            reason = "Plan 不涉及外部 API 调用，无需强制 Contract。"
            gate_id = await self._create_gatecheck(store, self.PLAN_READY, True, reason)
            return {
                "rule_name": self.PLAN_READY,
                "passed": True,
                "reason": reason,
                "target_node_id": plan_id,
                "gate_check_id": gate_id,
            }

        if contracts:
            reason = f"Plan 已显式定义 {len(contracts)} 个 Contract。"
            gate_id = await self._create_gatecheck(store, self.PLAN_READY, True, reason)
            return {
                "rule_name": self.PLAN_READY,
                "passed": True,
                "reason": reason,
                "target_node_id": plan_id,
                "gate_check_id": gate_id,
                "contract_ids": [c.get("id") for c in contracts],
            }

        reason = "涉及外部 API 调用的 Plan 必须显式定义至少 1 个 Contract，但当前未定义任何 Contract。"
        gate_id = await self._create_gatecheck(store, self.PLAN_READY, False, reason)
        result = store.create_node(
            "ComplianceViolation",
            {
                "policy_name": self.PLAN_READY,
                "severity": "MAJOR",
                "violation_detail": reason,
            },
        )
        violation_id = str(await maybe_await(result))
        link_result = store.create_relation(gate_id, "DETECTS_VIOLATION", violation_id)
        await maybe_await(link_result)
        return {
            "rule_name": self.PLAN_READY,
            "passed": False,
            "reason": reason,
            "target_node_id": plan_id,
            "gate_check_id": gate_id,
            "violation_id": violation_id,
        }

    @staticmethod
    def _plan_requires_contract(plan: dict[str, Any] | None) -> bool:
        if not plan:
            return False
        explicit = plan.get("requires_external_api")
        if isinstance(explicit, str):
            explicit = explicit.strip().lower() in ("true", "1", "yes", "y")
        if explicit:
            return True
        text = " ".join(str(v) for v in plan.values() if isinstance(v, str)).lower()
        markers = ("api", "external", "http://", "https://", "rest", "grpc", "remote call", "third-party")
        return any(marker in text for marker in markers)

    async def _check_task_verify(self, store: Any, task_id: str) -> dict[str, Any]:
        result = store.execute_cypher(self.TASK_RUNS_QUERY, {"task_id": task_id})
        rows = await maybe_await(result)
        rows = rows or []
        test_runs: list[dict[str, Any]] = []
        task: dict[str, Any] | None = None
        for row in rows:
            if not isinstance(row, dict):
                continue
            if task is None and row.get("t") is not None:
                task = normalize_node(row.get("t"), default_class="Task")
            for item in as_list(row.get("test_runs")):
                node = normalize_node(item, default_class="TestRun")
                if node and not any(n.get("id") == node.get("id") for n in test_runs):
                    test_runs.append(node)

        # SPEC 2.2 defines VALIDATED_BY as the canonical edge. docs/03 also
        # mentions VERIFIED_BY, but not every graph schema creates that table.
        # Only fall back to VERIFIED_BY when the underlying backend supports it.
        if not test_runs:
            try:
                result2 = store.execute_cypher(self.TASK_RUNS_VERIFIED_BY_QUERY, {"task_id": task_id})
                rows2 = await maybe_await(result2)
                for row in rows2 or []:
                    if not isinstance(row, dict):
                        continue
                    if task is None and row.get("t") is not None:
                        task = normalize_node(row.get("t"), default_class="Task")
                    for item in as_list(row.get("test_runs")):
                        node = normalize_node(item, default_class="TestRun")
                        if node and not any(n.get("id") == node.get("id") for n in test_runs):
                            test_runs.append(node)
            except Exception:
                # VERIFIED_BY is not a SPEC 2.2 relation; skip when unsupported.
                pass

        if task is None and not rows:
            reason = f"未找到 Task: {task_id}"
            gate_id = await self._create_gatecheck(store, self.TASK_VERIFY, False, reason)
            return {
                "rule_name": self.TASK_VERIFY,
                "passed": False,
                "reason": reason,
                "target_node_id": task_id,
                "gate_check_id": gate_id,
            }

        passed_run = next((r for r in test_runs if str(r.get("outcome", "")).upper() == "PASS"), None)
        if passed_run is not None:
            reason = "Task 存在 outcome == 'PASS' 的 TestRun，允许交付。"
            gate_id = await self._create_gatecheck(store, self.TASK_VERIFY, True, reason)
            return {
                "rule_name": self.TASK_VERIFY,
                "passed": True,
                "reason": reason,
                "target_node_id": task_id,
                "gate_check_id": gate_id,
                "passing_test_run_id": passed_run.get("id"),
            }

        reason = "Task 交付门禁未通过：Task 状态变更为 success 前必须存在 outcome == 'PASS' 的 TestRun。"
        gate_id = await self._create_gatecheck(store, self.TASK_VERIFY, False, reason)

        bug_result = store.create_node(
            "Bug",
            {
                "title": f"GateCheck_Task_Verify failed for task {task_id}",
                "root_cause": reason,
                "severity": "BLOCKER",
                "status": "open",
            },
        )
        bug_id = str(await maybe_await(bug_result))
        link_bug = store.create_relation(task_id, "PRODUCES_BUG", bug_id)
        await maybe_await(link_bug)

        reflection_id = await self.reflection_engine.record_reflection(
            target_node_id=task_id,
            trigger_event=reason,
            root_cause="Task 在缺少 PASS TestRun 的情况下尝试进入 success 状态",
            lesson_learned="将 Task 状态置为 success 前，必须先补充 outcome == 'PASS' 的 TestRun。",
            corrective_strategy="补跑测试套件并确认存在 PASS TestRun 后再变更 Task 状态。",
            storage=store,
        )
        # Also mount the reflection on the generated Bug for direct attribution.
        link_reflection = store.create_relation(bug_id, "CRITIQUED_BY", reflection_id)
        await maybe_await(link_reflection)

        return {
            "rule_name": self.TASK_VERIFY,
            "passed": False,
            "reason": reason,
            "target_node_id": task_id,
            "gate_check_id": gate_id,
            "bug_id": bug_id,
            "reflection_id": reflection_id,
        }
