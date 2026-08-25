"""Pydantic v2 entity models for the OntoAgent ontology.

These classes implement exactly the entity definitions from SPEC.md section 2.
The ``id`` field is a ``UUID`` primary key on every entity.  All field names
and types are intentionally kept aligned with the SPEC; no extra fields are
added (``extra='forbid'`` on the shared base class).
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from onto_agent.models.enums import (
    ADRStatus,
    BugSeverity,
    BugStatus,
    ComplianceSeverity,
    ContractProtocol,
    FeaturePriority,
    FeatureStatus,
    IdeaSource,
    PlanStatus,
    RiskLevel,
    SpecStatus,
    SteeringLevel,
    TaskActionType,
    TaskStatus,
    TestRunOutcome,
)


class BaseEntity(BaseModel):
    """Shared base class for all ontology entities."""

    model_config = ConfigDict(extra="forbid")

    id: UUID


# ---------------------------------------------------------------------------
# Product & Requirements domain
# ---------------------------------------------------------------------------


class Project(BaseEntity):
    """Top-level software engineering container."""

    name: str
    repo_url: str
    created_at: datetime = Field(default_factory=datetime.now)


class Idea(BaseEntity):
    """Initial business idea / pain-point draft."""

    raw_content: str
    source: IdeaSource


class Feature(BaseEntity):
    """A business feature refined from an Idea."""

    title: str
    priority: FeaturePriority
    status: FeatureStatus


class Spec(BaseEntity):
    """The central specification document."""

    title: str
    markdown_content: str
    version: str
    status: SpecStatus


class UserStory(BaseEntity):
    """An agile user story."""

    as_a: str
    i_want: str
    so_that: str


class AcceptanceScenario(BaseEntity):
    """A BDD Given-When-Then scenario."""

    given: str
    when: str
    then: str


class ClarifyQuestion(BaseEntity):
    """A clarification question raised against a Spec."""

    question: str
    answer: Optional[str] = None
    resolved: bool = False


class AnalysisReport(BaseEntity):
    """A requirements analysis report."""

    summary: str
    risk_level: RiskLevel


class ArchiveReport(BaseEntity):
    """A project archive report."""

    summary: str
    archive_date: datetime = Field(default_factory=datetime.now)


# ---------------------------------------------------------------------------
# Architecture & Execution domain
# ---------------------------------------------------------------------------


class Plan(BaseEntity):
    """An execution plan decomposed from a Spec."""

    goal: str
    execution_strategy: str
    status: PlanStatus


class Task(BaseEntity):
    """The smallest assignable engineering task."""

    title: str
    action_type: TaskActionType
    target_files: list[str]
    status: TaskStatus


class DataModel(BaseEntity):
    """A database schema / type definition produced by a Plan."""

    entity_name: str
    schema_definition: str


class ADR(BaseEntity):
    """Architecture Decision Record."""

    title: str
    context: str
    decision: str
    consequences: str
    status: ADRStatus


class Contract(BaseEntity):
    """An API contract (OpenAPI / gRPC / JSON Schema)."""

    protocol: ContractProtocol
    endpoint: str
    request_schema: Any = Field(description="JSON request schema")
    response_schema: Any = Field(description="JSON response schema")


class Checklist(BaseEntity):
    """A checklist attached to a plan."""

    category: str


class ChecklistItem(BaseEntity):
    """A single item inside a checklist."""

    text: str
    checked: bool


# ---------------------------------------------------------------------------
# Quality & Reliability domain
# ---------------------------------------------------------------------------


class TestSuite(BaseEntity):
    """A logical test suite."""

    suite_name: str
    scope: str


class TestCase(BaseEntity):
    """A concrete test case."""

    name: str
    steps: str
    expected_output: str


class TestRun(BaseEntity):
    """One execution result of a TestCase."""

    outcome: TestRunOutcome
    duration_ms: int
    stdout_log: str


class Bug(BaseEntity):
    """A defect found during development, testing or operation."""

    title: str
    root_cause: str
    severity: BugSeverity
    status: BugStatus


class GateCheck(BaseEntity):
    """A quality-gate check result."""

    rule_name: str
    passed: bool
    reason: str


class ComplianceViolation(BaseEntity):
    """A compliance / security violation found by a GateCheck."""

    policy_name: str
    severity: ComplianceSeverity
    violation_detail: str


# ---------------------------------------------------------------------------
# CI/CD & Observability domain
# ---------------------------------------------------------------------------


class JenkinsJob(BaseEntity):
    """A Jenkins CI job."""

    job_name: str
    branch: str


class JenkinsBuild(BaseEntity):
    """A Jenkins build execution."""

    build_number: int
    result: str


class JenkinsBuildLog(BaseEntity):
    """A chunk of a Jenkins build log."""

    log_chunk: str


class ServiceLog(BaseEntity):
    """A structured service log line."""

    level: str
    message: str
    trace_id: str


class ExecutionLog(BaseEntity):
    """An agent execution log step."""

    step_name: str
    agent_action: str


class Measurement(BaseEntity):
    """A telemetry measurement at a point in time."""

    timestamp: datetime = Field(default_factory=datetime.now)


class Metric(BaseEntity):
    """A named numeric metric."""

    name: str
    value: float
    unit: str


class Dimension(BaseEntity):
    """A dimension key/value pair for metrics."""

    dimension_key: str
    dimension_value: str


# ---------------------------------------------------------------------------
# Agent Cognition & Governance domain
# ---------------------------------------------------------------------------


class Steering(BaseEntity):
    """An explicit constraint attached to arbitrary nodes."""

    guideline: str
    level: SteeringLevel
    active: bool


class Reflection(BaseEntity):
    """A self-reflection / lesson-learned node."""

    trigger_event: str
    root_cause: str
    lesson_learned: str
    corrective_strategy: str


# Registry of every concrete entity class defined by SPEC.md section 2.
ENTITY_CLASSES: dict[str, type[BaseEntity]] = {
    "Project": Project,
    "Idea": Idea,
    "Feature": Feature,
    "Spec": Spec,
    "UserStory": UserStory,
    "AcceptanceScenario": AcceptanceScenario,
    "ClarifyQuestion": ClarifyQuestion,
    "AnalysisReport": AnalysisReport,
    "ArchiveReport": ArchiveReport,
    "Plan": Plan,
    "Task": Task,
    "DataModel": DataModel,
    "ADR": ADR,
    "Contract": Contract,
    "Checklist": Checklist,
    "ChecklistItem": ChecklistItem,
    "TestSuite": TestSuite,
    "TestCase": TestCase,
    "TestRun": TestRun,
    "Bug": Bug,
    "GateCheck": GateCheck,
    "ComplianceViolation": ComplianceViolation,
    "JenkinsJob": JenkinsJob,
    "JenkinsBuild": JenkinsBuild,
    "JenkinsBuildLog": JenkinsBuildLog,
    "ServiceLog": ServiceLog,
    "ExecutionLog": ExecutionLog,
    "Measurement": Measurement,
    "Metric": Metric,
    "Dimension": Dimension,
    "Steering": Steering,
    "Reflection": Reflection,
}


def get_entity_class(class_name: str) -> type[BaseEntity]:
    """Return the Pydantic model class for an ontology class name."""
    try:
        return ENTITY_CLASSES[class_name]
    except KeyError as exc:
        raise KeyError(f"Unknown ontology entity class: {class_name!r}") from exc
