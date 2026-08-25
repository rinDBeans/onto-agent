"""Unified command-line interface for OntoAgent.

Commands
--------
``onto-agent init [--path .onto_data]``
    Initialise a local Kuzu database and create the full SPEC schema.
``onto-agent mcp [--transport stdio|sse] [--host 127.0.0.1] [--port 8000]``
    Launch the OntoAgent MCP server (stdio for Cursor/Claude Desktop, sse for
    HTTP/SSE clients).
``onto-agent dashboard [--host 127.0.0.1] [--port 8000] [--open]``
    Launch the FastAPI dashboard (API endpoints plus the production frontend
    static assets mounted at ``/``).
``onto-agent seed [--count 50]``
    Populate the current database with SPEC-compliant demonstration data.
``onto-agent scan [--path DIR] [--db PATH] [--keep-existing]``
    Scan a real local codebase (AST classes, API contracts, tests, docs) and
    ingest it into the graph database.
``onto-agent check --node NODE_ID [--rule GateCheck_Task_Verify] [--db PATH] [--json]``
    Run an OntoAgent gate check (Spec_Ready / Plan_Ready / Task_Verify).
"""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import os
import random
import sys
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, Sequence

DEFAULT_DB_DIR = ".onto_data"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8000
DEFAULT_SEED_COUNT = 50


def _find_project_root(start: Optional[Path] = None) -> Path:
    """Return the nearest ancestor directory that contains ``SPEC.md``."""
    current = (start or Path.cwd()).resolve()
    for parent in (current, *current.parents):
        if (parent / "SPEC.md").is_file():
            return parent
    return current


def get_static_dir() -> Path:
    """Return the dashboard static asset directory.

    Resolution order: ONTO_STATIC_DIR env var, then dev-mode
    ``<project-root>/dashboard/dist``, then the bundled
    ``onto_agent/static/dist`` package directory.
    """
    env_dir = os.environ.get("ONTO_STATIC_DIR")
    if env_dir:
        return Path(env_dir).expanduser().resolve()

    root = _find_project_root()
    dev_dist = root / "dashboard" / "dist"
    if dev_dist.is_dir():
        return dev_dist

    pkg_dist = Path(__file__).resolve().parent / "static" / "dist"
    return pkg_dist


def _resolve_db_path_for_init(path: str) -> Path:
    """Map the ``init --path`` argument to a Kuzu database path.

    ``--path`` is treated as the data directory (e.g. ``.onto_data``).  If it
    already points at a file named ``kuzu.db`` it is used unchanged.
    """
    candidate = Path(path).expanduser()
    if candidate.name == "kuzu.db":
        return candidate
    return candidate / "kuzu.db"


def _open_storage(path: Optional[str] = None):
    """Open a Kuzu storage adapter (heavy import kept local)."""
    from onto_agent.storage.kuzu_store import KuzuGraphStorage

    return KuzuGraphStorage(path) if path else KuzuGraphStorage()


# ---------------------------------------------------------------------------
# Seed data generation (SPEC 2.2 compliant)
# ---------------------------------------------------------------------------

_ACTION_TYPES = ("code_generation", "refactor", "bug_fix", "config", "test")
_TASK_STATUSES = ("todo", "running", "success", "failed")
_FEATURE_STATUSES = ("draft", "specifying", "implementing", "done")
_PLAN_STATUSES = ("pending", "in_progress", "completed", "failed")
_PROTOCOLS = ("HTTP_REST", "GRPC", "WEBSOCKET")
_OUTCOMES = ("PASS", "FAIL", "SKIP", "ERROR")
_SEVERITIES = ("BLOCKER", "CRITICAL", "MAJOR", "MINOR")
_BUG_STATUSES = ("open", "in_progress", "resolved", "closed")
_STEERING_LEVELS = ("MANDATORY_HARD", "ADVISORY_SOFT")
_STEERING_GUIDELINES = (
    "TDD required",
    "no hard-coded secrets",
    "keep contracts explicit",
)


