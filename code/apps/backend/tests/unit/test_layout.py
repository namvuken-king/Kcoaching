"""Schema export, package stubs, and the 400-line file limit."""

import ast
import importlib
from pathlib import Path

import pytest
from tests.support import CODE_ROOT

from tft_automation.config.export_schemas import export_schemas

pytestmark = pytest.mark.unit

_STUBS = (
    "tft_automation.data_catalog",
    "tft_automation.window_locator",
    "tft_automation.game_config_tool",
    "tft_automation.simulator",
    "tft_automation.adapters",
    "tft_automation.adapters.replay",
    "tft_automation.adapters.live_advisor",
    "tft_automation.adapters.gep",
    "tft_automation.advisor_output",
    "tft_automation.game_state_recognition",
    "tft_automation.gameplay_scenario",
    "tft_automation.item_management",
    "tft_automation.resource_management",
    "tft_automation.augment_selection",
    "tft_automation.reporting",
    "tft_automation.clip_recorder",
    "tft_automation.action_controller",
    "tft_automation.session_manager",
    "tft_automation.api",
)

_ROOTS = (
    CODE_ROOT / "apps" / "backend" / "src",
    CODE_ROOT / "apps" / "backend" / "tests",
    CODE_ROOT / "tools",
)


def test_stubs_import() -> None:
    for name in _STUBS:
        module = importlib.import_module(name)
        assert module.__doc__


def test_export_schemas(tmp_path: Path) -> None:
    written = export_schemas(tmp_path)
    names = {path.name for path in written}
    assert "game_state.schema.json" in names
    assert "session_record.schema.json" in names
    assert "app_config.schema.json" in names
    body = (tmp_path / "game_state.schema.json").read_text(encoding="utf-8")
    assert '"schema_version"' in body


def test_python_files_stay_within_400_lines() -> None:
    too_long: list[str] = []
    for root in _ROOTS:
        for path in root.rglob("*.py"):
            if any(part in {".venv", "venv", "site-packages"} for part in path.parts):
                continue
            count = len(path.read_text(encoding="utf-8").splitlines())
            if count > 400:
                too_long.append(f"{count} {path}")
    assert too_long == []


def test_tools_script_parses() -> None:
    source = (CODE_ROOT / "tools" / "export_schemas.py").read_text(encoding="utf-8")
    assert ast.parse(source)
