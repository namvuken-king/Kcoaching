"""action_controller stays on the shared executor protocol."""

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

_ROOT = Path(__file__).resolve().parents[3] / "src" / "tft_automation" / "action_controller"
_BANNED = ("simulator", "adapters", "data_catalog")


def test_package_does_not_import_simulator_or_adapters() -> None:
    offenders: list[str] = []
    for path in _ROOT.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            name = ""
            if isinstance(node, ast.Import):
                name = " ".join(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                name = node.module
            if any(banned in name for banned in _BANNED):
                offenders.append(f"{path.name}: {name}")
    assert offenders == []
