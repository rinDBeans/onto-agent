"""High-level fluent Python SDK for OntoAgent.

This module provides :class:`OntoClient` (synchronous) and
:class:`AsyncOntoClient` (asynchronous) clients with strong-typed sub-managers
(``projects``, ``specs``, ``plans``, ``tasks``, ``steerings``,
``reflections``), a graph-aware :meth:`OntoClient.link` helper and the
:class:`TaskSession` context manager for task-local cognitive operations.
"""

from __future__ import annotations

import asyncio
from typing import Any, Optional

from onto_agent.engine import (
    ContextSubgraphExtractor,
    ReflectionEngine,
    SteeringEngine,
)
from onto_agent.storage.base import NodeNotFoundError
from onto_agent.storage.kuzu_store import KuzuGraphStorage

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ACTION_TYPE_ALIASES: dict[str, str] = {
    "implement": "code_generation",
    "implementation": "code_generation",
    "code": "code_generation",
    "generate_code": "code_generation",
    "coding": "code_generation",
    "fix": "bug_fix",
    "bugfix": "bug_fix",
    "bug_fix": "bug_fix",
}

# Defaults applied when the caller only supplies a subset of the SPEC-required
# fields.  Fields with Pydantic ``default_factory`` values are intentionally
# omitted so the storage layer keeps generating them.
_DEFAULTS: dict[str, dict[str, Any]] = {
    "Project": {"name": "Untitled Project", "repo_url": ""},
    "Idea": {"raw_content": "", "source": "user_input"},
    "Feature": {"title": "Untitled Feature", "priority": "P2", "status": "draft"},
    "Spec": {"title": "Untitled Spec", "markdown_content": "", "version": "0.1.0", "status": "draft"},
    "UserStory": {"as_a": "", "i_want": "", "so_that": ""},
    "AcceptanceScenario": {"given": "", "when": "", "then": ""},
    "ClarifyQuestion": {"question": ""},
    "AnalysisReport": {"summary": "", "risk_level": "low"},
    "ArchiveReport": {"summary": ""},
    "Plan": {"goal": "", "execution_strategy": "", "status": "pending"},
    "Task": {"title": "Untitled Task", "action_type": "code_generation", "target_files": [], "status": "todo"},
    "DataModel": {"entity_name": "", "schema_definition": ""},
    "ADR": {"title": "", "context": "", "decision": "", "consequences": "", "status": "proposed"},
    "Contract": {"protocol": "HTTP_REST", "endpoint": "", "request_schema": {}, "response_schema": {}},
    "Checklist": {"category": ""},
    "ChecklistItem": {"text": "", "checked": False},
    "TestSuite": {"suite_name": "", "scope": ""},
    "TestCase": {"name": "", "steps": "", "expected_output": ""},
    "TestRun": {"outcome": "PASS", "duration_ms": 0, "stdout_log": ""},
    "Bug": {"title": "Untitled Bug", "root_cause": "", "severity": "MAJOR", "status": "open"},
    "GateCheck": {"rule_name": "", "passed": False, "reason": ""},
    "ComplianceViolation": {"policy_name": "", "severity": "MEDIUM", "violation_detail": ""},
    "JenkinsJob": {"job_name": "", "branch": ""},
    "JenkinsBuild": {"build_number": 0, "result": ""},
    "JenkinsBuildLog": {"log_chunk": ""},
    "ServiceLog": {"level": "INFO", "message": "", "trace_id": ""},
    "ExecutionLog": {"step_name": "", "agent_action": ""},
    "Metric": {"name": "", "value": 0.0, "unit": ""},
    "Dimension": {"dimension_key": "", "dimension_value": ""},
    "Steering": {"guideline": "", "level": "ADVISORY_SOFT", "active": True},
    "Reflection": {"trigger_event": "", "root_cause": "", "lesson_learned": "", "corrective_strategy": ""},
}


# ---------------------------------------------------------------------------
# Public value objects
# ---------------------------------------------------------------------------

