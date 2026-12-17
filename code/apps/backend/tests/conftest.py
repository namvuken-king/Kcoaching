"""Shared paths for unit and safety tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from tests.support import CONFIG_DIR


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """pytest-timeout ``signal`` is unsupported on Windows; keep Linux/CI default."""
    if sys.platform != "win32":
        return
    # pytest-timeout reads both option and ini cache.
    if hasattr(config.option, "timeout_method"):
        config.option.timeout_method = "thread"
    inicache = getattr(config, "_inicache", None)
    if isinstance(inicache, dict):
        inicache["timeout_method"] = "thread"


@pytest.fixture
def config_dir() -> Path:
    return CONFIG_DIR
