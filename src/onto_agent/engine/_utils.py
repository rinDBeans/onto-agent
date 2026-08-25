"""Shared helpers for the OntoAgent cognitive engine."""

from __future__ import annotations

import inspect
import json
from datetime import datetime, timezone
from typing import Any, Iterable

META_KEYS = {
    "id", "node_id", "_id", "ID", "class_name", "label", "_label",
    "type", "entity_type", "properties", "created_at", "source_id",
    "relation_type", "target_id", "rel_type",
}


def utc_now_iso() -> str:
    """Return a UTC ISO-8601 timestamp string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


async def maybe_await(value: Any) -> Any:
    """Await *value* if it is awaitable, otherwise return it unchanged."""
    if inspect.isawaitable(value):
        return await value
    return value


def as_list(value: Any) -> list[Any]:
    """Normalise a Cypher collect() result or scalar into a list."""
    if value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        return list(value)
    return [value]


def extract_id(node: Any) -> str | None:
    """Best-effort extraction of a node/relation id from various shapes."""
    if node is None:
        return None
    if isinstance(node, str):
        return node
    if isinstance(node, dict):
        for key in ("id", "node_id", "_id", "ID", "uuid"):
            if node.get(key) is not None:
                return str(node[key])
        props = node.get("properties")
        if isinstance(props, dict):
            for key in ("id", "node_id", "_id", "uuid"):
                if props.get(key) is not None:
                    return str(props[key])
        return None
    for attr in ("id", "node_id", "_id", "uuid"):
        try:
            value = getattr(node, attr)
            if callable(value):
                value = value()
            if value is not None:
                return str(value)
        except Exception:
            continue
    for method in ("get_id", "get_node_id", "get_uuid"):
        try:
            fn = getattr(node, method)
            if callable(fn):
                value = fn()
                if value is not None:
                    return str(value)
        except Exception:
            continue
    try:
        value = node["id"]
        if value is not None:
            return str(value)
    except Exception:
        pass
    return None

def _extract_label(node: Any) -> str | None:
    if isinstance(node, dict):
        for key in ("class_name", "label", "_label", "type", "entity_type"):
            if node.get(key):
                return str(node[key])
        props = node.get("properties")
        if isinstance(props, dict):
            for key in ("class_name", "label", "_label", "type"):
                if props.get(key):
                    return str(props[key])
        return None
    for attr in ("class_name", "label", "_label", "type", "entity_type"):
        try:
            value = getattr(node, attr)
            if callable(value):
                value = value()
            if value:
                return str(value)
        except Exception:
            continue
    for method in ("get_label_name", "get_label", "get_type"):
        try:
            fn = getattr(node, method)
            if callable(fn):
                value = fn()
                if value:
                    return str(value)
        except Exception:
            continue
    return None


def _extract_properties(node: Any) -> dict[str, Any]:
    if isinstance(node, dict):
        if isinstance(node.get("properties"), dict):
            return dict(node["properties"])
        return {k: v for k, v in node.items()
                if k not in META_KEYS and not k.startswith("_")}
    props: dict[str, Any] = {}
    for attr in ("properties", "_properties"):
        try:
            value = getattr(node, attr)
            if callable(value):
                value = value()
            if isinstance(value, dict):
                props.update(value)
        except Exception:
            continue
    for method in ("get_property_names", "keys"):
        try:
            fn = getattr(node, method)
            if not callable(fn):
                continue
            names = fn()
            if not names:
                continue
            for name in names:
                if name in META_KEYS or name.startswith("_"):
                    continue
                getter = getattr(node, "get_property", None) or getattr(node, "get", None)
                if callable(getter):
                    props[name] = getter(name)
            break
        except Exception:
            continue
    return props

def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(v) for v in value]
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def normalize_node(node: Any, default_class: str | None = None) -> dict[str, Any] | None:
    """Convert a storage-returned node into a plain JSON-safe dict."""
    if node is None:
        return None
    node_id = extract_id(node)
    label = _extract_label(node) or default_class
    props = _extract_properties(node)
    out: dict[str, Any] = {"id": node_id, "class_name": label}
    for key, value in props.items():
        if key in out or value is None:
            continue
        out[key] = _jsonable(value)
    return out


def normalize_relation(rel: Any, default_type: str | None = None) -> dict[str, Any]:
    """Convert a storage-returned relation into a JSON-safe dict."""
    if rel is None:
        return {}
    rel_id = extract_id(rel)
    rel_type = default_type
    if isinstance(rel, dict):
        for key in ("relation_type", "rel_type", "type", "label", "_label", "predicate"):
            if rel.get(key):
                rel_type = str(rel[key])
                break
        props = rel.get("properties") or rel.get("props") or {}
    else:
        for attr in ("relation_type", "rel_type", "type", "label", "_label", "predicate"):
            try:
                value = getattr(rel, attr)
                if callable(value):
                    value = value()
                if value:
                    rel_type = str(value)
                    break
            except Exception:
                continue
        props = {}
        try:
            value = getattr(rel, "properties", None)
            if callable(value):
                value = value()
            if isinstance(value, dict):
                props = value
        except Exception:
            pass
    out: dict[str, Any] = {"id": rel_id, "relation_type": rel_type}
    if isinstance(props, dict):
        for key, value in props.items():
            if key not in out and value is not None:
                out[key] = _jsonable(value)
    return out

def render_node(node: dict[str, Any] | None, title: str | None = None) -> str:
    """Render one node dict as a compact Markdown bullet block."""
    if not node:
        return "_None_\n"
    heading = title or f"{node.get('class_name') or 'Node'}"
    lines = [f"### {heading}", ""]
    for key, value in node.items():
        if key in ("id", "class_name") or value is None:
            continue
        if isinstance(value, (dict, list)):
            value = json.dumps(value, ensure_ascii=False, default=str)
        lines.append(f"- **{key}**: {value}")
    lines.append("")
    return "\n".join(lines)


def render_node_list(nodes: Iterable[Any], title: str) -> str:
    """Render a list of node dicts as a Markdown subsection."""
    node_list = [n for n in nodes if n]
    if not node_list:
        return f"### {title}\n\n_None_\n"
    parts = [f"### {title}", ""]
    for index, node in enumerate(node_list, 1):
        parts.append(f"**{index}.**")
        parts.append("")
        for key, value in node.items():
            if value is None:
                continue
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False, default=str)
            parts.append(f"- **{key}**: {value}")
        parts.append("")
    return "\n".join(parts)