class EntityView:
    """Lightweight attribute-access wrapper around a storage node dict.

    Returned by every CRUD manager method.  The object is intentionally thin:
    it does not re-validate against the Pydantic models; the storage layer has
    already done that.  Use :meth:`to_dict` for a plain ``dict``.
    """

    def __init__(self, data: dict[str, Any]) -> None:
        self._data = dict(data or {})

    @property
    def id(self) -> str:
        return str(self._data.get("id", ""))

    @property
    def class_name(self) -> str:
        return str(self._data.get("_label") or self._data.get("class_name") or "")

    @property
    def label(self) -> str:
        """Alias for :attr:`class_name`."""
        return self.class_name

    def __getattr__(self, name: str) -> Any:
        # Avoid recursive lookups during pickling/copying.
        data = self.__dict__.get("_data", {})
        if name in data:
            return data[name]
        raise AttributeError(f"{type(self).__name__!s} has no attribute {name!r}")

    def __getitem__(self, key: str) -> Any:
        return self._data[key]

    def __contains__(self, key: str) -> bool:
        return key in self._data

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def keys(self) -> Any:
        return self._data.keys()

    def values(self) -> Any:
        return self._data.values()

    def items(self) -> Any:
        return self._data.items()

    def to_dict(self) -> dict[str, Any]:
        """Return a shallow copy of the wrapped node dict."""
        return dict(self._data)

    def __repr__(self) -> str:
        class_name = self.class_name or "Entity"
        return f"<{type(self).__name__} {class_name} id={self.id!r}>"


class GateCheckResult:
    """Structured result returned by :meth:`TaskSession.check_gates`.

    The object has convenient ``passed`` and ``violations`` attributes; the
    full engine result (including any generated Bug/Reflection ids) is kept in
    :attr:`raw`.
    """

    def __init__(
        self,
        passed: bool,
        rule_name: str,
        reason: str,
        violations: Optional[list[dict[str, Any]]] = None,
        raw: Optional[dict[str, Any]] = None,
    ) -> None:
        self.passed = bool(passed)
        self.rule_name = rule_name
        self.reason = reason
        self.violations = list(violations or [])
        self.raw = dict(raw or {})

    @classmethod
    def from_engine(cls, raw: dict[str, Any]) -> "GateCheckResult":
        violations: list[dict[str, Any]] = []
        if not raw.get("passed"):
            violation: dict[str, Any] = {
                "rule_name": raw.get("rule_name", ""),
                "reason": raw.get("reason", ""),
            }
            if raw.get("violation_id") is not None:
                violation["violation_id"] = raw["violation_id"]
            if raw.get("bug_id") is not None:
                violation["bug_id"] = raw["bug_id"]
            if raw.get("reflection_id") is not None:
                violation["reflection_id"] = raw["reflection_id"]
            if raw.get("blocked_action") is not None:
                violation["blocked_action"] = raw["blocked_action"]
            if raw.get("violating_story_ids") is not None:
                violation["violating_story_ids"] = raw["violating_story_ids"]
            violations.append(violation)
        return cls(
            passed=bool(raw.get("passed", False)),
            rule_name=str(raw.get("rule_name", "")),
            reason=str(raw.get("reason", "")),
            violations=violations,
            raw=raw,
        )

    def __bool__(self) -> bool:
        return self.passed

    def __repr__(self) -> str:
        return f"<GateCheckResult rule={self.rule_name!r} passed={self.passed!r} violations={len(self.violations)}>"


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _normalize_properties(class_name: str, properties: dict[str, Any]) -> dict[str, Any]:
    """Normalise caller-provided properties (aliases/coercions) in place."""
    props = dict(properties)

    if class_name == "Task":
        action_type = props.get("action_type")
        if isinstance(action_type, str) and action_type in ACTION_TYPE_ALIASES:
            props["action_type"] = ACTION_TYPE_ALIASES[action_type]
        target_files = props.get("target_files")
        if isinstance(target_files, str):
            props["target_files"] = [target_files]

    if class_name == "Steering":
        # Steering level values must be the SPEC upper-case strings.
        level = props.get("level")
        if isinstance(level, str):
            upper = level.upper()
            if upper in ("MANDATORY_HARD", "ADVISORY_SOFT"):
                props["level"] = upper

    return props


