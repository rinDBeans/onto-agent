"""DDL and relation metadata for the OntoAgent graph schema.

The schema is derived from SPEC.md section 2.  Every entity class maps to one
Kùzu ``NODE TABLE``; every relation predicate maps to a typed ``REL TABLE``
(or a ``REL TABLE GROUP`` for the two star predicates ``GOVERNED_BY`` and
``CRITIQUED_BY``).
"""
from __future__ import annotations

from typing import Any

# class_name -> ordered mapping of field_name -> kuzu type.
# The SPEC uses Text/String/Int/Float/Bool/UUID/Timestamp; Kùzu uses
# STRING, INT64, DOUBLE, BOOLEAN, TIMESTAMP.  JSON fields are stored as
# STRING (serialised) and transparently deserialised by the adapter.
NODE_SCHEMA: dict[str, dict[str, str]] = {
    "Project": {"id": "STRING", "name": "STRING", "repo_url": "STRING", "created_at": "TIMESTAMP"},
    "Idea": {"id": "STRING", "raw_content": "STRING", "source": "STRING"},
    "Feature": {"id": "STRING", "title": "STRING", "priority": "STRING", "status": "STRING"},
    "Spec": {"id": "STRING", "title": "STRING", "markdown_content": "STRING", "version": "STRING", "status": "STRING"},
    "UserStory": {"id": "STRING", "as_a": "STRING", "i_want": "STRING", "so_that": "STRING"},
    "AcceptanceScenario": {"id": "STRING", "given": "STRING", "when": "STRING", "then": "STRING"},
    "ClarifyQuestion": {"id": "STRING", "question": "STRING", "answer": "STRING", "resolved": "BOOLEAN"},
    "AnalysisReport": {"id": "STRING", "summary": "STRING", "risk_level": "STRING"},
    "ArchiveReport": {"id": "STRING", "summary": "STRING", "archive_date": "TIMESTAMP"},
    "Plan": {"id": "STRING", "goal": "STRING", "execution_strategy": "STRING", "status": "STRING"},
    "Task": {"id": "STRING", "title": "STRING", "action_type": "STRING", "target_files": "STRING[]", "status": "STRING"},
    "DataModel": {"id": "STRING", "entity_name": "STRING", "schema_definition": "STRING"},
    "ADR": {"id": "STRING", "title": "STRING", "context": "STRING", "decision": "STRING", "consequences": "STRING", "status": "STRING"},
    "Contract": {"id": "STRING", "protocol": "STRING", "endpoint": "STRING", "request_schema": "STRING", "response_schema": "STRING"},
    "Checklist": {"id": "STRING", "category": "STRING"},
    "ChecklistItem": {"id": "STRING", "text": "STRING", "checked": "BOOLEAN"},
    "TestSuite": {"id": "STRING", "suite_name": "STRING", "scope": "STRING"},
    "TestCase": {"id": "STRING", "name": "STRING", "steps": "STRING", "expected_output": "STRING"},
    "TestRun": {"id": "STRING", "outcome": "STRING", "duration_ms": "INT64", "stdout_log": "STRING"},
    "Bug": {"id": "STRING", "title": "STRING", "root_cause": "STRING", "severity": "STRING", "status": "STRING"},
    "GateCheck": {"id": "STRING", "rule_name": "STRING", "passed": "BOOLEAN", "reason": "STRING"},
    "ComplianceViolation": {"id": "STRING", "policy_name": "STRING", "severity": "STRING", "violation_detail": "STRING"},
    "JenkinsJob": {"id": "STRING", "job_name": "STRING", "branch": "STRING"},
    "JenkinsBuild": {"id": "STRING", "build_number": "INT64", "result": "STRING"},
    "JenkinsBuildLog": {"id": "STRING", "log_chunk": "STRING"},
    "ServiceLog": {"id": "STRING", "level": "STRING", "message": "STRING", "trace_id": "STRING"},
    "ExecutionLog": {"id": "STRING", "step_name": "STRING", "agent_action": "STRING"},
    "Measurement": {"id": "STRING", "timestamp": "TIMESTAMP"},
    "Metric": {"id": "STRING", "name": "STRING", "value": "DOUBLE", "unit": "STRING"},
    "Dimension": {"id": "STRING", "dimension_key": "STRING", "dimension_value": "STRING"},
    "Steering": {"id": "STRING", "guideline": "STRING", "level": "STRING", "active": "BOOLEAN"},
    "Reflection": {"id": "STRING", "trigger_event": "STRING", "root_cause": "STRING", "lesson_learned": "STRING", "corrective_strategy": "STRING"},
}

