"""Unit tests for the OntoAgent Kùzu storage adapter (Track 1)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Make ``import onto_agent`` work when pytest is run directly from the repo
# root without installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

pytest.importorskip("kuzu")

from onto_agent.storage.base import (  # noqa: E402
    InvalidEntityError,
    InvalidRelationError,
    NodeNotFoundError,
    RelationAlreadyExistsError,
    RelationConstraintError,
    StorageError,
)
from onto_agent.storage.kuzu_store import KuzuGraphStorage  # noqa: E402


@pytest.fixture()
def store(tmp_path: Path) -> KuzuGraphStorage:
    db_path = tmp_path / "kuzu.db"
    s = KuzuGraphStorage(db_path)
    yield s
    s.close()


def create_project(store: KuzuGraphStorage, name: str = "OntoAgent") -> str:
    return store.create_node(
        "Project",
        {"name": name, "repo_url": "https://github.com/acme/onto-agent"},
    )


def test_entity_creation_and_pk_format(store: KuzuGraphStorage) -> None:
    project_id = create_project(store)
    assert project_id.startswith("project_")
    uuid_suffix = project_id[len("project_"):]
    assert len(uuid_suffix) == 36

    node = store.get_node(project_id)
    assert node is not None
    assert node["_label"] == "Project"
    assert node["id"] == project_id
    assert node["name"] == "OntoAgent"
    assert node["repo_url"] == "https://github.com/acme/onto-agent"
    assert "created_at" in node

    # Pydantic validation rejects extra/unknown fields.
    with pytest.raises(InvalidEntityError):
        store.create_node("Project", {"name": "X", "repo_url": "r", "extra_field": 1})


def test_entity_creation_round_trip_with_enum_and_list(store: KuzuGraphStorage) -> None:
    task_id = store.create_node(
        "Task",
        {
            "title": "Implement auth middleware",
            "action_type": "code_generation",
            "target_files": ["src/middleware/auth.py", "tests/test_auth.py"],
            "status": "todo",
        },
    )
    assert task_id.startswith("task_")
    task = store.get_node(task_id)
    assert task is not None
    assert task["action_type"] == "code_generation"
    assert task["target_files"] == ["src/middleware/auth.py", "tests/test_auth.py"]
    assert task["status"] == "todo"

    testrun_id = store.create_node(
        "TestRun",
        {"outcome": "PASS", "duration_ms": 42, "stdout_log": "ok"},
    )
    assert testrun_id.startswith("testrun_")
    testrun = store.get_node(testrun_id)
    assert testrun["outcome"] == "PASS"
    assert testrun["duration_ms"] == 42


def test_relation_creation_and_get_links(store: KuzuGraphStorage) -> None:
    project_id = create_project(store)
    idea_id = store.create_node("Idea", {"raw_content": "AI coding memory", "source": "user_input"})
    feature_id = store.create_node(
        "Feature", {"title": "Graph memory", "priority": "P0", "status": "draft"}
    )

    store.create_link(project_id, "HAS_IDEA", idea_id)
    store.create_link(project_id, "HAS_FEATURE", feature_id)

    links = store.get_links(rel_type="HAS_IDEA")
    assert len(links) == 1
    assert links[0]["rel_type"] == "HAS_IDEA"
    assert links[0]["source_id"] == project_id
    assert links[0]["target_id"] == idea_id

    links = store.get_links(source_id=project_id)
    assert len(links) == 2
    assert {link["rel_type"] for link in links} == {"HAS_IDEA", "HAS_FEATURE"}


def test_multi_hop_cypher_query(store: KuzuGraphStorage) -> None:
    project_id = create_project(store)
    spec_id = store.create_node(
        "Spec",
        {
            "title": "Auth spec",
            "markdown_content": "# Auth",
            "version": "v1.0.0",
            "status": "approved",
        },
    )
    plan_id = store.create_node(
        "Plan",
        {"goal": "Implement auth", "execution_strategy": "serial", "status": "in_progress"},
    )
    task_id = store.create_node(
        "Task",
        {
            "title": "Implement JWT middleware",
            "action_type": "code_generation",
            "target_files": ["src/auth.py"],
            "status": "todo",
        },
    )
    contract_id = store.create_node(
        "Contract",
        {
            "protocol": "HTTP_REST",
            "endpoint": "/api/v1/auth/login",
            "request_schema": {"username": "string"},
            "response_schema": {"token": "string"},
        },
    )
    steering_id = store.create_node(
        "Steering",
        {"guideline": "Never log secrets", "level": "MANDATORY_HARD", "active": True},
    )

    # Spec -> Plan -> Task, Plan -> Contract, Task -> Steering
    store.create_link(project_id, "HAS_FEATURE",
                      store.create_node("Feature", {"title": "Auth", "priority": "P1", "status": "done"}))
    store.create_link(plan_id, "ESTABLISHES_CONTRACT", contract_id)
    store.create_link(spec_id, "DECOMPOSES_TO", plan_id)
    store.create_link(plan_id, "BREAKS_DOWN_INTO", task_id)
    store.create_link(task_id, "GOVERNED_BY", steering_id)

    rows = store.query_cypher(
        """
        MATCH (t:Task {id: $task_id})
        OPTIONAL MATCH (p:Plan)-[:BREAKS_DOWN_INTO]->(t)
        OPTIONAL MATCH (s:Spec)-[:DECOMPOSES_TO]->(p)
        OPTIONAL MATCH (p)-[:ESTABLISHES_CONTRACT]->(c:Contract)
        OPTIONAL MATCH (t)-[:GOVERNED_BY]->(st:Steering {active: true})
        RETURN t.id AS task_id, p.id AS plan_id, s.id AS spec_id,
               c.id AS contract_id, st.id AS steering_id
        """,
        {"task_id": task_id},
    )
    assert len(rows) == 1
    row = rows[0]
    assert row["task_id"] == task_id
    assert row["plan_id"] == plan_id
    assert row["spec_id"] == spec_id
    assert row["contract_id"] == contract_id
    assert row["steering_id"] == steering_id


def test_node_update(store: KuzuGraphStorage) -> None:
    task_id = store.create_node(
        "Task",
        {
            "title": "Fix bug",
            "action_type": "bug_fix",
            "target_files": ["src/bug.py"],
            "status": "todo",
        },
    )
    updated = store.update_node(task_id, {"status": "success", "target_files": ["src/bug.py", "tests/test_bug.py"]})
    assert updated["status"] == "success"
    assert updated["target_files"] == ["src/bug.py", "tests/test_bug.py"]

    node = store.get_node(task_id)
    assert node is not None
    assert node["status"] == "success"

    with pytest.raises(NodeNotFoundError):
        store.update_node("task_00000000-0000-0000-0000-000000000000", {"status": "todo"})


def test_node_delete_cascade(store: KuzuGraphStorage) -> None:
    project_id = create_project(store)
    idea_id = store.create_node("Idea", {"raw_content": "idea", "source": "agent_brainstorm"})
    store.create_link(project_id, "HAS_IDEA", idea_id)

    store.delete_node(project_id)

    assert store.get_node(project_id) is None
    # HAS_IDEA is CASCADE: the Idea is deleted along with the Project.
    assert store.get_node(idea_id) is None


def test_node_delete_restrict(store: KuzuGraphStorage) -> None:
    feature_id = store.create_node(
        "Feature", {"title": "Login", "priority": "P1", "status": "draft"}
    )
    spec_id = store.create_node(
        "Spec",
        {
            "title": "Login spec",
            "markdown_content": "# Login",
            "version": "v1",
            "status": "draft",
        },
    )
    store.create_link(feature_id, "FORMALIZED_BY", spec_id)

    # FORMALIZED_BY is RESTRICT: deleting the source is blocked while the
    # outgoing relation still exists.
    with pytest.raises(RelationConstraintError):
        store.delete_node(feature_id)

    # The Spec target can still be deleted (edge is removed with it).
    store.delete_node(spec_id)
    assert store.get_node(spec_id) is None


def test_relation_exception_paths(store: KuzuGraphStorage) -> None:
    project_id = create_project(store)
    idea_id = store.create_node("Idea", {"raw_content": "idea", "source": "user_input"})
    task_id = store.create_node(
        "Task",
        {"title": "T", "action_type": "test", "target_files": ["t.py"], "status": "todo"},
    )

    # Unknown relation type.
    with pytest.raises(InvalidRelationError):
        store.create_link(project_id, "DOES_NOT_EXIST", idea_id)

    # Wrong source/target types.
    with pytest.raises(InvalidRelationError):
        store.create_link(project_id, "HAS_IDEA", task_id)  # target must be Idea
    with pytest.raises(InvalidRelationError):
        store.create_link(task_id, "HAS_IDEA", idea_id)  # source must be Project

    # Missing endpoints.
    with pytest.raises(NodeNotFoundError):
        store.create_link(project_id, "HAS_IDEA", "idea_00000000-0000-0000-0000-000000000000")

    # Duplicate relation.
    store.create_link(project_id, "HAS_IDEA", idea_id)
    with pytest.raises(RelationAlreadyExistsError):
        store.create_link(project_id, "HAS_IDEA", idea_id)


def test_invalid_entity_and_cypher_exception_paths(store: KuzuGraphStorage) -> None:
    with pytest.raises(InvalidEntityError):
        store.create_node("NotAnEntity", {})
    with pytest.raises(InvalidEntityError):
        store.create_node("Task", {"title": "Missing fields"})
    with pytest.raises(InvalidEntityError):
        store.create_node(
            "Task",
            {
                "title": "Bad status",
                "action_type": "code_generation",
                "target_files": ["a.py"],
                "status": "not-a-status",
            },
        )

    assert store.get_node("project_00000000-0000-0000-0000-000000000000") is None
    with pytest.raises(NodeNotFoundError):
        store.delete_node("project_00000000-0000-0000-0000-000000000000")

    with pytest.raises(StorageError):
        store.query_cypher("NOT A VALID CYPHER")


def test_reflection_and_governed_by_star_relations(store: KuzuGraphStorage) -> None:
    task_id = store.create_node(
        "Task",
        {
            "title": "Star relation task",
            "action_type": "test",
            "target_files": ["t.py"],
            "status": "failed",
        },
    )
    reflection_id = store.create_node(
        "Reflection",
        {
            "trigger_event": "Test failed",
            "root_cause": "null pointer",
            "lesson_learned": "check nulls",
            "corrective_strategy": "add guard clauses",
        },
    )
    store.create_link(task_id, "CRITIQUED_BY", reflection_id)

    links = store.get_links(source_id=task_id, rel_type="CRITIQUED_BY")
    assert len(links) == 1
    assert links[0]["target_id"] == reflection_id

    rows = store.query_cypher(
        "MATCH (t:Task)-[:CRITIQUED_BY]->(r:Reflection) RETURN t.id AS task_id, r.id AS reflection_id"
    )
    assert rows == [{"task_id": task_id, "reflection_id": reflection_id}]
