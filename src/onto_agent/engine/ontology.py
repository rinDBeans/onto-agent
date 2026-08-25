"""Ontology constants derived from SPEC.md section 2.

Track 1 owns the canonical model classes in ``onto_agent.models.entities``;
Track 2 keeps a local copy of the *names* so the engine remains importable
while models/storage are being developed in parallel.  Production engine code
only uses these string constants against the ``BaseGraphStorage`` public
interface and never touches a concrete storage implementation.
"""

# SPEC 2.1 -- entity classes
ENTITY_CLASSES: list[str] = [
    "Project",
    "Idea",
    "Feature",
    "Spec",
    "Plan",
    "Task",
    "DataModel",
    "ADR",
    "Contract",
    "Checklist",
    "ChecklistItem",
    "UserStory",
    "AcceptanceScenario",
    "ClarifyQuestion",
    "AnalysisReport",
    "ArchiveReport",
    "TestSuite",
    "TestCase",
    "TestRun",
    "Bug",
    "GateCheck",
    "ComplianceViolation",
    "JenkinsJob",
    "JenkinsBuild",
    "JenkinsBuildLog",
    "ServiceLog",
    "ExecutionLog",
    "Measurement",
    "Metric",
    "Dimension",
    "Steering",
    "Reflection",
]

# Union of SPEC 2.2 relation predicates and the MCP tool enum in docs/03.
RELATION_TYPES: list[str] = [
    "HAS_IDEA",
    "HAS_FEATURE",
    "FORMALIZED_BY",
    "DECOMPOSES_TO",
    "BREAKS_DOWN_INTO",
    "DEFINES_SCHEMA",
    "RECORDS_DECISION",
    "ESTABLISHES_CONTRACT",
    "DEFINES_STORY",
    "CONTAINS_SCENARIO",
    "PRODUCES_BUG",
    "REPRODUCED_BY",
    "VALIDATED_BY",
    "VERIFIED_BY",
    "EXECUTED_IN",
    "GOVERNED_BY",
    "CRITIQUED_BY",
    "DETECTS_VIOLATION",
    "MITIGATED_BY",
]

# SPEC 5.1 gate rule names.
GATE_RULES: dict[str, str] = {
    "Spec_Ready": "GateCheck_Spec_Ready",
    "Plan_Ready": "GateCheck_Plan_Ready",
    "Task_Verify": "GateCheck_Task_Verify",
}
