"""Enumerations for the OntoAgent ontology (SPEC.md section 2).

Enum member names are UPPER_CASE.  Values are chosen to match the SPEC where
values are given (``PASS``, ``BLOCKER``, ``MANDATORY_HARD``, ...) and the
lower-case domain vocabulary from the ontology docs otherwise.
"""
from __future__ import annotations

from enum import Enum


class _StrEnum(str, Enum):
    """String enum base that renders the value in repr and JSON."""

    def __str__(self) -> str:
        return self.value


class IdeaSource(_StrEnum):
    USER_INPUT = "user_input"
    AGENT_BRAINSTORM = "agent_brainstorm"
    FEISHU_MESSAGE = "feishu_message"


class FeaturePriority(_StrEnum):
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"


class FeatureStatus(_StrEnum):
    DRAFT = "draft"
    SPECIFYING = "specifying"
    IMPLEMENTING = "implementing"
    DONE = "done"


class SpecStatus(_StrEnum):
    DRAFT = "draft"
    REVIEWED = "reviewed"
    APPROVED = "approved"
    ARCHIVED = "archived"


class PlanStatus(_StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskActionType(_StrEnum):
    CODE_GENERATION = "code_generation"
    REFACTOR = "refactor"
    BUG_FIX = "bug_fix"
    CONFIG = "config"
    TEST = "test"


class TaskStatus(_StrEnum):
    TODO = "todo"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"


class ADRStatus(_StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    DEPRECATED = "deprecated"
    SUPERSEDED = "superseded"


class ContractProtocol(_StrEnum):
    HTTP_REST = "HTTP_REST"
    GRPC = "GRPC"
    WEBSOCKET = "WEBSOCKET"


class TestRunOutcome(_StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    SKIP = "SKIP"
    ERROR = "ERROR"


class BugSeverity(_StrEnum):
    BLOCKER = "BLOCKER"
    CRITICAL = "CRITICAL"
    MAJOR = "MAJOR"
    MINOR = "MINOR"


class BugStatus(_StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class RiskLevel(_StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ComplianceSeverity(_StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class SteeringLevel(_StrEnum):
    MANDATORY_HARD = "MANDATORY_HARD"
    ADVISORY_SOFT = "ADVISORY_SOFT"
