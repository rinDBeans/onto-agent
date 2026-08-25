"""Tests for the OntoAgent architecture guard (DSH/agent cognitive abilities)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from onto_agent.engine import ArchitectureGuard  # noqa: E402


def _write_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "mini_repo"
    (repo / "src" / "app").mkdir(parents=True)
    (repo / "tests").mkdir()
    (repo / "src" / "app" / "service.py").write_text(
        "class UserService:\n"
        "    def get(self):\n"
        "        return 1\n",
        encoding="utf-8",
    )
    (repo / "src" / "app" / "api.py").write_text(
        "from src.app.service import UserService\n\n"
        "@app.get('/api/users')\n"
        "def list_users():\n"
        "    return UserService().get()\n",
        encoding="utf-8",
    )
    (repo / "tests" / "test_service.py").write_text(
        "from src.app.service import UserService\n\n"
        "def test_get():\n"
        "    assert UserService().get() == 1\n",
        encoding="utf-8",
    )
    return repo


def test_blast_radius_resolves_file_and_tests(tmp_path: Path) -> None:
    repo = _write_repo(tmp_path)
    guard = ArchitectureGuard(repo)
    result = guard.get_blast_radius("src/app/service.py")

    assert result["found"] is True
    assert result["target"]["file_path"] == "src/app/service.py"
    assert "src/app/api.py" in result["direct_callers"]
    assert any(t["file_path"] == "tests/test_service.py" for t in result["tests"])


def test_blast_radius_resolves_symbol(tmp_path: Path) -> None:
    repo = _write_repo(tmp_path)
    guard = ArchitectureGuard(repo)
    result = guard.get_blast_radius("UserService")

    assert result["found"] is True
    assert result["target"]["symbol"] == "UserService"
    assert result["target"]["file_path"] == "src/app/service.py"


def test_compliance_reports_cycles_and_uncovered(tmp_path: Path) -> None:
    repo = _write_repo(tmp_path)
    # Add a circular import pair.
    (repo / "src" / "app" / "a.py").write_text(
        "from src.app.b import b_func\n\ndef a_func():\n    return b_func()\n",
        encoding="utf-8",
    )
    (repo / "src" / "app" / "b.py").write_text(
        "from src.app.a import a_func\n\ndef b_func():\n    return a_func()\n",
        encoding="utf-8",
    )
    guard = ArchitectureGuard(repo)
    result = guard.check_architecture_compliance(strict=False)

    assert result["summary"]["circular_imports"] >= 1
    assert any(v["type"] == "circular_import" for v in result["violations"])


def test_smart_context_returns_markdown(tmp_path: Path) -> None:
    repo = _write_repo(tmp_path)
    guard = ArchitectureGuard(repo)
    result = guard.get_smart_context("UserService")

    assert result["found"] is True
    assert result["definition"]["file_path"] == "src/app/service.py"
    assert "UserService" in result["markdown"]
    assert "# Smart Context" in result["markdown"]


def test_dsh_plugin_package_declares_bundle() -> None:
    """The DSH integration is a Cordis plugin bundle, not only a SKILL.md."""
    import json

    root = ROOT
    pkg_file = root / "integrations" / "dsh" / "onto-agent-plugin" / "package.json"
    assert pkg_file.is_file()
    data = json.loads(pkg_file.read_text(encoding="utf-8"))
    assert data["name"] == "@onto-agent/dsh-plugin"
    assert data["dsh"]["bundle"]["patch"] == "./cordis.patch.yml"
    assert (pkg_file.parent / "cordis.patch.yml").is_file()
    assert (pkg_file.parent / "lib" / "index.js").is_file()