def seed_demo_data(storage: Any, count: int = DEFAULT_SEED_COUNT, seed: int = 42) -> dict[str, int]:
    """Create a deterministic, SPEC 2.2-compliant demo graph.

    This generator deliberately does not import
    ``dashboard.api_server.generate_topology``: that function emits relation
    predicates outside SPEC 2.2 (``VALIDATES_PLAN``, ``EMITS_LOG``, ...) and
    property values that do not match the Pydantic ontology models.  Instead,
    every node and edge below is written through ``KuzuGraphStorage`` with a
    valid class, valid properties and a SPEC 2.2 relation predicate.
    """
    count = max(1, int(count))
    num_plans = max(1, min(count, (count + 3) // 4))

    # Distribute ``count`` tasks over ``num_plans`` plans as evenly as
    # possible while keeping every plan non-empty.
    plan_task_counts: list[int] = []
    remaining = count
    for idx in range(num_plans):
        take = max(1, remaining // (num_plans - idx))
        plan_task_counts.append(take)
        remaining -= take

    rng = random.Random(seed)
    stats: dict[str, int] = {
        "nodes": 0,
        "links": 0,
        "tasks": 0,
        "plans": len(plan_task_counts),
        "test_cases": 0,
    }
    steering_ids: list[str] = []

    def create_node(class_name: str, properties: dict[str, Any]) -> str:
        node_id = storage.create_node(class_name, properties)
        stats["nodes"] += 1
        return node_id

    def create_link(source_id: str, rel_type: str, target_id: str) -> None:
        storage.create_link(source_id, rel_type, target_id)
        stats["links"] += 1

    project_id = create_node(
        "Project",
        {
            "name": "OntoAgent Demo",
            "repo_url": "https://git.example.com/onto-agent/demo",
        },
    )

    task_counter = 0
    for plan_idx, task_count in enumerate(plan_task_counts):
        feature_no = plan_idx + 1

        idea_id = create_node(
            "Idea",
            {
                "raw_content": f"Demo idea {feature_no}",
                "source": rng.choice(("user_input", "agent_brainstorm", "feishu_message")),
            },
        )
        create_link(project_id, "HAS_IDEA", idea_id)

        feature_id = create_node(
            "Feature",
            {
                "title": f"Demo Feature {feature_no}",
                "priority": rng.choice(("P0", "P1", "P2", "P3")),
                "status": rng.choice(_FEATURE_STATUSES),
            },
        )
        create_link(project_id, "HAS_FEATURE", feature_id)

        spec_id = create_node(
            "Spec",
            {
                "title": f"Demo Spec {feature_no}",
                "markdown_content": (
                    f"# Demo Spec {feature_no}\n\n"
                    "This is a deterministic demonstration specification."
                ),
                "version": "1.0.0",
                "status": "approved",
            },
        )
        create_link(feature_id, "FORMALIZED_BY", spec_id)

        plan_id = create_node(
            "Plan",
            {
                "goal": f"Deliver Demo Feature {feature_no}",
                "execution_strategy": rng.choice(
                    ("vertical-slice", "horizontal-layer", "feature-flag")
                ),
                "status": rng.choice(_PLAN_STATUSES),
            },
        )
        create_link(spec_id, "DECOMPOSES_TO", plan_id)

        datamodel_id = create_node(
            "DataModel",
            {
                "entity_name": f"demo_entity_{feature_no}",
                "schema_definition": '{"type": "object", "properties": {"id": {"type": "string"}}}',
            },
        )
        create_link(plan_id, "DEFINES_SCHEMA", datamodel_id)

        adr_id = create_node(
            "ADR",
            {
                "title": f"ADR {feature_no}: embedded Kuzu storage",
                "context": "The project needs a zero-ops embedded graph store.",
                "decision": "Use Kuzu with the SPEC 3.1 schema.",
                "consequences": "No external graph service is required; queries use Cypher.",
                "status": "accepted",
            },
        )
        create_link(plan_id, "RECORDS_DECISION", adr_id)

        contract_id = create_node(
            "Contract",
            {
                "protocol": rng.choice(_PROTOCOLS),
                "endpoint": f"/api/v1/features/{feature_no}",
                "request_schema": {"type": "object"},
                "response_schema": {"type": "object"},
            },
        )
        create_link(plan_id, "ESTABLISHES_CONTRACT", contract_id)

        story_id = create_node(
            "UserStory",
            {
                "as_a": "developer",
                "i_want": f"use Demo Feature {feature_no}",
                "so_that": "the demo topology has realistic upstream context",
            },
        )
        create_link(spec_id, "DEFINES_STORY", story_id)

        scenario_id = create_node(
            "AcceptanceScenario",
            {
                "given": f"Demo Feature {feature_no} is configured",
                "when": "a client calls the feature endpoint",
                "then": "the expected result is returned",
            },
        )
        create_link(story_id, "CONTAINS_SCENARIO", scenario_id)

        for _ in range(task_count):
            task_counter += 1
            task_id = create_node(
                "Task",
                {
                    "title": f"Task {task_counter}: implement feature {feature_no}",
                    "action_type": rng.choice(_ACTION_TYPES),
                    "target_files": [
                        f"src/feature_{feature_no}/module_{task_counter}.py",
                        f"tests/feature_{feature_no}/test_module_{task_counter}.py",
                    ],
                    "status": rng.choice(_TASK_STATUSES),
                },
            )
            create_link(plan_id, "BREAKS_DOWN_INTO", task_id)
            stats["tasks"] += 1

            testcase_id = create_node(
                "TestCase",
                {
                    "name": f"TestCase for task {task_counter}",
                    "steps": (
                        f"1. arrange feature {feature_no} task {task_counter}\n"
                        "2. act\n"
                        "3. assert"
                    ),
                    "expected_output": "expected result",
                },
            )
            create_link(task_id, "VALIDATED_BY", testcase_id)
            stats["test_cases"] += 1

            testrun_id = create_node(
                "TestRun",
                {
                    "outcome": rng.choice(_OUTCOMES),
                    "duration_ms": rng.randint(1, 30000),
                    "stdout_log": f"stdout log for task {task_counter}",
                },
            )
            create_link(testcase_id, "EXECUTED_IN", testrun_id)

            steering_id = create_node(
                "Steering",
                {
                    "guideline": rng.choice(_STEERING_GUIDELINES),
                    "level": rng.choice(_STEERING_LEVELS),
                    "active": True,
                },
            )
            create_link(task_id, "GOVERNED_BY", steering_id)
            steering_ids.append(steering_id)

            if rng.random() > 0.5:
                bug_id = create_node(
                    "Bug",
                    {
                        "title": f"Bug for task {task_counter}",
                        "root_cause": "missing contract validation",
                        "severity": rng.choice(_SEVERITIES),
                        "status": rng.choice(_BUG_STATUSES),
                    },
                )
                create_link(task_id, "PRODUCES_BUG", bug_id)
                create_link(bug_id, "REPRODUCED_BY", testcase_id)

                reflection_id = create_node(
                    "Reflection",
                    {
                        "trigger_event": f"Bug for task {task_counter}",
                        "root_cause": "missing contract validation",
                        "lesson_learned": "validate external contracts before implementation",
                        "corrective_strategy": "add contract pre-flight checks",
                    },
                )
                create_link(bug_id, "CRITIQUED_BY", reflection_id)

            if rng.random() > 0.7:
                reflection_id = create_node(
                    "Reflection",
                    {
                        "trigger_event": f"Retrospective for task {task_counter}",
                        "root_cause": "context window overflow",
                        "lesson_learned": "persist architectural constraints in the graph",
                        "corrective_strategy": "store constraints as Steering nodes",
                    },
                )
                create_link(task_id, "CRITIQUED_BY", reflection_id)

    # Quality-gate nodes demonstrating the gate loop.
    for gate_no in range(num_plans):
        passed = rng.random() > 0.3
        gate_id = create_node(
            "GateCheck",
            {
                "rule_name": rng.choice(
                    ("GateCheck_Spec_Ready", "GateCheck_Plan_Ready", "GateCheck_Task_Verify")
                ),
                "passed": passed,
                "reason": "demo gate check",
            },
        )
        if not passed:
            violation_id = create_node(
                "ComplianceViolation",
                {
                    "policy_name": "demo policy",
                    "severity": rng.choice(("low", "medium", "high", "critical")),
                    "violation_detail": "demo compliance violation",
                },
            )
            create_link(gate_id, "DETECTS_VIOLATION", violation_id)
            if steering_ids:
                create_link(
                    violation_id,
                    "MITIGATED_BY",
                    rng.choice(steering_ids),
                )

    # Standalone observability nodes round out the dashboard class palette.
    # They are disconnected on purpose: SPEC 2.2 defines no relation
    # predicates for CI/CD or metrics nodes.
    for job_no in range(2):
        create_node("JenkinsJob", {"job_name": f"demo-job-{job_no + 1}", "branch": "main"})
        create_node(
            "JenkinsBuild",
            {"build_number": job_no + 1, "result": rng.choice(("SUCCESS", "FAILURE", "UNSTABLE"))},
        )
        create_node(
            "JenkinsBuildLog",
            {"log_chunk": f"[INFO] demo build {job_no + 1} pipeline log"},
        )
    for metric_no in range(3):
        create_node(
            "Measurement",
            {"timestamp": datetime.now(timezone.utc).isoformat()},
        )
        create_node(
            "Metric",
            {
                "name": rng.choice(("latency", "throughput", "error_rate")),
                "value": round(rng.random() * 10000, 2),
                "unit": rng.choice(("ms", "rps", "%")),
            },
        )
        create_node(
            "Dimension",
            {
                "dimension_key": rng.choice(("service", "env", "region")),
                "dimension_value": rng.choice(("auth", "billing", "core")),
            },
        )

    return stats


# ---------------------------------------------------------------------------
# Dashboard application builder
# ---------------------------------------------------------------------------


def _load_dashboard_api_app():
    """Import the FastAPI app from ``dashboard/api_server.py`` if available.

    Returns ``None`` when the dashboard module is not importable (for example
    in a wheel installation where only the bundled static assets and the CLI
    are present).
    """
    try:
        from dashboard.api_server import app  # type: ignore

        return app
    except Exception:
        pass

    # Editable/source-tree execution: import the file by path so the CLI also
    # works when the project root is not on sys.path.
    root = _find_project_root()
    api_file = root / "dashboard" / "api_server.py"
    if not api_file.is_file():
        return None

    try:
        mod_name = "_onto_agent_dashboard_api_server"
        spec = importlib.util.spec_from_file_location(mod_name, api_file)
        if spec is None or spec.loader is None:
            return None
        module = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = module
        spec.loader.exec_module(module)
        return getattr(module, "app")
    except Exception:
        return None


def _build_fallback_dashboard_app():
    """Build a minimal FastAPI app with the four dashboard API endpoints.

    This is only used when ``dashboard/api_server.py`` is unavailable (wheel
    installation mode).  The endpoints return the same JSON shapes as the
    source-tree dashboard module using a small inline live-topology loader.
    """
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware

    app = FastAPI(title="OntoAgent Dashboard API", version="1.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def _live_topology() -> dict[str, Any]:
        storage = _open_storage()
        try:
            nodes: list[dict[str, Any]] = []
            for row in storage.execute_cypher("MATCH (n) RETURN n"):
                raw = row.get("n")
                if not isinstance(raw, dict):
                    continue
                class_name = str(raw.get("_label") or "Unknown")
                node_id = str(raw.get("id") or "")
                if not node_id:
                    continue
                properties = {
                    str(k): v for k, v in raw.items() if k not in ("_label", "id")
                }
                label = (
                    properties.get("title")
                    or properties.get("name")
                    or properties.get("job_name")
                    or node_id
                )
                nodes.append(
                    {
                        "id": node_id,
                        "label": str(label),
                        "class": class_name,
                        "properties": properties,
                    }
                )

            links: list[dict[str, Any]] = []
            for link in storage.get_links():
                links.append(
                    {
                        "source": str(link.get("source_id") or ""),
                        "target": str(link.get("target_id") or ""),
                        "relation": str(link.get("rel_type") or "RELATED_TO"),
                    }
                )
            links = [l for l in links if l["source"] and l["target"]]
            return {"nodes": nodes, "links": links}
        finally:
            storage.close()

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        payload = _live_topology()
        return {
            "status": "ok",
            "dataSource": "live_kuzu" if payload["nodes"] else "empty",
            "revision_id": f"kuzu:{len(payload['nodes'])}:{len(payload['links'])}:0",
            "nodes": len(payload["nodes"]),
            "links": len(payload["links"]),
        }

    @app.get("/api/schema")
    def schema() -> dict[str, Any]:
        from onto_agent.storage.schema import NODE_SCHEMA, RELATION_SCHEMA

        classes = sorted(NODE_SCHEMA)
        layers = [
            {"layer": 1, "name": "Product & Requirements", "classes": classes[:9]},
            {"layer": 2, "name": "Spec & Architecture", "classes": classes[9:18]},
            {"layer": 3, "name": "Execution & Quality", "classes": classes[18:27]},
            {"layer": 4, "name": "CI/CD & Observability", "classes": classes[27:]},
        ]

        storage = _open_storage()
        try:
            counts: dict[str, int] = {}
            total = 0
            for cls in classes:
                rows = storage.execute_cypher(f"MATCH (n:{cls}) RETURN count(n) AS cnt")
                cnt = int(rows[0].get("cnt", 0)) if rows else 0
                counts[cls] = cnt
                total += cnt
        finally:
            storage.close()

        return {
            "layers": layers,
            "classes": [
                {
                    "className": cls,
                    "layer": layer["layer"],
                    "instanceCount": counts.get(cls, 0),
                }
                for layer in layers
                for cls in layer["classes"]
            ],
            "relations": [
                {"source": spec["source"], "target": spec["target"], "relation": rel}
                for rel, spec in RELATION_SCHEMA.items()
            ],
            "dataSource": "live_kuzu" if total > 0 else "empty",
        }

    @app.get("/api/topology")
    def topology() -> dict[str, Any]:
        payload = _live_topology()
        return {
            **payload,
            "dataSource": "live_kuzu" if payload["nodes"] else "empty",
            "revision_id": f"kuzu:{len(payload['nodes'])}:{len(payload['links'])}:0",
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    @app.get("/api/topology/version")
    def topology_version() -> dict[str, Any]:
        payload = _live_topology()
        return {
            "revision_id": f"kuzu:{len(payload['nodes'])}:{len(payload['links'])}:0",
            "node_count": len(payload["nodes"]),
            "link_count": len(payload["links"]),
            "dataSource": "live_kuzu" if payload["nodes"] else "empty",
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    @app.get("/api/blast_radius")
    def blast_radius(target: str) -> dict[str, Any]:
        from onto_agent.engine.architecture_guard import ArchitectureGuard

        try:
            guard = ArchitectureGuard(workspace=_find_project_root())
            return guard.get_blast_radius(target)
        except Exception as exc:  # noqa: BLE001
            return {"found": False, "target": target, "error": str(exc)}

    @app.get("/api/architecture/compliance")
    def architecture_compliance(strict: bool = True) -> dict[str, Any]:
        from onto_agent.engine.architecture_guard import ArchitectureGuard

        try:
            guard = ArchitectureGuard(workspace=_find_project_root())
            return guard.check_architecture_compliance(strict=strict)
        except Exception as exc:  # noqa: BLE001
            return {"compliant": False, "error": str(exc)}

    @app.get("/api/smart_context")
    def smart_context(query: str) -> dict[str, Any]:
        from onto_agent.engine.architecture_guard import ArchitectureGuard

        try:
            guard = ArchitectureGuard(workspace=_find_project_root())
            return guard.get_smart_context(query, include_graph=False)
        except Exception as exc:  # noqa: BLE001
            return {"found": False, "query": query, "error": str(exc)}

    return app


def build_dashboard_app():
    """Return the dashboard FastAPI app with static assets mounted at ``/``."""
    from fastapi.staticfiles import StaticFiles

    app = _load_dashboard_api_app()
    if app is None:
        app = _build_fallback_dashboard_app()

    static_dir = get_static_dir()
    if not static_dir.is_dir():
        raise FileNotFoundError(
            f"Dashboard static asset directory not found: {static_dir!s}. "
            "Build the frontend (npm run build in dashboard/) or set "
            "ONTO_STATIC_DIR to a directory containing index.html."
        )

    app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
    return app


# ---------------------------------------------------------------------------
# Command implementations
# ---------------------------------------------------------------------------


def _cmd_init(args: argparse.Namespace) -> int:
    db_path = _resolve_db_path_for_init(args.path)
    storage = _open_storage(str(db_path))
    try:
        storage.initialize_schema()
    except Exception as exc:  # noqa: BLE001 - CLI should print and exit cleanly
        print(f"ERROR: failed to initialize Kuzu database: {exc}", file=sys.stderr)
        return 1
    finally:
        storage.close()

    print(f"Initialized OntoAgent Kuzu database at {db_path.resolve()}")
    print("Schema: all SPEC 2.1 node tables and SPEC 2.2 relation tables are ready.")
    return 0


def _cmd_mcp(args: argparse.Namespace) -> int:
    from onto_agent.mcp.server import OntoMCPServer

    print(f"Starting OntoAgent MCP server over {args.transport} ...")
    server = OntoMCPServer(host=args.host, port=args.port)
    if args.transport == "sse":
        server.run_sse()
    else:
        server.run_stdio()
    return 0


def _cmd_dashboard(args: argparse.Namespace) -> int:
    app = build_dashboard_app()
    url = f"http://{args.host}:{args.port}"
    print(f"Starting OntoAgent dashboard at {url} ...")
    print(f"Serving static assets from {get_static_dir()}")
    if args.open:
        # SPEC/Ticket: always open the loopback address regardless of the
        # bind host so the browser can reach the locally-bound server.
        webbrowser.open(f"http://127.0.0.1:{args.port}")

    import uvicorn

    uvicorn.run(app, host=args.host, port=args.port)
    return 0


def _cmd_seed(args: argparse.Namespace) -> int:
    storage = _open_storage()
    try:
        stats = seed_demo_data(storage, count=args.count, seed=42)
    except Exception as exc:  # noqa: BLE001 - CLI should print and exit cleanly
        print(f"ERROR: failed to seed demo data: {exc}", file=sys.stderr)
        return 1
    finally:
        storage.close()

    print(
        "Seeded demo data: "
        f"{stats['nodes']} nodes, {stats['links']} links "
        f"({stats['tasks']} tasks, {stats['plans']} plans, "
        f"{stats['test_cases']} test cases) into {storage.db_path}"
    )
    return 0


# ---------------------------------------------------------------------------
# Scan and check commands
# ---------------------------------------------------------------------------


def _resolve_cli_db_path(db_arg: Optional[str]) -> Optional[str]:
    """Resolve the database path used by CLI commands.

    Priority: explicit ``--db`` > ``ONTO_DB_PATH`` > ``ONTO_AGENT_DB_PATH``
    > ``None`` (Kuzu default project-root ``.onto_data/kuzu.db``).
    """
    if db_arg:
        return db_arg
    return os.environ.get("ONTO_DB_PATH") or os.environ.get("ONTO_AGENT_DB_PATH") or None


def _cmd_scan(args: argparse.Namespace) -> int:
    from onto_agent.engine.codebase_scanner import CodebaseScanner

    target = Path(args.path).expanduser().resolve()
    if not target.is_dir():
        print(f"ERROR: scan path is not a directory: {target}", file=sys.stderr)
        return 1

    storage = _open_storage(_resolve_cli_db_path(args.db))
    try:
        storage.initialize_schema()
        scanner = CodebaseScanner(target)
        result = scanner.scan_and_ingest(storage, clear_existing=not args.keep_existing)
    except Exception as exc:  # noqa: BLE001 - CLI should print and exit cleanly
        print(f"ERROR: failed to scan codebase: {exc}", file=sys.stderr)
        return 1
    finally:
        storage.close()

    stats = result.get("stats", {})
    print(f"Scanned {target}")
    print(f"  project          : {result.get('project_name')}")
    print(f"  files            : {stats.get('files_extracted', 0)} ({result.get('files_scanned', 0)} scanned)")
    print(f"  data models      : {stats.get('data_models_extracted', 0)}")
    print(f"  contracts        : {stats.get('contracts_extracted', 0)}")
    print(f"  test cases       : {stats.get('test_cases_extracted', 0)}")
    print(f"  specs            : {stats.get('specs_extracted', 0)}")
    print(f"  entities ingested: {stats.get('total_entities_ingested', 0)}")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    import asyncio
    import json

    from onto_agent.engine import SteeringEngine

    if not args.node:
        print("ERROR: --node is required", file=sys.stderr)
        return 2

    storage = _open_storage(_resolve_cli_db_path(args.db))
    try:
        storage.initialize_schema()
        engine = SteeringEngine(storage)
        result = asyncio.run(engine.check_gate(args.rule, args.node))
    except Exception as exc:  # noqa: BLE001 - CLI should print and exit cleanly
        print(f"ERROR: failed to run gate check: {exc}", file=sys.stderr)
        return 1
    finally:
        storage.close()

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Rule   : {result.get('rule_name')}")
        print(f"Node   : {args.node}")
        print(f"Passed : {result.get('passed')}")
        print(f"Reason : {result.get('reason')}")
        for key in ("gate_check_id", "bug_id", "reflection_id", "violation_id"):
            if result.get(key):
                print(f"{key.replace('_', ' ').title()}: {result.get(key)}")

    return 0 if result.get("passed") else 1


# ---------------------------------------------------------------------------
# Architecture guard commands (DSH / agent-facing)
# ---------------------------------------------------------------------------


def _cmd_blast_radius(args: argparse.Namespace) -> int:
    import json

    from onto_agent.engine import ArchitectureGuard

    guard = ArchitectureGuard(workspace=args.path, storage=None)
    result = guard.get_blast_radius(args.target)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if not result.get("found"):
            print(f"Target not found: {args.target}")
            print(f"Workspace: {guard.workspace}")
            return 1
        print(f"Target        : {result['target']['file_path']}")
        print(f"Direct callers: {len(result['direct_callers'])}")
        for item in result["direct_callers"]:
            print(f"  - {item}")
        print(f"Indirect      : {len(result['indirect_affected'])}")
        for item in result["indirect_affected"]:
            print(f"  - {item}")
        print(f"Dependencies  : {len(result['downstream_dependencies'])}")
        for item in result["downstream_dependencies"]:
            print(f"  - {item}")
        print(f"API contracts : {len(result['api_contracts'])}")
        for item in result["api_contracts"]:
            print(f"  - {item.get('endpoint')} ({item.get('protocol')})")
        print(f"Tests         : {len(result['tests'])}")
        for item in result["tests"]:
            print(f"  - {item.get('file_path')}")
    return 0


def _cmd_compliance(args: argparse.Namespace) -> int:
    import json

    from onto_agent.engine import ArchitectureGuard

    guard = ArchitectureGuard(workspace=args.path, storage=None)
    result = guard.check_architecture_compliance(strict=args.strict)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        summary = result["summary"]
        print(f"Compliant     : {result['compliant']} (strict={result['strict']})")
        print(f"Files scanned : {summary['files_scanned']}")
        print(f"Import links  : {summary['import_links']}")
        print(f"Circular      : {summary['circular_imports']}")
        print(f"Cross-layer   : {summary['cross_layer_violations']}")
        print(f"Untested core : {summary['untested_core_classes']}")
        for v in result["violations"]:
            print(f"  [{v['severity']}] {v['message']}")
            if v.get("path"):
                print(f"       path={v['path']}")
            if v.get("source"):
                print(f"       {v['source']} -> {v.get('target')}")
    return 0 if result["compliant"] else 1


def _cmd_smart_context(args: argparse.Namespace) -> int:
    import json

    from onto_agent.engine import ArchitectureGuard

    guard = ArchitectureGuard(workspace=args.path, storage=None)
    result = guard.get_smart_context(
        args.query,
        include_docs=not args.no_docs,
        include_graph=False,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result.get("markdown", "No context found."))
        if not result.get("found"):
            return 1
    return 0


# ---------------------------------------------------------------------------
# Parser and entry point
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """Build the ``onto-agent`` argument parser."""
    parser = argparse.ArgumentParser(
        prog="onto-agent",
        description="OntoAgent - SE-Ontology Cognitive Engine CLI",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser(
        "init",
        help="Initialize a local Kuzu database and create the SPEC schema.",
        description="Initialize the local Kuzu database (.onto_data/kuzu.db by default).",
    )
    init_parser.add_argument(
        "--path",
        default=DEFAULT_DB_DIR,
        help=f"Data directory that will contain kuzu.db (default: {DEFAULT_DB_DIR})",
    )
    init_parser.set_defaults(func=_cmd_init)

    mcp_parser = subparsers.add_parser(
        "mcp",
        help="Start the OntoAgent MCP server (stdio or SSE).",
        description="Start the OntoAgent MCP server for Cursor/Claude Desktop or HTTP/SSE clients.",
    )
    mcp_parser.add_argument(
        "--transport",
        choices=("stdio", "sse"),
        default="stdio",
        help="Transport mode: stdio or sse (default: stdio)",
    )
    mcp_parser.add_argument("--host", default=DEFAULT_HOST, help="Bind host for SSE mode.")
    mcp_parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Bind port for SSE mode.")
    mcp_parser.set_defaults(func=_cmd_mcp)

    dashboard_parser = subparsers.add_parser(
        "dashboard",
        help="Start the FastAPI dashboard with API and static frontend.",
        description="Start the FastAPI dashboard, mount dashboard/dist at /, and optionally open a browser.",
    )
    dashboard_parser.add_argument("--host", default=DEFAULT_HOST, help="Bind host (default: 127.0.0.1).")
    dashboard_parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Bind port (default: 8000).")
    dashboard_parser.add_argument(
        "--open",
        action="store_true",
        help="Open http://127.0.0.1:<port> in the default browser after startup.",
    )
    dashboard_parser.set_defaults(func=_cmd_dashboard)

    seed_parser = subparsers.add_parser(
        "seed",
        help="Populate the current database with demo data.",
        description="Populate the current Kuzu database with SPEC-compliant demonstration data.",
    )
    seed_parser.add_argument(
        "--count",
        type=int,
        default=DEFAULT_SEED_COUNT,
        help=f"Number of demo tasks to create (default: {DEFAULT_SEED_COUNT})",
    )
    seed_parser.set_defaults(func=_cmd_seed)

    scan_parser = subparsers.add_parser(
        "scan",
        help="Scan a real codebase and ingest AST entities into the graph.",
        description="Scan a local codebase (Python/TS classes, API routes, tests, docs) into KùzuDB.",
    )
    scan_parser.add_argument(
        "--path",
        default=".",
        help="Directory to scan (default: current directory).",
    )
    scan_parser.add_argument(
        "--db",
        default=None,
        help="Kuzu database path (default: ONTO_DB_PATH / ONTO_AGENT_DB_PATH / .onto_data/kuzu.db).",
    )
    scan_parser.add_argument(
        "--keep-existing",
        action="store_true",
        help="Keep existing graph data instead of clearing before ingesting.",
    )
    scan_parser.set_defaults(func=_cmd_scan)

    check_parser = subparsers.add_parser(
        "check",
        help="Run an OntoAgent gate check on a graph node.",
        description="Run GateCheck_Spec_Ready / Plan_Ready / Task_Verify against a node.",
    )
    check_parser.add_argument(
        "--node",
        required=True,
        help="Node id to check (e.g. task_..., spec_..., plan_...).",
    )
    check_parser.add_argument(
        "--rule",
        default="Task_Verify",
        help="Gate rule name (default: Task_Verify; also accepts Spec_Ready / Plan_Ready).",
    )
    check_parser.add_argument(
        "--db",
        default=None,
        help="Kuzu database path (default: ONTO_DB_PATH / ONTO_AGENT_DB_PATH / .onto_data/kuzu.db).",
    )
    check_parser.add_argument(
        "--json",
        action="store_true",
        help="Print the gate result as JSON.",
    )
    check_parser.set_defaults(func=_cmd_check)

    blast_parser = subparsers.add_parser(
        "blast-radius",
        help="Show the blast radius of a file or symbol.",
        description="Compute direct callers, indirect affected modules, API contracts and tests for a target.",
    )
    blast_parser.add_argument("--target", required=True, help="File path or class/function/symbol name.")
    blast_parser.add_argument("--path", default=".", help="Workspace directory to scan (default: current directory).")
    blast_parser.add_argument("--json", action="store_true", help="Print JSON output.")
    blast_parser.set_defaults(func=_cmd_blast_radius)

    compliance_parser = subparsers.add_parser(
        "compliance",
        help="Check architecture compliance of the workspace.",
        description="Detect circular imports, cross-layer violations and untested core classes.",
    )
    compliance_parser.add_argument("--path", default=".", help="Workspace directory to scan (default: current directory).")
    compliance_parser.add_argument("--strict", dest="strict", action="store_true", default=True, help="Treat untested core classes as violations (default).")
    compliance_parser.add_argument("--no-strict", dest="strict", action="store_false", help="Report untested classes as warnings only.")
    compliance_parser.add_argument("--json", action="store_true", help="Print JSON output.")
    compliance_parser.set_defaults(func=_cmd_compliance)

    context_parser = subparsers.add_parser(
        "context",
        help="Get smart graph context for a symbol before editing.",
        description="Extract definition, imports, callers, API contracts, tests and related docs for a symbol.",
    )
    context_parser.add_argument("--query", required=True, help="Symbol, class name or file path.")
    context_parser.add_argument("--path", default=".", help="Workspace directory to scan (default: current directory).")
    context_parser.add_argument("--no-docs", action="store_true", help="Skip related document lookup.")
    context_parser.add_argument("--json", action="store_true", help="Print JSON output.")
    context_parser.set_defaults(func=_cmd_smart_context)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Entry point for the ``onto-agent`` console script."""
    # Windows terminals commonly use GBK/cp936; force UTF-8 so Chinese docs,
    # emoji icons and JSON payloads can be printed without UnicodeEncodeError.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    parser = build_parser()
    args = parser.parse_args(argv)
    func = getattr(args, "func", None)
    if func is None:
        parser.print_help()
        return 1
    return func(args)


if __name__ == "__main__":
    sys.exit(main())
