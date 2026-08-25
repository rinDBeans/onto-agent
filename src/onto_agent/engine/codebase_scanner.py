"""Production AST-based Codebase Scanner and Ontology Ingestion Engine.

This module scans a real local repository (Python, TypeScript, configuration,
documentation), extracts genuine Project metadata, DataModels (AST classes),
Contracts (FastAPI/REST endpoints), TestCases, and ADR/Specs, and populates
the live Kùzu graph database.
"""

from __future__ import annotations

import ast
import json
import os
import re
from pathlib import Path
from typing import Any, Optional

from onto_agent.storage.kuzu_store import KuzuGraphStorage


IGNORE_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".onto_data",
    "dist",
    "build",
    ".venv",
    "venv",
    ".pytest_cache",
    ".mypy_cache",
    ".system_generated",
    "scratch",
}


class CodebaseScanner:
    """Scans a real codebase directory and extracts genuine ontology entities."""

    def __init__(self, root_dir: str | Path) -> None:
        self.root_dir = Path(root_dir).resolve()
        if not self.root_dir.is_dir():
            raise ValueError(f"Target path does not exist or is not a directory: {self.root_dir}")

    def _collect_files(self, extensions: set[str]) -> list[Path]:
        """Fast pruned directory traversal skipping ignored folders eagerly at parent level."""
        matched: list[Path] = []
        for root, dirs, files in os.walk(self.root_dir):
            # Prune ignored directories in-place so os.walk never enters them
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS and not d.startswith(".")]
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if ext in extensions:
                    matched.append(Path(root) / f)
        return matched

    def scan_metadata(self) -> dict[str, Any]:
        """Extract project name and high-level descriptors."""
        project_name = self.root_dir.name
        repo_url = ""
        description = "Local Software Engineering Repository"
        version = "1.0.0"

        # Check pyproject.toml
        pyproject_file = self.root_dir / "pyproject.toml"
        if pyproject_file.is_file():
            try:
                content = pyproject_file.read_text(encoding="utf-8")
                name_match = re.search(r'name\s*=\s*["\']([^"\']+)["\']', content)
                if name_match:
                    project_name = name_match.group(1)
                desc_match = re.search(r'description\s*=\s*["\']([^"\']+)["\']', content)
                if desc_match:
                    description = desc_match.group(1)
                ver_match = re.search(r'version\s*=\s*["\']([^"\']+)["\']', content)
                if ver_match:
                    version = ver_match.group(1)
            except Exception:
                pass

        # Check package.json if pyproject not found
        pkg_file = self.root_dir / "package.json"
        if pkg_file.is_file() and project_name == self.root_dir.name:
            try:
                data = json.loads(pkg_file.read_text(encoding="utf-8"))
                project_name = data.get("name", project_name)
                description = data.get("description", description)
                version = data.get("version", version)
            except Exception:
                pass

        return {
            "name": project_name,
            "title": f"{project_name} (Production Codebase)",
            "description": description,
            "version": version,
            "repo_url": repo_url,
            "root_path": str(self.root_dir),
        }

    def _parse_single_py_class(self, py_file: Path) -> list[dict[str, Any]]:
        if "test" in py_file.name.lower():
            return []
        try:
            rel_path = str(py_file.relative_to(self.root_dir)).replace("\\", "/")
            content = py_file.read_text(encoding="utf-8", errors="ignore")
            tree = ast.parse(content, filename=str(py_file))
            res = []
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    doc = ast.get_docstring(node) or f"Class defined in {rel_path}:{node.lineno}"
                    methods = [n.name for n in node.body if isinstance(n, ast.FunctionDef)]
                    res.append({
                        "entity_name": node.name,
                        "schema_definition": f"File: {rel_path}:{node.lineno} | Methods: {', '.join(methods[:5])}",
                        "description": doc[:200],
                        "file_path": rel_path,
                        "line_no": node.lineno,
                    })
            return res
        except Exception:
            return []

    def scan_python_classes(self) -> list[dict[str, Any]]:
        """Parse all Python files in parallel and extract class definitions as DataModels."""
        py_files = self._collect_files({".py"})
        models: list[dict[str, Any]] = []

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(32, (os.cpu_count() or 4) * 4)) as pool:
            results = pool.map(self._parse_single_py_class, py_files)
            for r in results:
                models.extend(r)

        return models

    def _parse_single_api_endpoint(self, py_file: Path) -> list[dict[str, Any]]:
        try:
            rel_path = str(py_file.relative_to(self.root_dir)).replace("\\", "/")
            content = py_file.read_text(encoding="utf-8", errors="ignore")
            pattern = re.compile(r'@(?:app|router|api)\.(get|post|put|delete|patch)\(\s*["\']([^"\']+)["\']', re.IGNORECASE)
            res = []
            for match in pattern.finditer(content):
                method = match.group(1).upper()
                route = match.group(2)
                res.append({
                    "protocol": "HTTP_REST",
                    "endpoint": f"{method} {route}",
                    "request_schema": {"file": rel_path, "method": method, "route": route},
                    "response_schema": {"status": 200, "protocol": "JSON"},
                    "file_path": rel_path,
                })
            return res
        except Exception:
            return []

    def scan_api_endpoints(self) -> list[dict[str, Any]]:
        """Extract FastAPI/Flask API routes in parallel as Contract entities."""
        py_files = self._collect_files({".py"})
        contracts: list[dict[str, Any]] = []

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(32, (os.cpu_count() or 4) * 4)) as pool:
            results = pool.map(self._parse_single_api_endpoint, py_files)
            for r in results:
                contracts.extend(r)

        return contracts

    def _parse_single_test_file(self, py_file: Path) -> Optional[dict[str, Any]]:
        if not py_file.name.startswith("test_") and not py_file.name.endswith("_test.py"):
            return None
        try:
            rel_path = str(py_file.relative_to(self.root_dir)).replace("\\", "/")
            content = py_file.read_text(encoding="utf-8", errors="ignore")
            tree = ast.parse(content, filename=str(py_file))
            func_names = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
            return {
                "name": py_file.stem,
                "steps": f"Runs suite with {len(func_names)} test functions in {rel_path}",
                "expected_output": "All test assertions PASS without regressions",
                "file_path": rel_path,
                "test_count": len(func_names),
            }
        except Exception:
            return None

    def scan_test_cases(self) -> list[dict[str, Any]]:
        """Extract real test files in parallel as TestCase entities."""
        py_files = self._collect_files({".py"})
        tests: list[dict[str, Any]] = []

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(32, (os.cpu_count() or 4) * 4)) as pool:
            results = pool.map(self._parse_single_test_file, py_files)
            for r in results:
                if r:
                    tests.append(r)

        return tests

    def _parse_single_md_spec(self, md_file: Path) -> Optional[dict[str, Any]]:
        try:
            rel_path = str(md_file.relative_to(self.root_dir)).replace("\\", "/")
            content = md_file.read_text(encoding="utf-8", errors="ignore")
            first_heading = md_file.stem
            for line in content.splitlines():
                if line.startswith("# "):
                    first_heading = line.replace("# ", "").strip()
                    break

            return {
                "title": first_heading[:80],
                "markdown_content": content[:400] + ("..." if len(content) > 400 else ""),
                "version": "1.0.0",
                "status": "approved",
                "file_path": rel_path,
            }
        except Exception:
            return None

    def scan_docs_and_specs(self) -> list[dict[str, Any]]:
        """Extract real docs and markdown specs in parallel."""
        md_files = self._collect_files({".md", ".markdown"})
        specs: list[dict[str, Any]] = []

        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(32, (os.cpu_count() or 4) * 4)) as pool:
            results = pool.map(self._parse_single_md_spec, md_files)
            for r in results:
                if r:
                    specs.append(r)

        return specs

    def scan_files_and_imports(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Scan 100% of all source and doc files in workspace and construct AST dependency graph."""
        all_files = self._collect_files({".py", ".ts", ".tsx", ".js", ".jsx", ".md", ".markdown", ".json", ".toml", ".yaml", ".yml", ".css", ".html"})
        
        module_index: dict[str, str] = {}
        file_map: dict[str, dict[str, Any]] = {}

        for p in all_files:
            rel = str(p.relative_to(self.root_dir)).replace("\\", "/")
            stem = p.stem
            ext = p.suffix
            module_index[stem] = rel
            module_index[p.name] = rel
            
            parts = rel.split("/")
            if parts[0] == "src" and len(parts) > 1:
                dotted = ".".join(parts[1:]).replace(ext, "")
                module_index[dotted] = rel
            dotted_full = ".".join(parts).replace(ext, "")
            module_index[dotted_full] = rel
            
            try:
                content = p.read_text(encoding="utf-8", errors="ignore")
                lines = content.splitlines()
                line_count = len(lines)
            except Exception:
                content = ""
                lines = []
                line_count = 0

            docstring = ""
            if ext in (".md", ".markdown"):
                for l in lines:
                    if l.startswith("# "):
                        docstring = l.replace("# ", "").strip()
                        break
                if not docstring and lines:
                    docstring = lines[0].strip()[:80]
            elif ext in (".json", ".toml", ".yaml", ".yml"):
                docstring = f"Configuration file ({ext[1:].upper()})"

            file_map[rel] = {
                "file_path": rel,
                "name": p.name,
                "folder": "/".join(parts[:-1]) if len(parts) > 1 else "root",
                "line_count": line_count,
                "ext": ext,
                "docstring": docstring,
                "classes": [],
                "functions": [],
                "raw_imports": [],
            }

        file_nodes: list[dict[str, Any]] = []
        for p in all_files:
            rel = str(p.relative_to(self.root_dir)).replace("\\", "/")
            file_info = file_map[rel]
            if p.suffix == ".py":
                try:
                    content = p.read_text(encoding="utf-8", errors="ignore")
                    tree = ast.parse(content, filename=str(p))
                    if not file_info["docstring"]:
                        file_info["docstring"] = ast.get_docstring(tree) or ""

                    for node in ast.iter_child_nodes(tree):
                        if isinstance(node, ast.ClassDef):
                            file_info["classes"].append(node.name)

                    # Collect every function/method in the file, not only the
                    # top-level ones, so the smart context can list a real API
                    # surface. Duplicate names from nested scopes are collapsed.
                    for node in ast.walk(tree):
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            if node.name not in file_info["functions"]:
                                file_info["functions"].append(node.name)

                    # Imports can be nested inside functions, TYPE_CHECKING
                    # blocks, try/except or classes. Walking the full tree makes
                    # the AST dependency network closer to the real call graph.
                    for node in ast.walk(tree):
                        if isinstance(node, ast.Import):
                            for alias in node.names:
                                file_info["raw_imports"].append(alias.name)
                        elif isinstance(node, ast.ImportFrom):
                            mod = node.module or ""
                            file_info["raw_imports"].append(mod)
                except Exception:
                    pass
            elif p.suffix in (".ts", ".tsx", ".js", ".jsx"):
                try:
                    content = p.read_text(encoding="utf-8", errors="ignore")
                    for match in re.finditer(r'import\s+.*?from\s+[\'"]([^\'"]+)[\'"]', content):
                        file_info["raw_imports"].append(match.group(1))
                except Exception:
                    pass

            file_nodes.append(file_info)

        import_links: list[dict[str, Any]] = []
        for src_file in file_nodes:
            src_path = src_file["file_path"]
            src_dir = (self.root_dir / src_path).parent
            
            for imp in src_file["raw_imports"]:
                if not imp:
                    continue
                target_rel = None
                
                if imp in module_index:
                    target_rel = module_index[imp]
                else:
                    if imp.startswith("."):
                        candidate = (src_dir / imp).resolve()
                        for ext in ("", ".ts", ".tsx", ".js", ".py", "/index.ts", "/index.js"):
                            cand_path = Path(str(candidate) + ext)
                            if cand_path.is_file():
                                try:
                                    target_rel = str(cand_path.relative_to(self.root_dir)).replace("\\", "/")
                                    break
                                except Exception:
                                    pass
                    else:
                        last_part = imp.split(".")[-1]
                        if last_part in module_index:
                            target_rel = module_index[last_part]

                if target_rel and target_rel != src_path:
                    import_links.append({
                        "source": src_path,
                        "target": target_rel,
                        "relation": "IMPORTS",
                    })

        seen_links = set()
        deduped_links = []
        for l in import_links:
            key = (l["source"], l["target"])
            if key not in seen_links:
                seen_links.add(key)
                deduped_links.append(l)

        return file_nodes, deduped_links

    def scan_and_ingest(self, storage: KuzuGraphStorage, clear_existing: bool = True) -> dict[str, Any]:
        """Perform full scan and ingest into live Kùzu graph storage."""
        if clear_existing:
            from onto_agent.storage.schema import NODE_SCHEMA, RELATION_SCHEMA
            # 1. Delete all relationships first to avoid referential integrity constraints
            for rel in RELATION_SCHEMA:
                try:
                    storage.execute_cypher(f"MATCH ()-[r:{rel}]->() DELETE r")
                except Exception:
                    pass

            # 2. Then delete all nodes cleanly
            for cls in NODE_SCHEMA:
                try:
                    storage.execute_cypher(f"MATCH (n:{cls}) DELETE n")
                except Exception:
                    pass

        meta = self.scan_metadata()
        classes = self.scan_python_classes()
        endpoints = self.scan_api_endpoints()
        test_suites = self.scan_test_cases()
        docs = self.scan_docs_and_specs()
        files, import_links = self.scan_files_and_imports()

        # 1. Create Project Node
        proj_id = storage.create_node("Project", {
            "name": meta["name"],
            "repo_url": meta["repo_url"],
        })

        # 2. Ingest DataModels (Files and Classes)
        file_to_node_id: dict[str, str] = {}
        model_nodes = []

        # First ingest File Module DataModels
        for f in files:
            nid = storage.create_node("DataModel", {
                "entity_name": f["name"],
                "schema_definition": f"File:{f['file_path']} | Lines:{f['line_count']} | Imports:{len(f['raw_imports'])} | Classes:{', '.join(f['classes'][:4])}",
            })
            file_to_node_id[f["file_path"]] = nid
            model_nodes.append(nid)

        # Ingest key class definitions
        for c in classes:
            nid = storage.create_node("DataModel", {
                "entity_name": c["entity_name"],
                "schema_definition": c["schema_definition"],
            })
            model_nodes.append(nid)

        # 3. Ingest Specs from docs
        spec_nodes = []
        for doc in docs:
            nid = storage.create_node("Spec", {
                "title": doc["title"],
                "markdown_content": doc["markdown_content"],
                "version": doc["version"],
                "status": doc["status"],
            })
            spec_nodes.append(nid)

        # 4. Ingest Contracts (API Endpoints)
        contract_nodes = []
        for ep in endpoints:
            nid = storage.create_node("Contract", {
                "protocol": ep["protocol"],
                "endpoint": ep["endpoint"],
                "request_schema": ep["request_schema"],
                "response_schema": ep["response_schema"],
            })
            contract_nodes.append(nid)

        # 5. Ingest Real TestCases
        test_nodes = []
        for t in test_suites:
            nid = storage.create_node("TestCase", {
                "name": t["name"],
                "steps": t["steps"],
                "expected_output": t["expected_output"],
            })
            test_nodes.append(nid)

        # 6. Ingest Core Architecture Plan & Task
        plan_id = storage.create_node("Plan", {
            "goal": f"Architectural Governance for {meta['name']}",
            "execution_strategy": "OntoAgent AST-Mapped Domain Graph",
            "status": "in_progress",
        })

        if spec_nodes:
            storage.create_link(spec_nodes[0], "DECOMPOSES_TO", plan_id)

        # Link DataModels & Contracts to Plan
        for m_id in model_nodes:
            try:
                storage.create_link(plan_id, "DEFINES_SCHEMA", m_id)
            except Exception:
                pass

        for c_id in contract_nodes:
            try:
                storage.create_link(plan_id, "ESTABLISHES_CONTRACT", c_id)
            except Exception:
                pass

        # 7. Create Primary Tasks and Link to Tests
        task_id = storage.create_node("Task", {
            "title": f"Execute Core Engine Test Suites for {meta['name']}",
            "action_type": "code_generation",
            "target_files": [t["file_path"] for t in test_suites[:4]],
            "status": "running",
        })
        storage.create_link(plan_id, "BREAKS_DOWN_INTO", task_id)

        for t_id in test_nodes:
            try:
                storage.create_link(task_id, "VALIDATED_BY", t_id)
            except Exception:
                pass

        # 8. Create Steering Guideline
        steer_id = storage.create_node("Steering", {
            "guideline": f"Strict adherence to {meta['name']} schema typing and zero breaking changes on REST contracts",
            "level": "MANDATORY_HARD",
            "active": True,
        })
        storage.create_link(task_id, "GOVERNED_BY", steer_id)

        return {
            "status": "success",
            "project_name": meta["name"],
            "root_path": str(self.root_dir),
            "files_scanned": len(files),
            "import_links_count": len(import_links),
            "stats": {
                "files_extracted": len(files),
                "data_models_extracted": len(model_nodes),
                "contracts_extracted": len(contract_nodes),
                "test_cases_extracted": len(test_nodes),
                "specs_extracted": len(spec_nodes),
                "total_entities_ingested": 1 + len(model_nodes) + len(contract_nodes) + len(test_nodes) + len(spec_nodes) + 3,
            },
        }
