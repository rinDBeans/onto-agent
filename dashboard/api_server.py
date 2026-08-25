"""
OntoAgent dashboard topology API.

Run with:
    python api_server.py

Endpoints:
    GET /api/health
    GET /api/schema
    GET /api/topology
    GET /api/topology/version

Data sources:
    * ``live_kuzu``  - real nodes/edges read from ``.onto_data/kuzu.db``
    * ``mock_demo``  - deterministic demo topology generated in-memory
"""

from __future__ import annotations

import os
import random
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Allow ``python dashboard/api_server.py`` to import the ``onto_agent``
# package without requiring a pip-installed wheel.
_SRC = Path(__file__).resolve().parents[1] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from onto_agent.storage.kuzu_store import KuzuGraphStorage  # noqa: E402

LAYER_NAMES = [
    "Project / Idea / Feature",
    "Spec / Reports / GateCheck",
    "Plan / Contract / ADR / DataModel",
    "Task / Checklist / Bug / TestCase",
    "TestRun / JenkinsBuild / Logs / Metrics",
]

SCHEMA_LAYERS = [
    {"layer": 1, "name": LAYER_NAMES[0], "classes": ["Project", "Idea", "Feature"]},
    {"layer": 2, "name": LAYER_NAMES[1], "classes": ["Spec", "AnalysisReport", "ArchiveReport", "UserStory", "AcceptanceScenario", "ClarifyQuestion", "GateCheck", "ComplianceViolation"]},
    {"layer": 3, "name": LAYER_NAMES[2], "classes": ["Plan", "Contract", "ADR", "DataModel"]},
    {"layer": 4, "name": LAYER_NAMES[3], "classes": ["Task", "Checklist", "ChecklistItem", "Bug", "TestCase", "TestSuite", "Steering", "Reflection"]},
    {"layer": 5, "name": LAYER_NAMES[4], "classes": ["TestRun", "JenkinsJob", "JenkinsBuild", "JenkinsBuildLog", "ServiceLog", "ExecutionLog", "Measurement", "Metric", "Dimension"]},
]

SCHEMA_RELATIONS = [
    ("Project", "Idea", "HAS_IDEA"),
    ("Project", "Feature", "HAS_FEATURE"),
    ("Feature", "Spec", "FORMALIZED_BY"),
    ("Spec", "Plan", "DECOMPOSES_TO"),
    ("Plan", "Task", "BREAKS_DOWN_INTO"),
    ("Plan", "DataModel", "DEFINES_SCHEMA"),
    ("Plan", "ADR", "RECORDS_DECISION"),
    ("Plan", "Contract", "ESTABLISHES_CONTRACT"),
    ("Spec", "UserStory", "DEFINES_STORY"),
    ("UserStory", "AcceptanceScenario", "CONTAINS_SCENARIO"),
    ("Task", "Bug", "PRODUCES_BUG"),
    ("Bug", "TestCase", "REPRODUCED_BY"),
    ("Task", "TestCase", "VALIDATED_BY"),
    ("TestCase", "TestRun", "EXECUTED_IN"),
    ("GateCheck", "ComplianceViolation", "DETECTS_VIOLATION"),
    ("ComplianceViolation", "Steering", "MITIGATED_BY"),
    ("Task", "Steering", "GOVERNED_BY"),
    ("Task", "Reflection", "CRITIQUED_BY"),
    ("Spec", "AnalysisReport", "HAS_REPORT"),
    ("Feature", "AnalysisReport", "HAS_REPORT"),
    ("TestSuite", "TestCase", "CONTAINS_CASE"),
    ("JenkinsJob", "JenkinsBuild", "TRIGGERS_BUILD"),
    ("JenkinsBuild", "JenkinsBuildLog", "PRODUCES_LOG"),
    ("Task", "ExecutionLog", "EMITS_LOG"),
    ("TestRun", "ServiceLog", "EMITS_LOG"),
    ("Measurement", "Metric", "MEASURES_METRIC"),
    ("Metric", "Dimension", "HAS_DIMENSION"),
    ("Checklist", "ChecklistItem", "CONTAINS_ITEM"),
    ("Task", "Checklist", "USES_CHECKLIST"),
    ("Bug", "Reflection", "CRITIQUED_BY"),
]

CLASS_PREFIX = {
    "Project": "project", "Idea": "idea", "Feature": "feature", "Spec": "spec",
    "UserStory": "story", "AcceptanceScenario": "scenario", "ClarifyQuestion": "clarify",
    "AnalysisReport": "analysis", "ArchiveReport": "archive", "Plan": "plan",
    "Task": "task", "DataModel": "datamodel", "ADR": "adr", "Contract": "contract",
    "Checklist": "checklist", "ChecklistItem": "checkitem", "TestSuite": "suite",
    "TestCase": "testcase", "TestRun": "testrun", "Bug": "bug", "GateCheck": "gatecheck",
    "ComplianceViolation": "violation", "JenkinsJob": "job", "JenkinsBuild": "build",
    "JenkinsBuildLog": "buildlog", "ServiceLog": "servicelog", "ExecutionLog": "execlog",
    "Measurement": "measurement", "Metric": "metric", "Dimension": "dimension",
    "Steering": "steering", "Reflection": "reflection",
}


