"""Tests for the unified OntoAgent CLI (Ticket-02)."""
from __future__ import annotations

from pathlib import Path

import pytest

from onto_agent.cli import build_parser, get_static_dir, main
from onto_agent.storage.kuzu_store import KuzuGraphStorage


def test_parser_accepts_init_path(tmp_path: Path) -> None:
    parser = build_parser()
    args = parser.parse_args(["init", "--path", str(tmp_path)])
    assert args.command == "init"
    assert args.path == str(tmp_path)


def test_parser_accepts_mcp_stdio_transport() -> None:
    parser = build_parser()
    args = parser.parse_args(["mcp", "--transport", "stdio"])
    assert args.command == "mcp"
    assert args.transport == "stdio"
    assert args.port == 8000


def test_parser_accepts_dashboard_port_and_open() -> None:
    parser = build_parser()
    args = parser.parse_args(["dashboard", "--port", "8000", "--open"])
    assert args.command == "dashboard"
    assert args.port == 8000
    assert args.open is True


def test_parser_accepts_seed_count() -> None:
    parser = build_parser()
    args = parser.parse_args(["seed", "--count", "10"])
    assert args.command == "seed"
    assert args.count == 10


def test_help_lists_four_subcommands(capsys) -> None:
    parser = build_parser()
    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["--help"])
    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    for command in ("init", "mcp", "dashboard", "seed"):
        assert command in captured.out


def test_init_creates_kuzu_db(tmp_path: Path, capsys) -> None:
    rc = main(["init", "--path", str(tmp_path)])
    assert rc == 0
    db_path = tmp_path / "kuzu.db"
    assert db_path.exists()

    captured = capsys.readouterr()
    assert "Initialized OntoAgent Kuzu database" in captured.out

    # The created database is usable immediately.
    store = KuzuGraphStorage(str(db_path))
    try:
        rows = store.execute_cypher("MATCH (n) RETURN count(n) AS cnt")
        assert int(rows[0]["cnt"]) == 0
    finally:
        store.close()


def test_seed_writes_spec_compliant_demo_data(tmp_path: Path, monkeypatch, capsys) -> None:
    db_path = tmp_path / "seed.db"
    monkeypatch.setenv("ONTO_AGENT_DB_PATH", str(db_path))

    rc = main(["seed", "--count", "10"])
    assert rc == 0

    captured = capsys.readouterr()
    assert "Seeded demo data:" in captured.out
    assert "10 tasks" in captured.out

    store = KuzuGraphStorage()
    try:
        rows = store.execute_cypher("MATCH (n) RETURN count(n) AS cnt")
        assert int(rows[0]["cnt"]) > 0

        task_rows = store.execute_cypher("MATCH (n:Task) RETURN count(n) AS cnt")
        assert int(task_rows[0]["cnt"]) == 10

        plan_rows = store.execute_cypher("MATCH (n:Plan) RETURN count(n) AS cnt")
        assert int(plan_rows[0]["cnt"]) == 3

        case_rows = store.execute_cypher("MATCH (n:TestCase) RETURN count(n) AS cnt")
        assert int(case_rows[0]["cnt"]) == 10
    finally:
        store.close()


def test_get_static_dir_returns_existing_directory() -> None:
    static_dir = get_static_dir()
    assert static_dir.is_dir()
    assert (static_dir / "index.html").is_file()


def test_get_static_dir_env_override(tmp_path: Path, monkeypatch) -> None:
    override = tmp_path / "custom-static"
    override.mkdir()
    monkeypatch.setenv("ONTO_STATIC_DIR", str(override))

    assert get_static_dir() == override.resolve()


def test_dashboard_app_mounts_static_frontend(tmp_path: Path, monkeypatch) -> None:
    from fastapi.testclient import TestClient

    from onto_agent.cli import build_dashboard_app

    monkeypatch.setenv("ONTO_AGENT_DB_PATH", str(tmp_path / "dash.db"))

    app = build_dashboard_app()
    client = TestClient(app)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    index = client.get("/")
    assert index.status_code == 200
    assert "text/html" in index.headers["content-type"]
    assert "<!doctype html>" in index.text.lower()


def test_parser_accepts_scan_and_check() -> None:
    parser = build_parser()
    scan_args = parser.parse_args(["scan", "--path", "/tmp/repo", "--db", "/tmp/db"])
    assert scan_args.command == "scan"
    assert scan_args.path == "/tmp/repo"
    assert scan_args.db == "/tmp/db"
    assert scan_args.keep_existing is False

    check_args = parser.parse_args(
        ["check", "--node", "task_1", "--rule", "Task_Verify", "--json"]
    )
    assert check_args.command == "check"
    assert check_args.node == "task_1"
    assert check_args.rule == "Task_Verify"
    assert check_args.json is True


def test_help_lists_all_subcommands(capsys) -> None:
    parser = build_parser()
    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["--help"])
    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    for command in (
        "init",
        "mcp",
        "dashboard",
        "seed",
        "scan",
        "check",
        "blast-radius",
        "compliance",
        "context",
    ):
        assert command in captured.out


def test_scan_ingests_real_codebase(tmp_path: Path, capsys) -> None:
    repo = tmp_path / "repo"
    (repo / "src" / "app").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "src" / "app" / "service.py").write_text(
        "class UserService:\n    def get(self):\n        return 1\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_service.py").write_text(
        "def test_get():\n    assert True\n",
        encoding="utf-8",
    )

    db_path = tmp_path / "scan.db"
    rc = main(["scan", "--path", str(repo), "--db", str(db_path)])
    assert rc == 0

    captured = capsys.readouterr()
    assert "Scanned" in captured.out
    assert "entities ingested" in captured.out

    store = KuzuGraphStorage(str(db_path))
    try:
        rows = store.execute_cypher("MATCH (n) RETURN count(n) AS cnt")
        assert int(rows[0]["cnt"]) > 0
        tasks = store.execute_cypher("MATCH (n:Task) RETURN count(n) AS cnt")
        assert int(tasks[0]["cnt"]) >= 1
    finally:
        store.close()


def test_check_returns_fail_for_unverified_task(tmp_path: Path, capsys) -> None:
    db_path = tmp_path / "check.db"
    store = KuzuGraphStorage(str(db_path))
    try:
        task_id = store.create_node(
            "Task",
            {
                "title": "Unverified",
                "action_type": "code_generation",
                "target_files": ["a.py"],
                "status": "todo",
            },
        )
    finally:
        store.close()

    rc = main(["check", "--node", task_id, "--rule", "Task_Verify", "--db", str(db_path)])
    assert rc == 1  # gate failure should be a non-zero exit code

    captured = capsys.readouterr()
    assert "Passed : False" in captured.out