# Field names whose Pydantic value is JSON-like and must be serialised to
# STRING when written to Kùzu and parsed back when read.
JSON_FIELDS: dict[str, set[str]] = {
    "Contract": {"request_schema", "response_schema"},
}

# Relation predicate -> (source_class, target_class, cascade_semantic).
# ``source_class`` may be a tuple listing every legal source class.
# Semantic values: CASCADE, RESTRICT, SET_NULL, DISCONNECT (SPEC 2.2).
RELATION_SCHEMA: dict[str, dict[str, Any]] = {
    "HAS_IDEA": {"source": "Project", "target": "Idea", "cascade": "CASCADE"},
    "HAS_FEATURE": {"source": "Project", "target": "Feature", "cascade": "CASCADE"},
    "FORMALIZED_BY": {"source": "Feature", "target": "Spec", "cascade": "RESTRICT"},
    "DECOMPOSES_TO": {"source": "Spec", "target": "Plan", "cascade": "CASCADE"},
    "BREAKS_DOWN_INTO": {"source": "Plan", "target": "Task", "cascade": "CASCADE"},
    "DEFINES_SCHEMA": {"source": "Plan", "target": "DataModel", "cascade": "SET_NULL"},
    "RECORDS_DECISION": {"source": "Plan", "target": "ADR", "cascade": "RESTRICT"},
    "ESTABLISHES_CONTRACT": {"source": "Plan", "target": "Contract", "cascade": "RESTRICT"},
    "DEFINES_STORY": {"source": "Spec", "target": "UserStory", "cascade": "CASCADE"},
    "CONTAINS_SCENARIO": {"source": "UserStory", "target": "AcceptanceScenario", "cascade": "CASCADE"},
    "PRODUCES_BUG": {"source": "Task", "target": "Bug", "cascade": "SET_NULL"},
    "REPRODUCED_BY": {"source": "Bug", "target": "TestCase", "cascade": "RESTRICT"},
    "VALIDATED_BY": {"source": "Task", "target": "TestCase", "cascade": "RESTRICT"},
    "EXECUTED_IN": {"source": "TestCase", "target": "TestRun", "cascade": "CASCADE"},
    "GOVERNED_BY": {"source": "*", "target": "Steering", "cascade": "DISCONNECT"},
    "CRITIQUED_BY": {"source": "*", "target": "Reflection", "cascade": "DISCONNECT"},
    "DETECTS_VIOLATION": {"source": "GateCheck", "target": "ComplianceViolation", "cascade": "CASCADE"},
    "MITIGATED_BY": {"source": "ComplianceViolation", "target": "Steering", "cascade": "RESTRICT"},
}


def class_prefix(class_name: str) -> str:
    """Return the lower-case primary-key prefix used for a class."""
    return class_name.lower()


def star_source_classes(target_class: str) -> tuple[str, ...]:
    """Return every legal source class for a ``*`` relation.

    We exclude the target class itself: ``(a)-[:GOVERNED_BY]->(a:Steering)``
    is not a meaningful instance in the ontology.
    """
    return tuple(name for name in NODE_SCHEMA if name != target_class)


def relation_source_classes(rel_type: str) -> tuple[str, ...]:
    """Return the concrete source class(es) allowed for a relation."""
    source = RELATION_SCHEMA[rel_type]["source"]
    if source == "*":
        return star_source_classes(RELATION_SCHEMA[rel_type]["target"])
    return (source,) if isinstance(source, str) else tuple(source)