def _uid(rng: random.Random) -> str:
    return str(uuid.UUID(int=rng.getrandbits(128)))


def generate_topology(seed: int = 42) -> dict[str, Any]:
    rng = random.Random(seed)
    nodes: list[dict[str, Any]] = []
    links: list[dict[str, Any]] = []
    counts: dict[str, int] = {}

    def add_node(class_name: str, label: str, props: dict[str, Any] | None = None) -> dict[str, Any]:
        counts[class_name] = counts.get(class_name, 0) + 1
        prefix = CLASS_PREFIX.get(class_name, class_name.lower())
        node = {
            "id": f"{prefix}_{_uid(rng)}",
            "label": label,
            "class": class_name,
            "properties": {**(props or {}), "name": label},
        }
        nodes.append(node)
        return node

    def link(src: str, tgt: str, relation: str) -> None:
        links.append({"source": src, "target": tgt, "relation": relation})

    def pick(arr: list[Any]) -> Any:
        return rng.choice(arr)

    projects = [add_node("Project", f"Project {chr(65 + i)}", {"repo_url": f"https://git.example.com/project-{i}"}) for i in range(6)]

    specs: list[dict[str, Any]] = []
    plans: list[dict[str, Any]] = []
    tasks: list[dict[str, Any]] = []
    test_suites: list[dict[str, Any]] = []
    steerings: list[dict[str, Any]] = []

    for project in projects:
        for i in range(3):
            idea = add_node("Idea", f"Idea: {project['label']} #{i + 1}", {"raw_content": f"Raw idea {i + 1} for {project['label']}", "source": pick(["brainstorm", "user-interview", "support-ticket"])})
            link(project["id"], idea["id"], "HAS_IDEA")

        for i in range(4):
            feature = add_node("Feature", f"Feature {project['label']}-F{i + 1}", {"priority": pick(["P0", "P1", "P2", "P3"]), "status": pick(["draft", "approved", "implementing"])})
            link(project["id"], feature["id"], "HAS_FEATURE")

            for s in range(1):
                spec = add_node("Spec", f"Spec {project['label']}-S{i + 1}.{s + 1}", {"version": f"1.{s}.0", "status": "approved"})
                specs.append(spec)
                link(feature["id"], spec["id"], "FORMALIZED_BY")
                link(spec["id"], feature["id"], "FORMALIZED_BY")

                report = add_node("AnalysisReport", f"Analysis {spec['label']}", {"risk_level": pick(["LOW", "MEDIUM", "HIGH"])})
                link(spec["id"], report["id"], "HAS_REPORT")

                for u in range(2 + rng.randrange(2)):
                    story = add_node("UserStory", f"Story {spec['label']}-U{u + 1}", {"as_a": "developer", "i_want": f"capability {u + 1}", "so_that": f"business value {u + 1}"})
                    link(spec["id"], story["id"], "DEFINES_STORY")

                    for a in range(2 + rng.randrange(2)):
                        scenario = add_node("AcceptanceScenario", f"Scenario {story['label']}-A{a + 1}", {"given": f"precondition {a + 1}", "when": f"action {a + 1}", "then": f"expected {a + 1}"})
                        link(story["id"], scenario["id"], "CONTAINS_SCENARIO")

                for p in range(1):
                    plan = add_node("Plan", f"Plan {spec['label']}-P{p + 1}", {"execution_strategy": pick(["vertical-slice", "horizontal-layer", "feature-flag"]), "status": "active"})
                    plans.append(plan)
                    link(spec["id"], plan["id"], "DECOMPOSES_TO")

                    for c in range(1 + rng.randrange(2)):
                        contract = add_node("Contract", f"Contract {plan['label']}-C{c + 1}", {"protocol": pick(["REST", "GraphQL", "gRPC"]), "endpoint": f"/api/v1/contract-{c}"})
                        link(plan["id"], contract["id"], "ESTABLISHES_CONTRACT")

                    dm = add_node("DataModel", f"DataModel {plan['label']}", {"entity_name": f"Entity_{plan['label'].replace(' ', '_')}"})
                    link(plan["id"], dm["id"], "DEFINES_SCHEMA")

                    adr = add_node("ADR", f"ADR {plan["label"]}", {"decision": pick(["embedded-kuzu", "event-driven", "modular-monolith"]), "status": "accepted"})
                    link(plan["id"], adr["id"], "RECORDS_DECISION")

                    checklist = add_node("Checklist", f"Checklist {plan['label']}", {"category": "delivery"})
                    link(plan["id"], checklist["id"], "USES_CHECKLIST")
                    for ci in range(4):
                        item = add_node("ChecklistItem", f"CheckItem {checklist['label']}-{ci + 1}", {"checked": rng.random() > 0.4})
                        link(checklist["id"], item["id"], "CONTAINS_ITEM")

                    suite = add_node("TestSuite", f"Suite {plan['label']}", {"scope": "integration"})
                    test_suites.append(suite)
                    link(plan["id"], suite["id"], "VALIDATES_PLAN")

                    for t in range(3 + rng.randrange(4)):
                        task = add_node("Task", f"Task {plan['label']}-T{t + 1}", {"action_type": pick(["implement", "refactor", "test", "fix"]), "status": pick(["todo", "doing", "review", "success"])})
                        tasks.append(task)
                        link(plan["id"], task["id"], "BREAKS_DOWN_INTO")

                        steering = add_node("Steering", f"Steering for {task['label']}", {"guideline": pick(["TDD required", "no hard-coded secrets", "keep contracts explicit"]), "level": pick(["MANDATORY_HARD", "ADVISORY_SOFT"]), "active": True})
                        steerings.append(steering)
                        link(task["id"], steering["id"], "GOVERNED_BY")

                        exe_log = add_node("ExecutionLog", f"Execution {task['label']}", {"step_name": f"execute-{t + 1}", "agent_action": "apply_patch"})
                        link(task["id"], exe_log["id"], "EMITS_LOG")

                        if rng.random() > 0.55:
                            bug = add_node("Bug", f"Bug {task['label']}-B1", {"severity": pick(["BLOCKER", "CRITICAL", "MAJOR", "MINOR"]), "status": pick(["open", "fixing", "resolved"])})
                            link(task["id"], bug["id"], "PRODUCES_BUG")
                            reflection = add_node("Reflection", f"Reflection on {bug['label']}", {"trigger_event": bug["label"], "root_cause": "missing contract validation", "lesson_learned": "validate external contracts before implementation"})
                            link(bug["id"], reflection["id"], "CRITIQUED_BY")

                        for c in range(1 + rng.randrange(2)):
                            tc = add_node("TestCase", f"Case {task['label']}-C{c + 1}", {"steps": f"1. arrange {c}\n2. act\n3. assert"})
                            link(task["id"], tc["id"], "VALIDATED_BY")
                            link(suite["id"], tc["id"], "CONTAINS_CASE")

                            for r in range(1 + rng.randrange(2)):
                                run = add_node("TestRun", f"Run {tc['label']}-R{r + 1}", {"outcome": pick(["PASS", "FAIL", "SKIP", "ERROR"]), "duration_ms": rng.randrange(30000)})
                                link(tc["id"], run["id"], "EXECUTED_IN")
                                svc_log = add_node("ServiceLog", f"ServiceLog {run['label']}", {"level": pick(["INFO", "WARN", "ERROR"]), "message": f"service log for {run['label']}"})
                                link(run["id"], svc_log["id"], "EMITS_LOG")

    for g in range(18):
        gate = add_node("GateCheck", f"GateCheck #{g + 1}", {"rule_name": pick(["GateCheck_Spec_Ready", "GateCheck_Plan_Ready", "GateCheck_Task_Verify"]), "passed": rng.random() > 0.3})
        if rng.random() > 0.6:
            violation = add_node("ComplianceViolation", f"Violation {gate['label']}", {"policy_name": gate["properties"]["rule_name"], "severity": pick(["MAJOR", "MINOR", "CRITICAL"])})
            link(gate["id"], violation["id"], "DETECTS_VIOLATION")
            if steerings:
                link(violation["id"], pick(steerings)["id"], "MITIGATED_BY")

    for i in range(8):
        clarify = add_node("ClarifyQuestion", f"Clarify #{i + 1}", {"question": f"What is the expected behavior for edge case {i + 1}?", "resolved": rng.random() > 0.5})
        if specs:
            link(pick(specs)["id"], clarify["id"], "RAISES_QUESTION")

    for i in range(6):
        archive = add_node("ArchiveReport", f"Archive Report #{i + 1}", {"summary": f"archived iteration {i + 1}"})
        if specs:
            link(pick(specs)["id"], archive["id"], "HAS_REPORT")

    for j in range(4):
        job = add_node("JenkinsJob", f"JenkinsJob {chr(65 + j)}", {"branch": "main"})
        for b in range(4):
            build = add_node("JenkinsBuild", f"{job['label']} Build #{b + 1}", {"build_number": b + 1, "result": pick(["SUCCESS", "FAILURE", "UNSTABLE"])})
            link(job["id"], build["id"], "TRIGGERS_BUILD")
            build_log = add_node("JenkinsBuildLog", f"Log {build['label']}", {"log_chunk": f"[INFO] build {b + 1} pipeline log"})
            link(build["id"], build_log["id"], "PRODUCES_LOG")

    for m in range(18):
        measurement = add_node("Measurement", f"Measurement #{m + 1}", {"timestamp": "2026-08-24T18:00:00Z"})
        metric = add_node("Metric", f"Metric {pick(['latency', 'throughput', 'error_rate'])} #{m + 1}", {"value": round(rng.random() * 10000, 2), "unit": pick(["ms", "rps", "%"])})
        dimension = add_node("Dimension", f"Dimension {metric['label']}", {"dimension_key": pick(["service", "env", "region"]), "dimension_value": pick(["auth", "billing", "core"])})
        link(measurement["id"], metric["id"], "MEASURES_METRIC")
        link(metric["id"], dimension["id"], "HAS_DIMENSION")

    for i in range(6):
        reflection = add_node("Reflection", f"Reflection from retrospective #{i + 1}", {"trigger_event": "sprint-retrospective", "root_cause": "context window overflow", "lesson_learned": "persist architectural constraints as graph first-class citizens"})
        if tasks:
            link(pick(tasks)["id"], reflection["id"], "CRITIQUED_BY")

    degree: dict[str, int] = {n["id"]: 0 for n in nodes}
    for l in links:
        degree[l["source"]] += 1
        degree[l["target"]] += 1
    for n in nodes:
        n["degree"] = degree.get(n["id"], 0)

    return {"nodes": nodes, "links": links, "counts": counts}

