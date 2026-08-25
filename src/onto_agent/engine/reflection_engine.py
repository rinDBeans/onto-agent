"""ReflectionEngine: capture errors and persist structured Reflection nodes."""

from __future__ import annotations

from typing import Any

from ._utils import maybe_await


class ReflectionEngine:
    """Persist structured reflections and link them with CRITIQUED_BY."""

    def __init__(self, storage: Any = None) -> None:
        self.storage = storage

    async def record_reflection(
        self,
        target_node_id: str,
        trigger_event: str,
        root_cause: str,
        lesson_learned: str,
        corrective_strategy: str = "",
        storage: Any = None,
    ) -> str:
        """Create a Reflection node and attach it to ``target_node_id``.

        Returns the new ``reflection_id``.  The graph edge created is
        ``(target_node_id)-[:CRITIQUED_BY]->(reflection_id)`` per SPEC 2.2.
        """
        store = storage or self.storage
        if store is None:
            raise ValueError("ReflectionEngine.record_reflection() requires a storage instance")
        if not target_node_id:
            raise ValueError("target_node_id is required")

        properties = {
            "trigger_event": trigger_event,
            "root_cause": root_cause,
            "lesson_learned": lesson_learned,
            "corrective_strategy": corrective_strategy or "",
        }

        result = store.create_node("Reflection", properties)
        reflection_id = await maybe_await(result)

        link_result = store.create_relation(target_node_id, "CRITIQUED_BY", reflection_id)
        await maybe_await(link_result)
        return str(reflection_id)

    async def add_steering_from_reflection(
        self,
        target_node_id: str,
        reflection_id: str,
        guideline: str,
        level: str = "ADVISORY_SOFT",
        storage: Any = None,
    ) -> str:
        """Optionally upgrade a reflection into a long-term Steering node."""
        store = storage or self.storage
        if store is None:
            raise ValueError("ReflectionEngine.add_steering_from_reflection() requires storage")
        result = store.create_node(
            "Steering",
            {"guideline": guideline, "level": level, "active": True, "derived_from": reflection_id},
        )
        steering_id = await maybe_await(result)
        link_result = store.create_relation(target_node_id, "GOVERNED_BY", steering_id)
        await maybe_await(link_result)
        return str(steering_id)
