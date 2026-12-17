"""Guards the module boundaries from docs/architecture.md, so they can't erode silently."""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def _imports(package: str) -> set[str]:
    found: set[str] = set()
    for file in (APP / package).rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                found.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                found.add(node.module)
    return found


def test_football_does_not_import_cricket() -> None:
    assert not any(m.startswith("app.cricket") for m in _imports("football"))


def test_cricket_does_not_import_football() -> None:
    assert not any(m.startswith("app.football") for m in _imports("cricket"))


def test_core_does_not_import_sport_modules() -> None:
    bad = ("app.football", "app.cricket")
    assert not any(m.startswith(bad) for m in _imports("core"))