TOPOLOGY = generate_topology(seed=42)
COUNTS = TOPOLOGY["counts"]

# ---------------------------------------------------------------------------
# Live Kùzu storage pipeline (Ticket-01)
# ---------------------------------------------------------------------------

_STORAGE: Optional[KuzuGraphStorage] = None


def _resolve_db_path() -> Optional[str]:
    """Return the configured Kùzu path or ``None`` (use Kuzu defaults)."""
    return os.environ.get("ONTO_DB_PATH") or os.environ.get("ONTO_AGENT_DB_PATH") or None


def get_storage() -> KuzuGraphStorage:
    """Lazily create and cache the unified Kùzu storage adapter."""
    global _STORAGE
    if _STORAGE is None:
        db_path = _resolve_db_path()
        _STORAGE = KuzuGraphStorage(db_path, read_only=False) if db_path else KuzuGraphStorage(read_only=False)
    return _STORAGE



def _count_nodes(storage: KuzuGraphStorage) -> int:
    rows = storage.execute_cypher("MATCH (n) RETURN count(n) AS cnt")
    if not rows:
        return 0
    try:
        return int(rows[0].get("cnt", 0))
    except (TypeError, ValueError):
        return 0


def _count_links(storage: KuzuGraphStorage) -> int:
    rows = storage.execute_cypher("MATCH (a)-[r]->(b) RETURN count(r) AS cnt")
    if not rows:
        return 0
    try:
        return int(rows[0].get("cnt", 0))
    except (TypeError, ValueError):
        return 0