def _prepare_properties(class_name: str, properties: dict[str, Any]) -> dict[str, Any]:
    """Merge user properties over class defaults and normalise known aliases."""
    props: dict[str, Any] = {}
    defaults = _DEFAULTS.get(class_name, {})
    for key, value in defaults.items():
        if key not in properties:
            props[key] = value
    props.update(properties)
    return _normalize_properties(class_name, props)


def _resolve_node_id(node: Any) -> str:
    """Return the graph node id for an object, dict, or id string."""
    if isinstance(node, str):
        return node
    if isinstance(node, EntityView):
        return node.id
    if isinstance(node, dict):
        for key in ("id", "node_id"):
            if node.get(key) is not None:
                return str(node[key])
        raise ValueError(f"Cannot resolve node id from dict without 'id': {node!r}")
    node_id = getattr(node, "id", None)
    if node_id is not None:
        return str(node_id)
    raise TypeError(
        f"source/target must be an id string, EntityView, dict with 'id', "
        f"or an object with an 'id' attribute; got {type(node).__name__}"
    )


def _quote_label(label: str) -> str:
    """Backtick-quote a Kùzu label/table name."""
    return f"`{label}`"


# ---------------------------------------------------------------------------
# Entity managers
# ---------------------------------------------------------------------------

class EntityManager:
    """Synchronous CRUD manager for one ontology entity class."""

    def __init__(self, client: "OntoClient", class_name: str) -> None:
        self._client = client
        self.class_name = class_name

    # -- CRUD ----------------------------------------------------------
    def create(self, **properties: Any) -> EntityView:
        """Create a new entity and return it as an :class:`EntityView`."""
        props = _prepare_properties(self.class_name, properties)
        node_id = self._client.storage.create_node(self.class_name, props)
        node = self._client.storage.get_node(node_id)
        if node is None:  # pragma: no cover - storage just created it
            raise RuntimeError(f"Storage did not return node after creating {self.class_name} {node_id!r}")
        return EntityView(node)

    def get(self, node_id: str) -> Optional[EntityView]:
        """Return the entity with ``node_id``, or ``None`` if missing."""
        node = self._client.storage.get_node(str(node_id))
        return EntityView(node) if node is not None else None

    def list(self, limit: Optional[int] = None) -> list[EntityView]:
        """Return all entities of this class, ordered by id."""
        query = f"MATCH (n:{_quote_label(self.class_name)}) RETURN n ORDER BY n.id"
        if limit is not None:
            query += f" LIMIT {int(limit)}"
        rows = self._client.storage.query_cypher(query)
        return [EntityView(row["n"]) for row in rows if isinstance(row.get("n"), dict)]

    def update(self, node_id: str, **properties: Any) -> EntityView:
        """Update mutable fields and return the refreshed entity."""
        props = _normalize_properties(self.class_name, properties)
        props.pop("id", None)
        updated = self._client.storage.update_node(str(node_id), props)
        return EntityView(updated)

    def delete(self, node_id: str) -> None:
        """Delete the entity, applying the SPEC cascade semantics."""
        self._client.storage.delete_node(str(node_id))


class AsyncEntityManager:
    """Asynchronous CRUD manager for one ontology entity class."""

    def __init__(self, client: "AsyncOntoClient", class_name: str) -> None:
        self._client = client
        self.class_name = class_name

    # -- CRUD ----------------------------------------------------------
    async def create(self, **properties: Any) -> EntityView:
        props = _prepare_properties(self.class_name, properties)
        node_id = await self._client._run_storage(self._client.storage.create_node, self.class_name, props)
        node = await self._client._run_storage(self._client.storage.get_node, node_id)
        if node is None:  # pragma: no cover
            raise RuntimeError(f"Storage did not return node after creating {self.class_name} {node_id!r}")
        return EntityView(node)

    async def get(self, node_id: str) -> Optional[EntityView]:
        node = await self._client._run_storage(self._client.storage.get_node, str(node_id))
        return EntityView(node) if node is not None else None

    async def list(self, limit: Optional[int] = None) -> list[EntityView]:
        query = f"MATCH (n:{_quote_label(self.class_name)}) RETURN n ORDER BY n.id"
        if limit is not None:
            query += f" LIMIT {int(limit)}"
        rows = await self._client._run_storage(self._client.storage.query_cypher, query)
        return [EntityView(row["n"]) for row in rows if isinstance(row.get("n"), dict)]

    async def update(self, node_id: str, **properties: Any) -> EntityView:
        props = _normalize_properties(self.class_name, properties)
        props.pop("id", None)
        updated = await self._client._run_storage(self._client.storage.update_node, str(node_id), props)
        return EntityView(updated)

    async def delete(self, node_id: str) -> None:
        await self._client._run_storage(self._client.storage.delete_node, str(node_id))


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------

