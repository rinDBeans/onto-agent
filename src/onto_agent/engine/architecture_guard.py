"""Architecture guard for the Onto-Agent cognitive code graph.

This module provides the three agent-facing cognitive abilities:

* ``get_blast_radius``          - who calls me, what I call, which tests break
* ``check_architecture_compliance`` - cycles / layer violations / uncovered core
* ``get_smart_context``         - compact graph context before editing code
"""

from __future__ import annotations

import os
import re
from collections import deque
from pathlib import Path
from typing import Any, Iterable, Optional

from .codebase_scanner import CodebaseScanner

# Folder heuristics used for cross-layer architecture checks.  They are
# intentionally generic so the guard works on Python, TypeScript and mixed
# repositories without hard-coded user paths.
UI_LAYER_MARKERS = (
    "dashboard/src",
    "src/components",
    "src/pages",
    "src/views",
    "src/ui",
    "src/screens",
    "components",
    "pages",
    "views",
    "screens",
    "app/assets",
)
SERVICE_LAYER_MARKERS = (
    "src/onto_agent/engine",
    "src/onto_agent/mcp",
    "src/onto_agent/client",
    "src/services",
    "src/service",
    "src/use_cases",
    "src/usecases",
    "src/controllers",
    "src/controller",
    "src/api",
    "src/handlers",
    "services",
    "service",
    "engine",
)
STORAGE_LAYER_MARKERS = (
    "src/onto_agent/storage",
    "src/storage",
    "src/repositories",
    "src/repository",
    "src/data",
    "src/db",
    "src/models",
    "src/infrastructure",
    "storage",
    "repositories",
    "repository",
    "db",
    "infrastructure",
)


def _default_workspace() -> Path:
    env = os.environ.get("ONTO_AGENT_WORKSPACE") or os.environ.get("DSH_CWD")
    if env:
        return Path(env).expanduser().resolve()
    return Path.cwd().resolve()


def _posix(rel_path: Path | str) -> str:
    return str(rel_path).replace("\\", "/")


def _to_file_path(workspace: Path, value: str) -> str:
    """Normalise a user-supplied file path to a workspace-relative posix path."""
    p = Path(value).expanduser()
    if not p.is_absolute():
        candidate = Path.cwd() / p
        try:
            resolved = candidate.resolve()
            rel = resolved.relative_to(workspace)
            return _posix(rel)
        except Exception:
            pass
        try:
            rel = p.resolve().relative_to(workspace)
            return _posix(rel)
        except Exception:
            parts = [part for part in p.parts if part not in ("", ".", "..")]
            return "/".join(parts)
    try:
        return _posix(p.resolve().relative_to(workspace))
    except Exception:
        return _posix(p.resolve())