def _db_last_modified_ns(storage: KuzuGraphStorage) -> int:
    """Return the newest file mtime inside the Kùzu database directory."""
    db_path = Path(storage.db_path)
    if not db_path.exists():
        return 0
    try:
        if db_path.is_file():
            return db_path.stat().st_mtime_ns
        files = [p for p in db_path.rglob("*") if p.is_file()]
        return max((p.stat().st_mtime_ns for p in files), default=db_path.stat().st_mtime_ns)
    except OSError:
        return 0


def _make_revision(node_count: int, link_count: int, storage: KuzuGraphStorage, source: str) -> str:
    if source == "mock_demo":
        return f"mock:{node_count}:{link_count}"
    return f"kuzu:{node_count}:{link_count}:{_db_last_modified_ns(storage)}"


def _live_schema_counts(storage: KuzuGraphStorage) -> dict[str, int]:
    """Aggregate per-class instance counts from the real graph."""
    counts: dict[str, int] = {}
    for layer in SCHEMA_LAYERS:
        for cls in layer["classes"]:
            rows = storage.execute_cypher(f"MATCH (n:{cls}) RETURN count(n) AS cnt")
            try:
                counts[cls] = int(rows[0].get("cnt", 0)) if rows else 0
            except (TypeError, ValueError):
                counts[cls] = 0
    return counts


def _display_label(node: dict[str, Any], class_name: str, node_id: str) -> str:
    """Pick the most human-friendly property to show as the node label."""
    preferred = (
        "title", "name", "job_name", "suite_name", "entity_name",
        "rule_name", "policy_name", "guideline", "message", "question",
        "step_name", "dimension_key", "raw_content", "as_a", "summary",
    )
    for key in preferred:
        value = node.get(key)
        if isinstance(value, str) and value.strip():
            return value
    for key, value in node.items():
        if key == "id" or key.startswith("_"):
            continue
        if isinstance(value, str) and value.strip():
            return value
    return node_id


def _extract_folder(properties: dict[str, Any], class_name: str, node_id: str) -> str:
    fp = str(properties.get("file_path") or "")
    if not fp and properties.get("schema_definition"):
        fp = str(properties["schema_definition"]).replace("File:", "").split(":")[0]
    if not fp and properties.get("steps"):
        fp = str(properties["steps"]).split("|")[0]
        
    if fp:
        clean = fp.replace("\\", "/").strip("./")
        parts = clean.split("/")
        if len(parts) > 1:
            if parts[0] == "src" and len(parts) > 2:
                return f"src/{parts[1]}"
            return parts[0]
        return "root"
        
    if any(k in class_name.lower() for k in ("spec", "idea", "userstory", "adr")):
        return "docs/spec"
    if any(k in class_name.lower() for k in ("test", "run", "suite")) or node_id.startswith("test_"):
        return "tests"
    if any(k in class_name.lower() for k in ("engine", "scanner")) or "Engine" in node_id:
        return "src/engine"
    if any(k in class_name.lower() for k in ("storage", "kuzu")) or "Storage" in node_id or "Kuzu" in node_id:
        return "src/storage"
    if any(k in class_name.lower() for k in ("model", "schema", "ontology")):
        return "src/ontology"
    return "src/core"