class TaskSession:
    """Synchronous context manager for a task's cognitive session.

    Entering the context automatically extracts the 2-hop task subgraph via
    :class:`ContextSubgraphExtractor`; use :meth:`get_context` for the
    rendered Markdown, :meth:`check_gates` for a gate result object, and
    :meth:`record_reflection` to persist a lesson learned.
    """

    def __init__(self, client: "OntoClient", task_id: str) -> None:
        self._client = client
        self._task_id = str(task_id)
        self._context: dict[str, Any] = {}
        self._markdown = ""

    # -- context manager ----------------------------------------------
    def __enter__(self) -> "TaskSession":
        task = self._client.storage.get_node(self._task_id)
        if task is None:
            raise NodeNotFoundError(f"Task {self._task_id!r} does not exist")
        extractor = ContextSubgraphExtractor(self._client.storage)
        self._context = asyncio.run(extractor.extract(self._task_id, self._client.storage))
        self._markdown = extractor.to_markdown(self._context)
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:
        return False

    # -- session API ---------------------------------------------------
    @property
    def task_id(self) -> str:
        return self._task_id

    @property
    def context(self) -> dict[str, Any]:
        """Return the raw structured context dict extracted on entry."""
        return dict(self._context)

    def get_context(self) -> str:
        """Return the rendered Markdown context for LLM prompt injection."""
        return self._markdown

    def check_gates(self, rule_name: str = "Task_Verify") -> GateCheckResult:
        """Run a SteeringEngine gate check for this task.

        Defaults to ``GateCheck_Task_Verify``.  The returned object exposes
        ``passed`` and ``violations`` attributes and stores the full engine
        response in :attr:`GateCheckResult.raw`.
        """
        raw = asyncio.run(
            self._client._steering.check_gate(rule_name, self._task_id, self._client.storage)
        )
        return GateCheckResult.from_engine(raw)

    def record_reflection(
        self,
        trigger_event: str,
        root_cause: str,
        lesson_learned: str,
        corrective_strategy: str = "",
    ) -> EntityView:
        """Create a Reflection node linked to this task by ``CRITIQUED_BY``."""
        reflection_id = asyncio.run(
            self._client._reflection.record_reflection(
                target_node_id=self._task_id,
                trigger_event=trigger_event,
                root_cause=root_cause,
                lesson_learned=lesson_learned,
                corrective_strategy=corrective_strategy,
                storage=self._client.storage,
            )
        )
        node = self._client.storage.get_node(str(reflection_id))
        if node is None:  # pragma: no cover
            raise RuntimeError(f"Storage did not return reflection {reflection_id!r}")
        return EntityView(node)


class AsyncTaskSession:
    """Asynchronous context manager mirror of :class:`TaskSession`."""

    def __init__(self, client: "AsyncOntoClient", task_id: str) -> None:
        self._client = client
        self._task_id = str(task_id)
        self._context: dict[str, Any] = {}
        self._markdown = ""

    # -- async context manager -----------------------------------------
    async def __aenter__(self) -> "AsyncTaskSession":
        task = await self._client._run_storage(self._client.storage.get_node, self._task_id)
        if task is None:
            raise NodeNotFoundError(f"Task {self._task_id!r} does not exist")
        extractor = ContextSubgraphExtractor(self._client.storage)
        self._context = await extractor.extract(self._task_id, self._client.storage)
        self._markdown = extractor.to_markdown(self._context)
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:
        return False

    # -- session API ---------------------------------------------------
    @property
    def task_id(self) -> str:
        return self._task_id

    @property
    def context(self) -> dict[str, Any]:
        return dict(self._context)

    async def get_context(self) -> str:
        return self._markdown

    async def check_gates(self, rule_name: str = "Task_Verify") -> GateCheckResult:
        raw = await self._client._steering.check_gate(rule_name, self._task_id, self._client.storage)
        return GateCheckResult.from_engine(raw)

    async def record_reflection(
        self,
        trigger_event: str,
        root_cause: str,
        lesson_learned: str,
        corrective_strategy: str = "",
    ) -> EntityView:
        reflection_id = await self._client._reflection.record_reflection(
            target_node_id=self._task_id,
            trigger_event=trigger_event,
            root_cause=root_cause,
            lesson_learned=lesson_learned,
            corrective_strategy=corrective_strategy,
            storage=self._client.storage,
        )
        node = await self._client._run_storage(self._client.storage.get_node, str(reflection_id))
        if node is None:  # pragma: no cover
            raise RuntimeError(f"Storage did not return reflection {reflection_id!r}")
        return EntityView(node)


