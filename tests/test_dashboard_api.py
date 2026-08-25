"""Tests for Ticket-01: live Kùzu storage pipeline vs Mock fallback."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

# Import the dashboard API module from dashboard/api_server.py
DASHBOARD = ROOT / "dashboard"
if str(DASHBOARD) not in sys.path:
    sys.path.insert(0, str(DASHBOARD))

from fastapi.testclient import TestClient  # noqa: E402

from api_server import _reset_runtime, app  # noqa: E402
from onto_agent.storage.kuzu_store import KuzuGraphStorage  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Ensure each test controls ONTO_DB_PATH and resets cached storage."""
    monkeypatch.delenv("ONTO_DB_PATH", raising=False)
    monkeypatch.delenv("ONTO_AGENT_DB_PATH", raising=False)
    _reset_runtime()
    yield
    _reset_runtime()


def test_mock_fallback_when_database_is_empty(tmp_path: Path, monkeypatch) -> None:
    """Given an empty Kùzu DB, /api/topology falls back to mock_demo."""
    db_path = tmp_path / "empty.db"
    monkeypatch.setenv("ONTO_DB_PATH", str(db_path))
    _reset_runtime()

    client = TestClient(app)

    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["dataSource"] == "mock_demo"

    schema = client.get("/api/schema").json()
    assert schema["dataSource"] == "mock_demo"
    assert schema["classes"][0]["instanceCount"] >= 0

    topo = client.get("/api/topology").json()
    assert topo["dataSource"] == "mock_demo"
    assert len(topo["nodes"]) > 0
    assert len(topo["links"]) > 0

    version = client.get("/api/topology/version").json()
    assert version["revision_id"].startswith("mock:")
    assert version["dataSource"] == "mock_demo"
    assert version["node_count"] == len(topo["nodes"])


def test_live_kuzu_mode_reads_real_entities(tmp_path: Path, monkeypatch) -> None:
    """Given 1 Project + 2 Tasks in Kùzu, /api/topology returns the real nodes."""
    db_path = tmp_path / "live.db"
    store = KuzuGraphStorage(str(db_path))
    project_id = store.create_node(
        "Project",
        {"name": "Ticket-01 Project", "repo_url": "https://git.example.com/onto-agent"},
    )
    task1_id = store.create_node(
        "Task",
        {
            "title": "Implement JWT middleware",
            "action_type": "code_generation",
            "target_files": ["src/auth.py"],
            "status": "todo",
        },
    )
    task2_id = store.create_node(
        "Task",
        {
            "title": "Write auth tests",
            "action_type": "test",
            "target_files": ["tests/test_auth.py"],
            "status": "todo",
        },
    )
    store.close()

    monkeypatch.setenv("ONTO_DB_PATH", str(db_path))
    _reset_runtime()

    client = TestClient(app)

    topo = client.get("/api/topology").json()
    assert topo["dataSource"] == "live_kuzu"
    assert len(topo["nodes"]) == 3
    assert {n["id"] for n in topo["nodes"]} == {project_id, task1_id, task2_id}

    project = next(n for n in topo["nodes"] if n["class"] == "Project")
    assert project["label"] == "Ticket-01 Project"
    assert project["properties"]["name"] == "Ticket-01 Project"
    assert project["properties"]["repo_url"] == "https://git.example.com/onto-agent"

    task = next(n for n in topo["nodes"] if n["id"] == task1_id)
    assert task["properties"]["target_files"] == ["src/auth.py"]

    schema = client.get("/api/schema").json()
    assert schema["dataSource"] == "live_kuzu"
    counts = {c["className"]: c["instanceCount"] for c in schema["classes"]}
    assert counts["Project"] == 1
    assert counts["Task"] == 2

    version = client.get("/api/topology/version").json()
    assert version["revision_id"].startswith("kuzu:")
    assert version["node_count"] == 3
    assert version["link_count"] == 0
    assert version["dataSource"] == "live_kuzu"


def test_topology_version_endpoint_returns_revision_id(tmp_path: Path, monkeypatch) -> None:
    """The version endpoint is the frontend polling source."""
    db_path = tmp_path / "version.db"
    monkeypatch.setenv("ONTO_DB_PATH", str(db_path))
    _reset_runtime()

    client = TestClient(app)
    version = client.get("/api/topology/version").json()
    assert "revision_id" in version
    assert "node_count" in version
    assert "link_count" in version
    assert "dataSource" in version
    assert "generated_at" in version


def test_workbench_create_task_gatecheck_and_export(tmp_path: Path, monkeypatch) -> None:
    """Ticket-09 workbench: create task -> gatecheck -> export prompt."""
    db_path = tmp_path / "workbench.db"
    monkeypatch.setenv("ONTO_DB_PATH", str(db_path))
    _reset_runtime()

    client = TestClient(app)

    created = client.post(
        "/api/workbench/create_task",
        json={"title": "Implement auth middleware", "goal": "Secure login flow"},
    ).json()
    assert created["status"] == "success"
    task_id = created["task_id"]
    assert task_id.startswith("task_")

    gate = client.post(
        "/api/workbench/run_gatecheck",
        json={"task_id": task_id, "rule_name": "Task_Verify"},
    ).json()
    assert gate.get("passed") is False
    assert gate.get("bug_id", "").startswith("bug_")
    assert gate.get("reflection_id", "").startswith("reflection_")

    prompt = client.get(f"/api/workbench/export_prompt?task_id={task_id}").json()
    assert prompt["status"] == "success"
    assert "# Task Context" in prompt["prompt"]


def test_workbench_scan_small_directory(tmp_path: Path, monkeypatch) -> None:
    """Ticket-09 workbench: scan a small real directory and ingest AST entities."""
    db_path = tmp_path / "scan.db"
    monkeypatch.setenv("ONTO_DB_PATH", str(db_path))
    _reset_runtime()

    repo = tmp_path / "mini_repo"
    repo.mkdir()
    (repo / "module.py").write_text(
        "class DemoService:\n"
        "    def run(self):\n"
        "        return 42\n",
        encoding="utf-8",
    )
    (repo / "test_demo.py").write_text(
        "def test_demo():\n    assert DemoService().run() == 42\n",
        encoding="utf-8",
    )

    client = TestClient(app)
    result = client.post(
        "/api/workbench/scan",
        json={"directory_path": str(repo)},
    ).json()
    assert result.get("status") == "success"
    assert result.get("stats", {}).get("total_entities_ingested", 0) > 0
    assert result.get("project_name") == "mini_repo"

