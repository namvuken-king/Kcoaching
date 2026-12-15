"""S-02: denylist names are rejected in the AST and absent from this repo."""

from pathlib import Path

import pytest
from tests.support import CODE_ROOT

from tft_automation.safety_guard.denylist_scan import load_denylist, scan_python_tree

pytestmark = [pytest.mark.unit, pytest.mark.safety]


def test_repository_has_no_denylist_imports() -> None:
    patterns = load_denylist(CODE_ROOT / "config" / "input_injection_denylist.txt")
    assert "pyautogui" in patterns
    assert "mouse_event" in patterns
    assert scan_python_tree(CODE_ROOT, patterns) == ()


def test_scanner_flags_imports_and_skips_the_hotkey_exception(tmp_path: Path) -> None:
    (tmp_path / "plain.py").write_text('TEXT = "pyautogui"\n', encoding="utf-8")
    assert scan_python_tree(tmp_path, ["pyautogui"]) == ()
    (tmp_path / "mod.py").write_text("import pyautoit\n", encoding="utf-8")
    assert scan_python_tree(tmp_path, ["autoit"]) == ()
    hits = scan_python_tree(tmp_path, ["pyautoit"])
    assert len(hits) == 1
    (tmp_path / "extra.py").write_text("import pyautogui.extra\n", encoding="utf-8")
    assert scan_python_tree(tmp_path, ["pyautogui"])
    (tmp_path / "call.py").write_text("value.mouse_event()\n", encoding="utf-8")
    assert any("mouse_event" in hit for hit in scan_python_tree(tmp_path, ["mouse_event"]))
    (tmp_path / "broken.py").write_text("def (\n", encoding="utf-8")
    assert any("syntax" in hit for hit in scan_python_tree(tmp_path, ["pyautogui"]))
    hidden = tmp_path / ".venv"
    hidden.mkdir()
    (hidden / "evil.py").write_text("import pyautogui\n", encoding="utf-8")
    api = tmp_path / "pkg" / "api"
    api.mkdir(parents=True)
    (api / "hotkey_listener.py").write_text("import keyboard\n", encoding="utf-8")
    (api / "other.py").write_text("import keyboard\n", encoding="utf-8")
    keyboard_hits = scan_python_tree(tmp_path, ["keyboard"])
    assert any(
        hit.endswith("other.py: keyboard") or "other.py: keyboard" in hit for hit in keyboard_hits
    )
    assert not any("hotkey_listener.py" in hit for hit in keyboard_hits)
    assert not any(".venv" in hit for hit in keyboard_hits)