# ---------------------------------------------------------------------------
# Clients
# ---------------------------------------------------------------------------

class OntoClient:
    """Synchronous high-level client for the OntoAgent graph.

    Parameters
    ----------
    db_path:
        Path to the Kùzu database directory/file.  Ignored when ``storage``
        is supplied.
    storage:
        Optional pre-built ``BaseGraphStorage`` instance.  When omitted, a
        :class:`KuzuGraphStorage` is created from ``db_path``.
    """

    def __init__(
        self,
        db_path: str = "./.onto_data/kuzu.db",
        storage: Any = None,
    ) -> None:
        self.storage: Any = storage if storage is not None else KuzuGraphStorage(db_path)
        self._owns_storage = storage is None

        # Cognitive engine collaborators (same instances are reused by sessions).
        self._extractor = ContextSubgraphExtractor(self.storage)
        self._reflection = ReflectionEngine(self.storage)
        self._steering = SteeringEngine(self.storage, reflection_engine=self._reflection)
        # The Kùzu schema only defines VALIDATED_BY (SPEC 2.2); keep the
        # engine's compatibility fallback from querying a non-existent
        # VERIFIED_BY table.
        if getattr(self._steering, "TASK_RUNS_VERIFIED_BY_QUERY", None) != self._steering.TASK_RUNS_QUERY:
            self._steering.TASK_RUNS_VERIFIED_BY_QUERY = self._steering.TASK_RUNS_QUERY

        # Strong-typed entity managers.
        self.projects = EntityManager(self, "Project")
        self.specs = EntityManager(self, "Spec")
        self.plans = EntityManager(self, "Plan")
        self.tasks = EntityManager(self, "Task")
        self.steerings = EntityManager(self, "Steering")
        self.reflections = EntityManager(self, "Reflection")

    # -- low-level storage helpers -------------------------------------
    def create_node(self, class_name: str, properties: dict[str, Any]) -> EntityView:
        """Create any ontology entity and return it as an :class:`EntityView`."""
        props = _prepare_properties(class_name, properties)
        node_id = self.storage.create_node(class_name, props)
        node = self.storage.get_node(node_id)
        if node is None:  # pragma: no cover
            raise RuntimeError(f"Storage did not return node after creating {class_name} {node_id!r}")
        return EntityView(node)

    def get_node(self, node_id: str) -> Optional[EntityView]:
        """Return any node as an :class:`EntityView`, or ``None``."""
        node = self.storage.get_node(str(node_id))
        return EntityView(node) if node is not None else None

    def query_cypher(
        self, cypher_query: str, params: Optional[dict[str, Any]] = None
    ) -> list[dict[str, Any]]:
        """Execute a raw Cypher query and return ``list[dict]`` records."""
        return self.storage.query_cypher(cypher_query, params)

    def execute_cypher(
        self, cypher_query: str, params: Optional[dict[str, Any]] = None
    ) -> list[dict[str, Any]]:
        """Alias for :meth:`query_cypher`."""
        return self.query_cypher(cypher_query, params)

    # -- graph helpers --------------------------------------------------
    def link(self, source: Any, relation_type: str, target: Any) -> dict[str, str]:
        """Create ``source -[:relation_type]-> target``.

        ``source`` and ``target`` may be id strings, :class:`EntityView`
        objects, plain dicts with an ``id`` key, or any object exposing an
        ``id`` attribute.
        """
        source_id = _resolve_node_id(source)
        target_id = _resolve_node_id(target)
        self.storage.create_link(source_id, relation_type, target_id)
        return {
            "source_id": source_id,
            "relation_type": relation_type,
            "target_id": target_id,
        }

    def task_session(self, task_id: str) -> TaskSession:
        """Return a :class:`TaskSession` context manager for ``task_id``."""
        return TaskSession(self, str(task_id))

    def close(self) -> None:
        """Close the underlying storage connection (owned storages only)."""
        if self._owns_storage:
            self.storage.close()


