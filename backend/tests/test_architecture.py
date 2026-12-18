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


def test_sport_modules_do_not_import_the_assistant() -> None:
    # The assistant builds on the sports, never the other way round.
    for sport in ("football", "cricket", "shared", "core"):
        assert not any(m.startswith("app.assistant") for m in _imports(sport)), sport


def test_assistant_tools_stay_within_their_sport() -> None:
    def tool_imports(name: str) -> set[str]:
        found: set[str] = set()
        tree = ast.parse((APP / "assistant" / name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                found.add(node.module)
        return found

    assert not any(m.startswith("app.football") for m in tool_imports("cricket_tools.py"))
    assert not any(m.startswith("app.cricket") for m in tool_imports("football_tools.py"))


def test_live_client_does_not_import_a_sport() -> None:
    bad = ("app.football", "app.cricket", "app.assistant")
    assert not any(m.startswith(bad) for m in _imports("live"))
