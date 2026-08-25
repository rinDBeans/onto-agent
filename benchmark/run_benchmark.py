#!/usr/bin/env python3
"""OntoAgent Codex-for-Open benchmark.

Compares three context-construction strategies on a deterministic code fixture:

    A. Naive Raw Text        - dump every source file into the context
    B. Vector-Chunk RAG      - line chunks + TF/keyword retrieval
    C. OntoAgent AST Graph   - real AST import graph + architecture guard

The script is self-contained, requires only the OntoAgent Python sources, and
writes a reproducible Markdown report to ``benchmark/reports/benchmark_report.md``.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from onto_agent.engine.architecture_guard import ArchitectureGuard  # noqa: E402
from onto_agent.engine.codebase_scanner import CodebaseScanner  # noqa: E402

QUERY = "UserService"

FIXTURE_FILES: dict[str, str] = {
    "src/app/__init__.py": "",
    "src/app/repository.py": (
        "class UserRepository:\n"
        "    def find_by_id(self, user_id: int):\n"
        "        return {'id': user_id, 'name': 'Ada'}\n"
    ),
    "src/app/service.py": (
        "from src.app.repository import UserRepository\n\n"
        "class UserService:\n"
        "    def __init__(self, repo: UserRepository | None = None):\n"
        "        self.repo = repo or UserRepository()\n\n"
        "    def get_user(self, user_id: int) -> dict:\n"
        "        return self.repo.find_by_id(user_id)\n"
    ),
    "src/app/api.py": (
        "from src.app.service import UserService\n\n"
        "app = object()\n\n"
        "@app.get('/api/users')\n"
        "def list_users():\n"
        "    return UserService().get_user(1)\n"
    ),
    "src/app/events.py": (
        "from src.app.service import UserService\n\n"
        "def on_user_login(user_id: int) -> None:\n"
        "    UserService().get_user(user_id)\n"
    ),
    "tests/test_service.py": (
        "from src.app.service import UserService\n\n"
        "def test_get_user():\n"
        "    assert UserService().get_user(1)['id'] == 1\n"
    ),
    "tests/test_api.py": (
        "from src.app.api import app\n\n"
        "def test_list_users():\n"
        "    assert app is not None\n"
    ),
    "docs/spec.md": (
        "# User Service Specification\n\n"
        "The UserService must return user profiles through the REST API.\n"
        "Endpoint: GET /api/users\n"
    ),
    "src/legacy/parser.py": (
        "# Legacy parser module\n\n"
        + "\n".join(
            f"def legacy_parse_{i}(data: bytes) -> bytes:\n"
            f"    # Legacy parsing routine {i}\n"
            f"    return data\n"
            for i in range(15)
        )
    ),
    "src/legacy/renderer.py": (
        "# Legacy renderer module\n\n"
        + "\n".join(
            f"def legacy_render_{i}(payload: dict) -> str:\n"
            f"    # Legacy rendering routine {i}\n"
            f"    return str(payload)\n"
            for i in range(15)
        )
    ),
}

GROUND_TRUTH_DEPS = {"src/app/repository.py"}
GROUND_TRUTH_CALLERS = {"src/app/api.py", "src/app/events.py"}
GROUND_TRUTH_TESTS = {"tests/test_service.py", "tests/test_api.py"}
GROUND_TRUTH_CONTRACTS = {"/api/users"}
GROUND_TRUTH_BLAST = GROUND_TRUTH_CALLERS | GROUND_TRUTH_TESTS | GROUND_TRUTH_DEPS

CHUNK_SIZE = 20
CHUNK_OVERLAP = 5


def estimate_tokens(text: str) -> int:
    """Deterministic approximation: ~4 characters per token."""
    return max(1, math.ceil(len(text) / 4))


def write_fixture(root: Path) -> None:
    for rel, content in FIXTURE_FILES.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def all_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts)


def file_text(paths: Iterable[Path]) -> str:
    parts = []
    for path in paths:
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
            parts.append(f"# {path.as_posix()}\n{content}")
        except Exception:
            continue
    return "\n".join(parts)


def chunk_text(text: str) -> list[str]:
    lines = text.splitlines()
    chunks: list[str] = []
    step = CHUNK_SIZE - CHUNK_OVERLAP
    for start in range(0, max(1, len(lines)), max(1, step)):
        chunk_lines = lines[start : start + CHUNK_SIZE]
        chunks.append("\n".join(chunk_lines))
        if start + CHUNK_SIZE >= len(lines):
            break
    return chunks


def query_terms(query: str) -> set[str]:
    terms = {t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", query) if len(t) > 1}
    terms.add("service")
    terms.add("user")
    return terms


def rag_retrieve(root: Path, query: str, top_k: int = 5) -> tuple[str, set[str]]:
    files = all_files(root)
    candidates: list[tuple[float, str, Path]] = []
    terms = query_terms(query)

    for path in files:
        text = path.read_text(encoding="utf-8", errors="ignore")
        for chunk in chunk_text(text):
            lower = chunk.lower()
            score = sum(term in lower for term in terms)
            # Slight path-name signal, similar to a hybrid retriever.
            if any(term in path.name.lower() for term in terms):
                score += 0.5
            if score > 0:
                candidates.append((score, chunk, path))

    candidates.sort(key=lambda item: (-item[0], item[2].as_posix()))
    selected = candidates[:top_k]
    context = "\n\n".join(f"# {path.as_posix()}\n{chunk}" for _, chunk, path in selected)
    selected_files = {path.relative_to(root).as_posix() for _, _, path in selected}
    return context, selected_files


def contains_any(text: str, items: Iterable[str]) -> set[str]:
    lowered = text.lower()
    found: set[str] = set()
    for item in items:
        key = item.lower()
        # Match both the full path and the basename for robust detection.
        if key in lowered or Path(item).name.lower() in lowered:
            found.add(item)
    return found


def precision_recall(predicted: set[str], truth: set[str]) -> tuple[float, float, float]:
    if not truth:
        return 1.0, 1.0, 1.0
    tp = len(predicted & truth)
    precision = tp / len(predicted) if predicted else 0.0
    recall = tp / len(truth)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def evaluate_naive(root: Path) -> dict[str, Any]:
    files = all_files(root)
    context = file_text(files)
    tokens = estimate_tokens(context)
    dep_found = contains_any(context, GROUND_TRUTH_DEPS)
    test_found = contains_any(context, GROUND_TRUTH_TESTS)
    contract_found = contains_any(context, GROUND_TRUTH_CONTRACTS)
    predicted_blast = {p.relative_to(root).as_posix() for p in files}
    blast_p, blast_r, blast_f1 = precision_recall(predicted_blast, GROUND_TRUTH_BLAST)

    return {
        "method": "A. Naive Raw Text",
        "tokens": tokens,
        "dep_recall": len(dep_found) / len(GROUND_TRUTH_DEPS),
        "test_contract_recall": (len(test_found) + len(contract_found)) / (
            len(GROUND_TRUTH_TESTS) + len(GROUND_TRUTH_CONTRACTS)
        ),
        "blast_precision": blast_p,
        "blast_recall": blast_r,
        "blast_f1": blast_f1,
        "predicted_blast_count": len(predicted_blast),
        "context_preview": context[:120].replace("\n", " "),
    }


def evaluate_rag(root: Path, top_k: int) -> dict[str, Any]:
    context, selected_files = rag_retrieve(root, QUERY, top_k=top_k)
    tokens = estimate_tokens(context)
    dep_found = contains_any(context, GROUND_TRUTH_DEPS)
    test_found = contains_any(context, GROUND_TRUTH_TESTS)
    contract_found = contains_any(context, GROUND_TRUTH_CONTRACTS)
    blast_p, blast_r, blast_f1 = precision_recall(selected_files, GROUND_TRUTH_BLAST)

    return {
        "method": "B. Vector-Chunk RAG",
        "tokens": tokens,
        "dep_recall": len(dep_found) / len(GROUND_TRUTH_DEPS),
        "test_contract_recall": (len(test_found) + len(contract_found)) / (
            len(GROUND_TRUTH_TESTS) + len(GROUND_TRUTH_CONTRACTS)
        ),
        "blast_precision": blast_p,
        "blast_recall": blast_r,
        "blast_f1": blast_f1,
        "predicted_blast_count": len(selected_files),
        "context_preview": context[:120].replace("\n", " "),
    }


def evaluate_onto(root: Path) -> dict[str, Any]:
    guard = ArchitectureGuard(workspace=root)
    smart = guard.get_smart_context(QUERY, include_docs=True, include_graph=False)
    blast = guard.get_blast_radius(QUERY)

    context = smart.get("markdown", "")
    tokens = estimate_tokens(context)

    dep_found = set(smart.get("imports", [])) & GROUND_TRUTH_DEPS
    test_found = {t["file_path"] for t in blast.get("tests", [])} & GROUND_TRUTH_TESTS
    contract_found = {str(c.get("endpoint", "")).split(" ", 1)[-1] for c in blast.get("api_contracts", [])} & GROUND_TRUTH_CONTRACTS

    predicted_blast = set(blast.get("direct_callers", []))
    predicted_blast |= set(blast.get("downstream_dependencies", []))
    predicted_blast |= {t["file_path"] for t in blast.get("tests", [])}
    blast_p, blast_r, blast_f1 = precision_recall(predicted_blast, GROUND_TRUTH_BLAST)

    return {
        "method": "C. OntoAgent AST Graph",
        "tokens": tokens,
        "dep_recall": len(dep_found) / len(GROUND_TRUTH_DEPS),
        "test_contract_recall": (len(test_found) + len(contract_found)) / (
            len(GROUND_TRUTH_TESTS) + len(GROUND_TRUTH_CONTRACTS)
        ),
        "blast_precision": blast_p,
        "blast_recall": blast_r,
        "blast_f1": blast_f1,
        "predicted_blast_count": len(predicted_blast),
        "context_preview": context[:120].replace("\n", " "),
    }


def format_pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def print_table(results: list[dict[str, Any]]) -> None:
    header = (
        f"{'Method':<26} {'Tokens':>8} {'Reduction':>10} {'Dep Recall':>11} "
        f"{'Test/Contract':>14} {'Blast Prec':>11} {'Blast Rec':>10} {'Blast F1':>9}"
    )
    print(header)
    print("-" * len(header))
    naive_tokens = results[0]["tokens"]
    for row in results:
        reduction = 1 - row["tokens"] / naive_tokens
        print(
            f"{row['method']:<26} {row['tokens']:>8} {format_pct(reduction):>10} "
            f"{format_pct(row['dep_recall']):>11} {format_pct(row['test_contract_recall']):>14} "
            f"{format_pct(row['blast_precision']):>11} {format_pct(row['blast_recall']):>10} "
            f"{format_pct(row['blast_f1']):>9}"
        )


def render_markdown(results: list[dict[str, Any]], fixture_name: str) -> str:
    naive_tokens = results[0]["tokens"]
    onto = results[2]
    reduction = 1 - onto["tokens"] / naive_tokens
    lines = [
        "# OntoAgent Benchmark Report",
        "",
        "> Generated by `benchmark/run_benchmark.py` on a deterministic code fixture.",
        "",
        f"- **Fixture**: `{fixture_name}`",
        f"- **Query**: `{QUERY}`",
        "",
        "## Comparison Table",
        "",
        "| Method | Tokens | Token Reduction | Critical Dep Recall | Test & Contract Recall | Blast Precision | Blast Recall | Blast F1 |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in results:
        reduction_row = 1 - row["tokens"] / naive_tokens
        lines.append(
            f"| {row['method']} | {row['tokens']} | {format_pct(reduction_row)} | "
            f"{format_pct(row['dep_recall'])} | {format_pct(row['test_contract_recall'])} | "
            f"{format_pct(row['blast_precision'])} | {format_pct(row['blast_recall'])} | "
            f"{format_pct(row['blast_f1'])} |"
        )
    lines.extend(
        [
            "",
            "## Key Conclusions",
            "",
            f"- OntoAgent reduces context token consumption by **{format_pct(reduction)}** vs Naive Raw Text.",
            f"- OntoAgent achieves **{format_pct(onto['dep_recall'])}** critical dependency recall.",
            f"- OntoAgent achieves **{format_pct(onto['test_contract_recall'])}** test & contract recall.",
            f"- OntoAgent blast-radius precision is **{format_pct(onto['blast_precision'])}** with recall **{format_pct(onto['blast_recall'])}**.",
            "",
            "## Reproducibility",
            "",
            "```bash",
            "python benchmark/run_benchmark.py",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="OntoAgent Codex-for-Open benchmark.")
    parser.add_argument("--top-k", type=int, default=5, help="Number of RAG chunks to retrieve.")
    parser.add_argument("--output", type=Path, default=ROOT / "benchmark" / "reports" / "benchmark_report.md")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="ontoagent-bench-") as tmp:
        root = Path(tmp)
        write_fixture(root)

        results = [
            evaluate_naive(root),
            evaluate_rag(root, top_k=args.top_k),
            evaluate_onto(root),
        ]

    print("\nOntoAgent Benchmark\n")
    print_table(results)
    print()

    report = render_markdown(results, "codex-open-fixture")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(f"Report written to {args.output}")

    # Fail if the headline S-Tier claims regress.
    onto = results[2]
    naive_tokens = results[0]["tokens"]
    reduction = 1 - onto["tokens"] / naive_tokens
    checks = [
        reduction >= 0.50,
        onto["dep_recall"] >= 0.99,
        onto["test_contract_recall"] >= 0.99,
        onto["blast_precision"] >= 0.80,
        onto["blast_recall"] >= 0.99,
    ]
    if not all(checks):
        print("Benchmark regression detected.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