class AsyncOntoClient:
    """Asynchronous mirror of :class:`OntoClient`.

    Engine calls are awaited directly; synchronous storage calls are run in a
    worker thread via :meth:`_run_storage` so the event loop stays responsive.
    """

    def __init__(
        self,
        db_path: str = "./.onto_data/kuzu.db",
        storage: Any = None,
    ) -> None:
        self.storage: Any = storage if storage is not None else KuzuGraphStorage(db_path)
        self._owns_storage = storage is None

        self._extractor = ContextSubgraphExtractor(self.storage)
        self._reflection = ReflectionEngine(self.storage)
        self._steering = SteeringEngine(self.storage, reflection_engine=self._reflection)
        if getattr(self._steering, "TASK_RUNS_VERIFIED_BY_QUERY", None) != self._steering.TASK_RUNS_QUERY:
            self._steering.TASK_RUNS_VERIFIED_BY_QUERY = self._steering.TASK_RUNS_QUERY

        self.projects = AsyncEntityManager(self, "Project")
        self.specs = AsyncEntityManager(self, "Spec")
        self.plans = AsyncEntityManager(self, "Plan")
        self.tasks = AsyncEntityManager(self, "Task")
        self.steerings = AsyncEntityManager(self, "Steering")
        self.reflections = AsyncEntityManager(self, "Reflection")

    # -- internal helpers ----------------------------------------------
    @staticmethod
    async def _run_storage(func: Any, *args: Any) -> Any:
        """Run a synchronous storage method.

        Kùzu's embedded Python connection is not documented as thread-safe,
        so storage calls run directly on the event-loop thread.  The calls are
        local and fast; no network I/O is involved.
        """
        return func(*args)

    # -- low-level storage helpers -------------------------------------
    async def create_node(self, class_name: str, properties: dict[str, Any]) -> EntityView:
        props = _prepare_properties(class_name, properties)
        node_id = await self._run_storage(self.storage.create_node, class_name, props)
        node = await self._run_storage(self.storage.get_node, node_id)
        if node is None:  # pragma: no cover
            raise RuntimeError(f"Storage did not return node after creating {class_name} {node_id!r}")
        return EntityView(node)

    async def get_node(self, node_id: str) -> Optional[EntityView]:
        node = await self._run_storage(self.storage.get_node, str(node_id))
        return EntityView(node) if node is not None else None

    async def query_cypher(
        self, cypher_query: str, params: Optional[dict[str, Any]] = None
    ) -> list[dict[str, Any]]:
        return await self._run_storage(self.storage.query_cypher, cypher_query, params)

    async def execute_cypher(
        self, cypher_query: str, params: Optional[dict[str, Any]] = None
    ) -> list[dict[str, Any]]:
        return await self.query_cypher(cypher_query, params)

    # -- graph helpers --------------------------------------------------
    async def link(self, source: Any, relation_type: str, target: Any) -> dict[str, str]:
        source_id = _resolve_node_id(source)
        target_id = _resolve_node_id(target)
        await self._run_storage(self.storage.create_link, source_id, relation_type, target_id)
        return {
            "source_id": source_id,
            "relation_type": relation_type,
            "target_id": target_id,
        }

    def task_session(self, task_id: str) -> AsyncTaskSession:
        """Return an :class:`AsyncTaskSession` async context manager."""
        return AsyncTaskSession(self, str(task_id))

    async def close(self) -> None:
        if self._owns_storage:
            await self._run_storage(self.storage.close)


__all__ = [
    "AsyncOntoClient",
    "AsyncTaskSession",
    "EntityManager",
    "EntityView",
    "GateCheckResult",
    "OntoClient",
    "TaskSession",
]
