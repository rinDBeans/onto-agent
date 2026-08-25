"""ContextSubgraphExtractor: 2-hop task subgraph -> high signal-to-noise Markdown.

Implements SPEC 3.2.1 (the task subgraph extraction Cypher primitive) against
the ``BaseGraphStorage`` public interface.
"""

from __future__ import annotations

from typing import Any

from ._utils import as_list, maybe_await, normalize_node, render_node, render_node_list


class ContextSubgraphExtractor:
    """Extract the 2-hop upstream/downstream subgraph around a Task.

    The extractor executes the SPEC 3.2.1 Cypher primitive and returns a
    structured dict plus a Markdown rendering for direct prompt injection.
    """

    QUERY = """
MATCH (t:Task {id: $task_id})
OPTIONAL MATCH (p:Plan)-[:BREAKS_DOWN_INTO]->(t)
OPTIONAL MATCH (s:Spec)-[:DECOMPOSES_TO]->(p)
OPTIONAL MATCH (p)-[:DEFINES_SCHEMA]->(dm:DataModel)
OPTIONAL MATCH (p)-[:ESTABLISHES_CONTRACT]->(c:Contract)
OPTIONAL MATCH (t)-[:GOVERNED_BY]->(st:Steering {active: true})
OPTIONAL MATCH (t)-[:CRITIQUED_BY]->(r:Reflection)
RETURN t, p, s, collect(DISTINCT dm) as models, collect(DISTINCT c) as contracts,
       collect(DISTINCT st) as steerings, collect(DISTINCT r) as reflections
"""

    def __init__(self, storage: Any = None) -> None:
        self.storage = storage

    async def extract(self, task_id: str, storage: Any = None) -> dict[str, Any]:
        """Return the structured 2-hop context dict for ``task_id``."""
        store = storage or self.storage
        if store is None:
            raise ValueError("ContextSubgraphExtractor.extract() requires a storage instance")

        context: dict[str, Any] = {
            "task": None,
            "plan": None,
            "spec": None,
            "data_models": [],
            "contracts": [],
            "active_steerings": [],
            "reflections": [],
            "lessons": [],
        }

        result = store.execute_cypher(self.QUERY, {"task_id": task_id})
        rows = await maybe_await(result)
        rows = rows or []

        for row in rows:
            if not isinstance(row, dict):
                continue
            if row.get("t") is not None and context["task"] is None:
                context["task"] = normalize_node(row.get("t"), default_class="Task")
            if row.get("p") is not None and context["plan"] is None:
                context["plan"] = normalize_node(row.get("p"), default_class="Plan")
            if row.get("s") is not None and context["spec"] is None:
                context["spec"] = normalize_node(row.get("s"), default_class="Spec")
            for item in as_list(row.get("models")):
                node = normalize_node(item, default_class="DataModel")
                if node and not _contains(context["data_models"], node.get("id")):
                    context["data_models"].append(node)
            for item in as_list(row.get("contracts")):
                node = normalize_node(item, default_class="Contract")
                if node and not _contains(context["contracts"], node.get("id")):
                    context["contracts"].append(node)
            for item in as_list(row.get("steerings")):
                node = normalize_node(item, default_class="Steering")
                if node and not _contains(context["active_steerings"], node.get("id")):
                    context["active_steerings"].append(node)
            for item in as_list(row.get("reflections")):
                node = normalize_node(item, default_class="Reflection")
                if node and not _contains(context["reflections"], node.get("id")):
                    context["reflections"].append(node)

        # SPEC 4.2 calls the reflection output "Lessons"; derive it from the
        # Reflection nodes while keeping the full reflection list as well.
        for reflection in context["reflections"]:
            lesson = reflection.get("lesson_learned") or reflection.get("lesson") or reflection.get("summary")
            if lesson:
                context["lessons"].append(
                    {
                        "reflection_id": reflection.get("id"),
                        "lesson": lesson,
                        "root_cause": reflection.get("root_cause"),
                        "corrective_strategy": reflection.get("corrective_strategy"),
                    }
                )
        return context

    async def extract_markdown(self, task_id: str, storage: Any = None) -> str:
        """Return the Markdown rendering of the task subgraph context."""
        return self.to_markdown(await self.extract(task_id, storage))

    def to_markdown(self, context: dict[str, Any]) -> str:
        """Render a structured context dict into high signal-to-noise Markdown."""
        task = context.get("task") or {}
        task_title = task.get("title") or task.get("id") or "Unknown Task"
        parts: list[str] = [f"# Task Context: {task_title}", ""]
        parts.append(render_node(context.get("task"), "Task"))
        parts.append(render_node(context.get("plan"), "Plan"))
        parts.append(render_node(context.get("spec"), "Spec"))
        parts.append(render_node_list(context.get("data_models", []), "DataModel"))
        parts.append(render_node_list(context.get("contracts", []), "Contract"))
        parts.append(render_node_list(context.get("active_steerings", []), "Active Steering"))
        parts.append(render_node_list(context.get("reflections", []), "Reflection"))
        lessons = context.get("lessons", [])
        if lessons:
            lines = ["### Lessons Learned", ""]
            for idx, item in enumerate(lessons, 1):
                if isinstance(item, dict):
                    lines.append(f"**{idx}.** {item.get('lesson', item)}")
                else:
                    lines.append(f"**{idx}.** {item}")
            lines.append("")
            parts.append("\n".join(lines))
        return "\n".join(parts).strip() + "\n"


def _contains(nodes: list[dict[str, Any]], node_id: Any) -> bool:
    return any(n.get("id") == node_id for n in nodes)
