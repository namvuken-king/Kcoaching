"""Decision packages may import shared and their own modules, not the rest of the app."""

import ast
import sys

import pytest
from tests.support import CODE_ROOT

pytestmark = pytest.mark.unit

_PACKAGES = ("item_management", "resource_management", "augment_selection")
_ROOT = CODE_ROOT / "apps" / "backend" / "src" / "tft_automation"


def test_decision_modules_import_only_shared() -> None:
    stdlib = sys.stdlib_module_names
    offenders: list[str] = []
    for package in _PACKAGES:
        for path in (_ROOT / package).rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                else:
                    continue
                for name in names:
                    if _allowed(name, package, stdlib):
                        continue
                    offenders.append(f"{path.name} imports {name}")
    assert offenders == []


def _allowed(name: str, package: str, stdlib: frozenset[str] | set[str]) -> bool:
    if name.startswith("tft_automation.shared"):
        return True
    own = f"tft_automation.{package}"
    if name == own or name.startswith(own + "."):
        return True
    top = name.split(".", maxsplit=1)[0]
    return top in stdlib