class ArchitectureGuard:
    """Compute code-graph intelligence from the real workspace AST scanner."""

    def __init__(
        self,
        workspace: str | Path | None = None,
        storage: Any = None,
    ) -> None:
        self.workspace = (Path(workspace) if workspace is not None else _default_workspace()).resolve()
        self.storage = storage
        self.scanner = CodebaseScanner(self.workspace)

    # ------------------------------------------------------------------
    # Internal graph helpers
    # ------------------------------------------------------------------
    def _scan(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        return self.scanner.scan_files_and_imports()

    def _file_map(self, files: Iterable[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        return {f["file_path"]: f for f in files}

    def _resolve_target(
        self,
        target: str,
        files: Optional[list[dict[str, Any]]] = None,
    ) -> tuple[str, str | None, dict[str, Any] | None]:
        """Resolve a file path or symbol name to a scanned file node.

        Returns ``(file_path, symbol, file_info)`` where ``symbol`` is None when
        the input was already a file path and ``file_info`` is None when no
        match is found.
        """
        if files is None:
            files, _ = self._scan()

        # 1. Try as a file path.
        normalized = _to_file_path(self.workspace, target)
        for f in files:
            if f["file_path"] == normalized:
                return f["file_path"], None, f

        # 2. Try as a bare relative path string that exactly matches.
        bare = target.replace("\\", "/").lstrip("./")
        for f in files:
            if f["file_path"] == bare:
                return f["file_path"], None, f

        # 3. Try as a symbol (class/function/module name).
        symbol = target.strip()
        for f in files:
            if symbol in f.get("classes", []) or symbol in f.get("functions", []):
                return f["file_path"], symbol, f
            if f.get("name") == symbol or Path(f.get("name", "")).stem == symbol:
                return f["file_path"], symbol, f

        # 4. Try exact matching against class definitions returned by the AST.
        try:
            for cls in self.scanner.scan_python_classes():
                if cls.get("entity_name") == symbol:
                    fp = cls.get("file_path", "")
                    for f in files:
                        if f["file_path"] == fp:
                            return fp, symbol, f
        except Exception:
            pass

        return "", symbol, None

    def _related_docs(self, target: str, symbol: Optional[str]) -> list[dict[str, Any]]:
        related: list[dict[str, Any]] = []
        keywords = [target, Path(target).name, symbol or "", Path(target).stem]
        keywords = [k for k in keywords if k]
        for p in self.scanner._collect_files({".md", ".markdown"}):
            try:
                rel = _posix(p.relative_to(self.workspace))
                text = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            lowered = text.lower()
            if any(k.lower() and k.lower() in lowered for k in keywords):
                first_heading = p.stem
                for line in text.splitlines():
                    if line.startswith("# "):
                        first_heading = line[2:].strip()
                        break
                related.append(
                    {
                        "file_path": rel,
                        "title": first_heading[:120],
                        "mentions": [k for k in keywords if k and k.lower() in lowered],
                    }
                )
        return related

    def _api_contracts_for(self, files: Iterable[str]) -> list[dict[str, Any]]:
        wanted = set(files)
        contracts: list[dict[str, Any]] = []
        try:
            for ep in self.scanner.scan_api_endpoints():
                if ep.get("file_path") in wanted:
                    contracts.append(
                        {
                            "endpoint": ep.get("endpoint"),
                            "protocol": ep.get("protocol"),
                            "file_path": ep.get("file_path"),
                            "request_schema": ep.get("request_schema"),
                            "response_schema": ep.get("response_schema"),
                        }
                    )
        except Exception:
            pass
        return contracts

    def _tests_for_files(self, files: Iterable[str]) -> list[dict[str, Any]]:
        wanted = set(files)
        tests: list[dict[str, Any]] = []
        try:
            for tc in self.scanner.scan_test_cases():
                if tc.get("file_path") in wanted:
                    tests.append(tc)
        except Exception:
            pass
        return tests

    # ------------------------------------------------------------------
    # Agent ability 1: blast radius
    # ------------------------------------------------------------------
    def get_blast_radius(
        self,
        target: str,
        max_depth: int = 5,
    ) -> dict[str, Any]:
        files, links = self._scan()
        file_path, symbol, file_info = self._resolve_target(target, files)
        if not file_path or file_info is None:
            return {
                "found": False,
                "target": target,
                "direct_callers": [],
                "indirect_affected": [],
                "downstream_dependencies": [],
                "api_contracts": [],
                "tests": [],
                "message": f"Target not found in workspace {self.workspace}",
            }

        incoming: dict[str, list[str]] = {}
        outgoing: dict[str, list[str]] = {}
        for link in links:
            src = link["source"]
            tgt = link["target"]
            if src != tgt:
                incoming.setdefault(tgt, []).append(src)
                outgoing.setdefault(src, []).append(tgt)

        direct_callers = sorted(set(incoming.get(file_path, [])))
        direct_dependencies = sorted(set(outgoing.get(file_path, [])))

        # Transitive callers: BFS over files that import an already-affected file.
        affected: set[str] = set()
        queue = deque(direct_callers)
        seen = {file_path}
        while queue and max_depth > 0:
            max_depth -= 1
            for _ in range(len(queue)):
                cur = queue.popleft()
                if cur in seen:
                    continue
                seen.add(cur)
                affected.add(cur)
                for parent in incoming.get(cur, []):
                    if parent not in seen:
                        queue.append(parent)

        indirect_affected = sorted(affected - set(direct_callers))

        # Tests are those in the caller/affected set plus direct test importers.
        test_files = self._tests_for_files(affected | {file_path} | set(direct_dependencies))
        test_paths = [t["file_path"] for t in test_files]
        # Also catch tests that import the target even when not in the AST caller
        # set (e.g. imports written as dotted module names).
        for f in files:
            if not f.get("name", "").lower().startswith("test_"):
                continue
            if file_path in f.get("raw_imports", []) or any(
                Path(Path(file_path).stem).name in imp or file_path in imp
                for imp in f.get("raw_imports", [])
            ):
                if f["file_path"] not in test_paths:
                    test_paths.append(f["file_path"])
                    test_files.append({"name": f.get("name"), "file_path": f["file_path"]})

        api_contracts = self._api_contracts_for([file_path, *direct_callers, *affected])

        return {
            "found": True,
            "target": {
                "query": target,
                "file_path": file_path,
                "symbol": symbol,
                "name": file_info.get("name"),
                "line_count": file_info.get("line_count", 0),
                "folder": file_info.get("folder", ""),
            },
            "direct_callers": direct_callers,
            "indirect_affected": indirect_affected,
            "downstream_dependencies": direct_dependencies,
            "api_contracts": api_contracts,
            "tests": test_files,
            "test_count": len(test_files),
            "blast_radius": len(affected) + len(direct_dependencies),
        }

    # ------------------------------------------------------------------
    # Agent ability 2: architecture compliance
    # ------------------------------------------------------------------
    def check_architecture_compliance(
        self,
        strict: bool = True,
    ) -> dict[str, Any]:
        files, links = self._scan()
        file_map = self._file_map(files)

        cycles = self._find_cycles(files, links)
        layer_violations = self._find_layer_violations(files, links)
        uncovered = self._find_uncovered_core_classes(files, file_map)

        violations: list[dict[str, Any]] = []
        for cycle in cycles:
            violations.append(
                {
                    "type": "circular_import",
                    "severity": "CRITICAL" if strict else "WARNING",
                    "message": "Circular import detected",
                    "path": cycle,
                }
            )
        for violation in layer_violations:
            violations.append(
                {
                    "type": "cross_layer_violation",
                    "severity": "HIGH",
                    "message": violation["message"],
                    "source": violation["source"],
                    "target": violation["target"],
                }
            )
        if strict:
            for cls in uncovered:
                violations.append(
                    {
                        "type": "untested_core_class",
                        "severity": "MEDIUM",
                        "message": cls["message"],
                        "file_path": cls["file_path"],
                        "class_name": cls["class_name"],
                    }
                )

        compliant = not cycles and not layer_violations and (not strict or not uncovered)
        return {
            "compliant": compliant,
            "strict": strict,
            "summary": {
                "files_scanned": len(files),
                "import_links": len(links),
                "circular_imports": len(cycles),
                "cross_layer_violations": len(layer_violations),
                "untested_core_classes": len(uncovered) if strict else 0,
                "total_violations": len(violations),
            },
            "violations": violations,
            "cycles": cycles,
            "cross_layer_violations": layer_violations,
            "uncovered_core_classes": uncovered if strict else [],
            "workspace": str(self.workspace),
        }

    def _find_cycles(
        self,
        files: list[dict[str, Any]],
        links: list[dict[str, Any]],
    ) -> list[list[str]]:
        index: dict[str, int] = {}
        lowlink: dict[str, int] = {}
        stack: list[str] = []
        on_stack: set[str] = set()
        result: list[list[str]] = []
        counter = [0]

        def strongconnect(v: str) -> None:
            index[v] = lowlink[v] = counter[0]
            counter[0] += 1
            stack.append(v)
            on_stack.add(v)
            for link in links:
                if link["source"] != v:
                    continue
                w = link["target"]
                if w not in index:
                    strongconnect(w)
                    lowlink[v] = min(lowlink[v], lowlink[w])
                elif w in on_stack:
                    lowlink[v] = min(lowlink[v], index[w])
            if lowlink[v] == index[v]:
                component: list[str] = []
                while True:
                    w = stack.pop()
                    on_stack.remove(w)
                    component.append(w)
                    if w == v:
                        break
                if len(component) > 1 or any(
                    link["source"] == v and link["target"] == v for link in links
                ):
                    result.append(sorted(component))

        for f in files:
            if f["file_path"] not in index:
                strongconnect(f["file_path"])
        return sorted(result, key=lambda c: (len(c), c))

    def _layer_of(self, file_path: str) -> str:
        path = file_path.replace("\\", "/").lower()
        if path.startswith("tests/") or path.startswith("test_"):
            return "tests"
        if any(marker in path for marker in STORAGE_LAYER_MARKERS):
            return "infrastructure"
        if any(marker in path for marker in UI_LAYER_MARKERS):
            return "ui"
        if any(marker in path for marker in SERVICE_LAYER_MARKERS):
            return "service"
        return "core"

    def _find_layer_violations(
        self,
        files: list[dict[str, Any]],
        links: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        violations: list[dict[str, Any]] = []
        for link in links:
            src = link["source"]
            tgt = link["target"]
            src_layer = self._layer_of(src)
            tgt_layer = self._layer_of(tgt)
            message = None
            if src_layer == "ui" and tgt_layer == "infrastructure":
                message = (
                    f"UI layer file '{src}' directly imports infrastructure/storage "
                    f"file '{tgt}'. Route through a service/controller layer instead."
                )
            elif src_layer == "ui" and tgt_layer == "core" and "storage" in Path(tgt).as_posix().lower():
                message = (
                    f"UI layer file '{src}' directly imports core storage file '{tgt}'."
                )
            elif src_layer == "infrastructure" and tgt_layer == "ui":
                message = (
                    f"Infrastructure layer file '{src}' must not depend on UI layer '{tgt}'."
                )
            elif src_layer == "service" and tgt_layer == "ui":
                message = (
                    f"Service layer file '{src}' must not depend on UI layer '{tgt}'."
                )
            if message:
                violations.append(
                    {
                        "source": src,
                        "source_layer": src_layer,
                        "target": tgt,
                        "target_layer": tgt_layer,
                        "message": message,
                    }
                )
        return violations

    def _find_uncovered_core_classes(
        self,
        files: list[dict[str, Any]],
        file_map: dict[str, dict[str, Any]],
    ) -> list[dict[str, Any]]:
        test_files = [
            f for f in files
            if f.get("name", "").lower().startswith("test_") or f.get("name", "").lower().endswith("_test.py")
        ]
        referenced_symbols: set[str] = set()
        referenced_modules: set[str] = set()
        for tf in test_files:
            referenced_modules.update(tf.get("raw_imports", []))
            try:
                p = self.workspace / tf["file_path"]
                text = p.read_text(encoding="utf-8", errors="ignore")
                referenced_symbols.update(re.findall(r"\b[A-Z][A-Za-z0-9_]{2,}\b", text))
            except Exception:
                pass

        uncovered: list[dict[str, Any]] = []
        for f in files:
            if f.get("name", "").lower().startswith("test_"):
                continue
            for cls in f.get("classes", []):
                covered = cls in referenced_symbols
                if not covered:
                    # A test can also import the whole module without naming the class.
                    for imp in referenced_modules:
                        stem = Path(f.get("name", "")).stem
                        if stem and (stem in imp or f["file_path"] in imp or imp in f["file_path"]):
                            covered = True
                            break
                if not covered:
                    uncovered.append(
                        {
                            "file_path": f["file_path"],
                            "class_name": cls,
                            "message": f"Core class '{cls}' in {f['file_path']} has no direct test reference.",
                        }
                    )
        return uncovered

    # ------------------------------------------------------------------
    # Agent ability 3: smart context
    # ------------------------------------------------------------------
    def get_smart_context(
        self,
        query: str,
        include_docs: bool = True,
        include_graph: bool = True,
    ) -> dict[str, Any]:
        files, links = self._scan()
        file_path, symbol, file_info = self._resolve_target(query, files)
        if not file_path or file_info is None:
            return {
                "found": False,
                "query": query,
                "message": f"Symbol/file not found in workspace {self.workspace}",
                "definition": None,
                "imports": [],
                "callers": [],
                "api_contracts": [],
                "tests": [],
                "related_docs": [],
            }

        incoming: dict[str, list[str]] = {}
        outgoing: dict[str, list[str]] = {}
        for link in links:
            if link["source"] != link["target"]:
                incoming.setdefault(link["target"], []).append(link["source"])
                outgoing.setdefault(link["source"], []).append(link["target"])

        callers = sorted(set(incoming.get(file_path, [])))
        imports = sorted(set(outgoing.get(file_path, [])))
        api_contracts = self._api_contracts_for([file_path])
        tests = self._tests_for_files([file_path, *callers])
        related_docs = self._related_docs(file_path, symbol) if include_docs else []

        graph_extra: dict[str, Any] = {}
        if include_graph and self.storage is not None:
            graph_extra = self._load_graph_extra(file_path, symbol)

        definition = {
            "file_path": file_path,
            "symbol": symbol,
            "name": file_info.get("name"),
            "folder": file_info.get("folder", ""),
            "line_count": file_info.get("line_count", 0),
            "docstring": file_info.get("docstring", ""),
            "classes": file_info.get("classes", []),
            "functions": file_info.get("functions", []),
        }

        return {
            "found": True,
            "query": query,
            "definition": definition,
            "imports": imports,
            "callers": callers,
            "api_contracts": api_contracts,
            "tests": tests,
            "related_docs": related_docs,
            "graph_context": graph_extra,
            "markdown": self.to_markdown(
                {
                    "query": query,
                    "definition": definition,
                    "imports": imports,
                    "callers": callers,
                    "api_contracts": api_contracts,
                    "tests": tests,
                    "related_docs": related_docs,
                    "graph_context": graph_extra,
                }
            ),
        }

    def _load_graph_extra(self, file_path: str, symbol: Optional[str]) -> dict[str, Any]:
        """Best-effort enrichment from a graph storage (Kùzu/SQLite)."""
        extra: dict[str, Any] = {}
        try:
            rows = self.storage.execute_cypher(
                "MATCH (n) WHERE n.file_path = $file OR n.entity_name = $symbol "
                "OR n.title = $symbol RETURN n LIMIT 20",
                {"file": file_path, "symbol": symbol or ""},
            )
            nodes = []
            for row in rows or []:
                raw = row.get("n")
                if isinstance(raw, dict):
                    nodes.append(raw)
            if nodes:
                extra["graph_nodes"] = nodes
        except Exception:
            pass
        try:
            rows = self.storage.execute_cypher(
                "MATCH (n:Contract) RETURN n.file_path, n.endpoint, n.protocol LIMIT 20"
            )
            if rows:
                extra["graph_contracts"] = [
                    {k: v for k, v in row.items() if v is not None} for row in rows
                ]
        except Exception:
            pass
        return extra

    def to_markdown(self, context: dict[str, Any]) -> str:
        lines: list[str] = []
        lines.append(f"# Smart Context: {context.get('query')}")
        lines.append("")
        definition = context.get("definition") or {}
        if definition:
            lines.append("## Definition")
            lines.append("")
            lines.append(f"- **File**: `{definition.get('file_path')}`")
            if definition.get("symbol"):
                lines.append(f"- **Symbol**: `{definition.get('symbol')}`")
            lines.append(f"- **Lines**: {definition.get('line_count')}")
            if definition.get("docstring"):
                lines.append(f"- **Docstring**: {definition.get('docstring')}")
            if definition.get("classes"):
                lines.append(f"- **Classes**: {', '.join(definition['classes'])}")
            if definition.get("functions"):
                lines.append(f"- **Functions**: {', '.join(definition['functions'])}")
            lines.append("")

        lines.append("## Imports (downstream dependencies)")
        lines.append("")
        imports = context.get("imports") or []
        if imports:
            for item in imports:
                lines.append(f"- `{item}`")
        else:
            lines.append("_None_")
        lines.append("")

        lines.append("## Callers (upstream blast radius)")
        lines.append("")
        callers = context.get("callers") or []
        if callers:
            for item in callers:
                lines.append(f"- `{item}`")
        else:
            lines.append("_None_")
        lines.append("")

        contracts = context.get("api_contracts") or []
        if contracts:
            lines.append("## API Contracts")
            lines.append("")
            for contract in contracts:
                lines.append(
                    f"- `{contract.get('endpoint')}` ({contract.get('protocol')}) in `{contract.get('file_path')}`"
                )
            lines.append("")

        tests = context.get("tests") or []
        if tests:
            lines.append("## Related Tests")
            lines.append("")
            for test in tests:
                lines.append(f"- `{test.get('file_path')}` ({test.get('name', '')})")
            lines.append("")

        docs = context.get("related_docs") or []
        if docs:
            lines.append("## Related Docs")
            lines.append("")
            for doc in docs:
                lines.append(f"- `{doc.get('file_path')}` - {doc.get('title')}")
            lines.append("")
        return "\n".join(lines).strip() + "\n"


__all__ = ["ArchitectureGuard"]