def _load_live_topology(storage: KuzuGraphStorage) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Read all nodes and relationships from Kùzu and map to dashboard shape."""
    nodes: list[dict[str, Any]] = []
    raw_nodes = storage.execute_cypher("MATCH (n) RETURN n")
    projects: list[dict[str, Any]] = []

    for row in raw_nodes:
        raw = row.get("n")
        if not isinstance(raw, dict):
            continue
        class_name = str(raw.get("_label") or "Unknown")
        node_id = str(raw.get("id") or "")
        if not node_id:
            continue
        properties: dict[str, Any] = {
            k: v for k, v in raw.items() if k not in ("_label", "id")
        }
        label = _display_label(raw, class_name, node_id)
        if class_name == "Project":
            projects.append({
                "id": node_id,
                "name": label,
                "title": raw.get("title") or label,
                "description": raw.get("description") or "",
                "status": raw.get("status") or "ACTIVE",
            })
        folder = _extract_folder(properties, class_name, node_id)
        nodes.append({
            "id": node_id,
            "label": label,
            "class": class_name,
            "folder": folder,
            "properties": properties,
        })

    links: list[dict[str, Any]] = []
    raw_links = storage.execute_cypher("MATCH (a)-[r]->(b) RETURN a.id, b.id, r")
    for row in raw_links:
        src = row.get("a.id")
        tgt = row.get("b.id")
        rel = "RELATED_TO"
        rel_obj = row.get("r")
        if isinstance(rel_obj, dict):
            rel = str(rel_obj.get("_label") or rel_obj.get("label") or rel)
        else:
            rel = str(row.get("label(r)") or rel)
        if src and tgt:
            links.append({
                "source": str(src),
                "target": str(tgt),
                "relation": str(rel),
            })

    # Merge AST import links from active workspace
    try:
        from onto_agent.engine.codebase_scanner import CodebaseScanner
        scanner = CodebaseScanner(get_active_workspace())
        _, ast_links = scanner.scan_files_and_imports()
        file_node_map: dict[str, str] = {}
        for n in nodes:
            fp = n.get("properties", {}).get("file_path")
            if fp:
                file_node_map[fp] = n["id"]
            # File DataModel nodes created by CodebaseScanner carry the real
            # path inside schema_definition (the Pydantic entity has no
            # file_path field); parse it back so AST IMPORTS edges can bind.
            schema_def = n.get("properties", {}).get("schema_definition")
            if not fp and isinstance(schema_def, str) and "File:" in schema_def and "| Lines:" in schema_def:
                try:
                    fp = schema_def.split("File:", 1)[1].split("|", 1)[0].strip()
                    if fp:
                        file_node_map[fp] = n["id"]
                except Exception:
                    pass
            if n.get("label"):
                file_node_map[n["label"]] = n["id"]
            file_node_map[n["id"]] = n["id"]

        for l in ast_links:
            s_id = file_node_map.get(l["source"])
            t_id = file_node_map.get(l["target"])
            if s_id and t_id and s_id != t_id:
                links.append({
                    "source": s_id,
                    "target": t_id,
                    "relation": "IMPORTS",
                })
    except Exception:
        pass

    links = [l for l in links if l["source"] and l["target"]]

    degree: dict[str, int] = {n["id"]: 0 for n in nodes}
    for l in links:
        degree[l["source"]] = degree.get(l["source"], 0) + 1
        degree[l["target"]] = degree.get(l["target"], 0) + 1
    
    primary_project_name = projects[0]["name"] if projects else "SecureAuth-Gateway"
    for n in nodes:
        n["degree"] = degree.get(n["id"], 0)
        n["projectName"] = n.get("properties", {}).get("project_name") or n.get("properties", {}).get("project") or primary_project_name

    if not projects:
        projects.append({
            "id": "proj_default",
            "name": primary_project_name,
            "title": primary_project_name,
            "description": "SE-Ontology Cognitive Engineering Knowledge Base",
            "status": "ACTIVE",
        })

    return nodes, links, projects


class TopologyCacheManager:
    """Thread-safe, high-performance in-memory cache for graph topology and schema."""
    
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._dirty = True
        self._revision_id = ""
        self._topology_cache: Optional[dict[str, Any]] = None
        self._schema_cache: Optional[dict[str, Any]] = None

    def mark_dirty(self) -> None:
        with self._lock:
            self._dirty = True

    def reset(self) -> None:
        with self._lock:
            self._dirty = True
            self._revision_id = ""
            self._topology_cache = None
            self._schema_cache = None

    def get_topology(self, force_refresh: bool = False) -> dict[str, Any]:
        with self._lock:
            if not self._dirty and not force_refresh and self._topology_cache is not None:
                return self._topology_cache
            
            storage = get_storage()
            node_count = _count_nodes(storage)
            if node_count > 0:
                nodes, links, projects = _load_live_topology(storage)
                source = "live_kuzu"
            else:
                mock = generate_topology(seed=42)
                nodes, links = mock["nodes"], mock["links"]
                projects = [{
                    "id": "proj_mock_demo",
                    "name": "SecureAuth-Gateway",
                    "title": "SecureAuth-Gateway (E2E Demo)",
                    "description": "OAuth2 / OIDC API Gateway Knowledge Graph",
                    "status": "ACTIVE",
                }]
                for n in nodes:
                    n["projectName"] = "SecureAuth-Gateway"
                source = "mock_demo"

            revision_id = _make_revision(len(nodes), len(links), storage, source)
            payload = {
                "nodes": nodes,
                "links": links,
                "projects": projects,
                "active_project": projects[0]["name"] if projects else "Default Project",
                "dataSource": source,
                "revision_id": revision_id,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            }
            self._topology_cache = payload
            self._revision_id = revision_id
            self._dirty = False
            return payload

    def get_version(self) -> dict[str, Any]:
        with self._lock:
            if not self._dirty and self._topology_cache is not None:
                return {
                    "revision_id": self._revision_id,
                    "node_count": len(self._topology_cache["nodes"]),
                    "link_count": len(self._topology_cache["links"]),
                    "dataSource": self._topology_cache["dataSource"],
                    "generated_at": self._topology_cache["generated_at"],
                }
        t = self.get_topology()
        return {
            "revision_id": t["revision_id"],
            "node_count": len(t["nodes"]),
            "link_count": len(t["links"]),
            "dataSource": t["dataSource"],
            "generated_at": t["generated_at"],
        }

    def get_schema(self, force_refresh: bool = False) -> dict[str, Any]:
        with self._lock:
            if not self._dirty and not force_refresh and self._schema_cache is not None:
                return self._schema_cache
            
            from onto_agent.engine.codebase_scanner import CodebaseScanner

            root = get_active_workspace()
            try:
                scanner = CodebaseScanner(root)
                files, dependencies = scanner.scan_files_and_imports()
            except Exception:
                files, dependencies = [], []

            # Group files by module/folder
            modules: dict[str, list[dict[str, Any]]] = {}
            in_degree: dict[str, int] = {f["file_path"]: 0 for f in files}
            out_degree: dict[str, int] = {f["file_path"]: 0 for f in files}
            
            for dep in dependencies:
                out_degree[dep["source"]] = out_degree.get(dep["source"], 0) + 1
                in_degree[dep["target"]] = in_degree.get(dep["target"], 0) + 1

            for f in files:
                f["in_degree"] = in_degree.get(f["file_path"], 0)
                f["out_degree"] = out_degree.get(f["file_path"], 0)
                folder = f["folder"]
                if folder not in modules:
                    modules[folder] = []
                modules[folder].append(f)

            module_list = [
                {
                    "name": folder,
                    "file_count": len(f_list),
                    "total_lines": sum(x.get("line_count", 0) for x in f_list),
                    "files": f_list,
                }
                for folder, f_list in sorted(modules.items())
            ]

            storage = get_storage()
            node_count = _count_nodes(storage)
            if node_count > 0:
                counts = _live_schema_counts(storage)
                source = "live_kuzu"
            else:
                counts = generate_topology(seed=42)["counts"]
                source = "mock_demo"

            payload = {
                "project_name": root.name,
                "root_path": str(root),
                "total_files": len(files),
                "total_dependencies": len(dependencies),
                "modules": module_list,
                "files": files,
                "dependencies": dependencies,
                "layers": SCHEMA_LAYERS,
                "classes": [
                    {
                        "className": cls,
                        "layer": layer["layer"],
                        "instanceCount": counts.get(cls, 0),
                    }
                    for layer in SCHEMA_LAYERS
                    for cls in layer["classes"]
                ],
                "relations": [
                    {"source": src, "target": tgt, "relation": rel}
                    for (src, tgt, rel) in SCHEMA_RELATIONS
                ],
                "dataSource": source,
            }
            self._schema_cache = payload
            return payload


_cache_manager = TopologyCacheManager()


def _topology_payload() -> dict[str, Any]:
    return _cache_manager.get_topology()


def _schema_payload() -> dict[str, Any]:
    return _cache_manager.get_schema()


app = FastAPI(title="OntoAgent Dashboard API", version="1.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


_ACTIVE_WORKSPACE_DIR: Path = Path(__file__).resolve().parent.parent


def get_active_workspace() -> Path:
    global _ACTIVE_WORKSPACE_DIR
    if _ACTIVE_WORKSPACE_DIR is None:
        from onto_agent.storage.kuzu_store import _find_project_root
        _ACTIVE_WORKSPACE_DIR = _find_project_root()
    return _ACTIVE_WORKSPACE_DIR


def set_active_workspace(path: Path) -> Path:
    global _ACTIVE_WORKSPACE_DIR
    _ACTIVE_WORKSPACE_DIR = path.resolve()
    return _ACTIVE_WORKSPACE_DIR


def _reset_runtime() -> None:
    """Reset the module-level singleton and cache (primarily for isolated test fixtures)."""
    global _STORAGE, _cache_manager, _ACTIVE_WORKSPACE_DIR
    from onto_agent.storage.kuzu_store import _find_project_root
    _ACTIVE_WORKSPACE_DIR = _find_project_root()
    _STORAGE = None
    _cache_manager.reset()


@app.get("/api/health")
def health() -> dict[str, Any]:
    payload = _topology_payload()
    return {
        "status": "ok",
        "dataSource": payload["dataSource"],
        "revision_id": payload["revision_id"],
        "nodes": len(payload["nodes"]),
        "links": len(payload["links"]),
    }


@app.get("/api/schema")
def schema() -> dict[str, Any]:
    return _schema_payload()


@app.get("/api/topology")
def topology() -> dict[str, Any]:
    return _topology_payload()


@app.get("/api/topology/version")
def topology_version() -> dict[str, Any]:
    return _cache_manager.get_version()


@app.get("/api/projects")
def list_projects() -> dict[str, Any]:
    """Return all known projects and active workspace."""
    from onto_agent.storage.kuzu_store import _find_project_root
    
    storage = get_storage()
    nodes, _, _ = _load_live_topology(storage)
    root = get_active_workspace()
    repo_root = _find_project_root()
    
    current_proj = {
        "id": f"proj_{root.name}",
        "name": root.name,
        "title": f"{root.name} (Active Workspace)",
        "path": str(root),
        "nodeCount": len(nodes),
    }
    
    seen_paths: set[str] = set()
    known_projects: list[dict[str, Any]] = []

    def _add_proj(p_dir: Path, custom_desc: str = ""):
        try:
            resolved = p_dir.resolve()
            p_str = str(resolved)
            if p_str in seen_paths or not resolved.is_dir():
                return
            seen_paths.add(p_str)
            is_active = (resolved == root)
            known_projects.append({
                "id": f"proj_{resolved.name}",
                "name": resolved.name,
                "title": f"{resolved.name}{' (Active)' if is_active else ''}",
                "path": p_str,
                "description": custom_desc or f"Local path: {p_str}",
                "status": "ACTIVE" if is_active else "READY",
            })
        except Exception:
            pass

    # 1. Add current active directory
    _add_proj(root, f"Active workspace at {root}")
    # 2. Add main repository root
    _add_proj(repo_root, f"Main Repository: {repo_root.name}")
    # 3. Add core submodule directories
    for sub in ["src/onto_agent/storage", "src/onto_agent/engine", "dashboard", "tests"]:
        _add_proj(repo_root / sub, f"Onto-agent module: {sub}")
    # 4. Add sibling workspaces on desktop
    try:
        for sibling in repo_root.parent.iterdir():
            if sibling.is_dir() and not sibling.name.startswith("."):
                _add_proj(sibling, f"Desktop project: {sibling.name}")
    except Exception:
        pass

    return {
        "active_project": current_proj,
        "projects": known_projects,
        "workspace_root": str(root),
    }


@app.post("/api/projects/switch")
def switch_project(payload: dict[str, Any]) -> dict[str, Any]:
    """Switch active project directory and scan codebase AST."""
    from onto_agent.engine.codebase_scanner import CodebaseScanner
    
    target_path = payload.get("project_path") or payload.get("directory_path")
    if not target_path or not Path(target_path).is_dir():
        return {"status": "error", "message": f"Invalid directory path: {target_path}"}
    
    target_dir = Path(target_path).resolve()
    set_active_workspace(target_dir)
    scanner = CodebaseScanner(target_dir)
    storage = get_storage()
    result = scanner.scan_and_ingest(storage, clear_existing=True)
    _cache_manager.mark_dirty()
    return result


@app.get("/api/code_snippet")
def get_code_snippet(file: str, line: int = 1, window: int = 20) -> dict[str, Any]:
    """Read actual source code lines around line_no for a file in the workspace."""
    from onto_agent.storage.kuzu_store import _find_project_root

    root = get_active_workspace()
    repo_root = _find_project_root()

    file_path = Path(file)
    if not file_path.is_absolute():
        file_path = (root / file).resolve()

    if not file_path.is_file():
        if (repo_root / file).is_file():
            file_path = (repo_root / file).resolve()
        else:
            matches = list(root.rglob(Path(file).name)) or list(repo_root.rglob(Path(file).name))
            if matches:
                file_path = matches[0]
            else:
                return {
                    "found": False,
                    "file_path": str(file),
                    "error": f"Source file not found on disk: {file}",
                    "lines": [],
                }

    try:
        content = file_path.read_text(encoding="utf-8", errors="ignore")
        all_lines = content.splitlines()
        total_lines = len(all_lines)

        target_line = max(1, min(line, total_lines)) if total_lines > 0 else 1
        start_idx = max(0, target_line - window - 1)
        end_idx = min(total_lines, target_line + window)

        snippet_lines = [
            {
                "line_no": i + 1,
                "content": all_lines[i],
                "is_target": (i + 1) == target_line,
            }
            for i in range(start_idx, end_idx)
        ]

        try:
            rel_display = str(file_path.relative_to(root)).replace("\\", "/")
        except Exception:
            rel_display = str(file_path.name)

        lang = "python"
        suffix = file_path.suffix.lower()
        if suffix in (".ts", ".tsx"):
            lang = "typescript"
        elif suffix in (".js", ".jsx"):
            lang = "javascript"
        elif suffix == ".json":
            lang = "json"
        elif suffix in (".md", ".markdown"):
            lang = "markdown"

        return {
            "found": True,
            "file_path": rel_display,
            "absolute_path": str(file_path),
            "total_lines": total_lines,
            "target_line": target_line,
            "start_line": start_idx + 1,
            "end_line": end_idx,
            "language": lang,
            "is_markdown": suffix in (".md", ".markdown"),
            "lines": snippet_lines,
            "full_content": content,
        }
    except Exception as exc:  # noqa: BLE001 - return structured error to UI
        return {
            "found": False,
            "file_path": str(file),
            "error": f"Failed to read file: {exc}",
            "lines": [],
            "full_content": "",
        }


@app.get("/api/blast_radius")
def blast_radius(target: str) -> dict[str, Any]:
    """Get the blast radius of a file or symbol in the active workspace."""
    from onto_agent.engine.architecture_guard import ArchitectureGuard

    try:
        guard = ArchitectureGuard(workspace=get_active_workspace(), storage=get_storage())
        return guard.get_blast_radius(target)
    except Exception as exc:  # noqa: BLE001 - return structured error to UI
        return {"found": False, "target": target, "error": str(exc)}


@app.get("/api/architecture/compliance")
def architecture_compliance(strict: bool = True) -> dict[str, Any]:
    """Check architecture compliance of the active workspace."""
    from onto_agent.engine.architecture_guard import ArchitectureGuard

    try:
        guard = ArchitectureGuard(workspace=get_active_workspace(), storage=get_storage())
        return guard.check_architecture_compliance(strict=strict)
    except Exception as exc:  # noqa: BLE001 - return structured error to UI
        return {"compliant": False, "error": str(exc)}


@app.get("/api/smart_context")
def smart_context(query: str) -> dict[str, Any]:
    """Get a compact cognitive graph context for a symbol or file."""
    from onto_agent.engine.architecture_guard import ArchitectureGuard

    try:
        guard = ArchitectureGuard(workspace=get_active_workspace(), storage=get_storage())
        return guard.get_smart_context(query, include_graph=True)
    except Exception as exc:  # noqa: BLE001 - return structured error to UI
        return {"found": False, "query": query, "error": str(exc)}


@app.post("/api/workbench/scan")
def workbench_scan(payload: dict[str, Any]) -> dict[str, Any]:
    """Scan a local codebase directory and ingest real AST entities into Kùzu."""
    from onto_agent.engine.codebase_scanner import CodebaseScanner

    target_path = payload.get("directory_path") or payload.get("project_path")
    if not target_path or not Path(target_path).is_dir():
        return {"status": "error", "message": f"Invalid directory path: {target_path}"}

    target_dir = Path(target_path).resolve()
    set_active_workspace(target_dir)
    storage = get_storage()
    try:
        scanner = CodebaseScanner(target_dir)
        result = scanner.scan_and_ingest(storage, clear_existing=True)
        _cache_manager.mark_dirty()
        return result
    except Exception as exc:  # noqa: BLE001 - return structured error to UI
        return {"status": "error", "message": str(exc)}


@app.post("/api/workbench/create_task")
def workbench_create_task(payload: dict[str, Any]) -> dict[str, Any]:
    """Create a real user-request Task and link it to a governing Plan."""
    title = (payload.get("title") or "").strip()
    if not title:
        return {"status": "error", "message": "title is required"}

    goal = (payload.get("goal") or title).strip()
    storage = get_storage()
    try:
        plan_id = storage.create_node("Plan", {
            "goal": goal,
            "execution_strategy": "user-request",
            "status": "in_progress",
        })
        task_id = storage.create_node("Task", {
            "title": title,
            "action_type": "code_generation",
            "target_files": [],
            "status": "todo",
        })
        storage.create_link(plan_id, "BREAKS_DOWN_INTO", task_id)
        _cache_manager.mark_dirty()
        return {"status": "success", "task_id": task_id, "plan_id": plan_id}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "message": str(exc)}


@app.post("/api/workbench/run_gatecheck")
def workbench_run_gatecheck(payload: dict[str, Any]) -> dict[str, Any]:
    """Run an OntoAgent cognitive gate check on a Task/Plan/Spec node."""
    import asyncio

    from onto_agent.engine import SteeringEngine

    node_id = payload.get("task_id") or payload.get("node_id")
    rule = payload.get("rule_name") or "Task_Verify"
    if not node_id:
        return {"status": "error", "message": "task_id/node_id is required"}

    storage = get_storage()
    try:
        engine = SteeringEngine(storage)
        result = asyncio.run(engine.check_gate(rule, node_id))
        _cache_manager.mark_dirty()
        return result
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "message": str(exc)}


@app.get("/api/workbench/export_prompt")
def workbench_export_prompt(task_id: str) -> dict[str, Any]:
    """Export a high-signal Markdown prompt for a Task from its 2-hop context."""
    import asyncio

    from onto_agent.engine import ContextSubgraphExtractor

    if not task_id:
        return {"status": "error", "message": "task_id query parameter is required"}

    storage = get_storage()
    try:
        extractor = ContextSubgraphExtractor(storage)
        context = asyncio.run(extractor.extract_markdown(task_id, storage))
        return {"status": "success", "task_id": task_id, "prompt": context, "markdown": context}
    except Exception as exc:  # noqa: BLE001
        return {"status": "error", "message": str(exc)}


# Mount compiled dashboard UI if dist directory exists
from fastapi.staticfiles import StaticFiles

_DIST = Path(__file__).resolve().parent / "dist"
if _DIST.is_dir():
    app.mount("/", StaticFiles(directory=str(_DIST), html=True), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)

