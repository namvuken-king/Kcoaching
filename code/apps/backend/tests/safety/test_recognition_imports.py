"""Recognition must not import adapters or the simulator."""

import ast

import pytest
from tests.support import CODE_ROOT

pytestmark = pytest.mark.safety

_ROOT = CODE_ROOT / "apps" / "backend" / "src" / "tft_automation" / "game_state_recognition"
_BANNED = (
    "tft_automation.adapters",
    "tft_automation.simulator",
    "tft_automation.window_locator",
)


def test_recognition_import_graph_stays_off_adapters() -> None:
    offenders: list[str] = []
    for path in _ROOT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                if any(name == banned or name.startswith(banned + ".") for banned in _BANNED):
                    offenders.append(f"{path.name} imports {name}")
    assert offenders == []
