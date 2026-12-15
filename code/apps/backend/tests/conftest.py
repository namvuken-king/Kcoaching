"""Shared paths for unit and safety tests."""

from pathlib import Path

import pytest

from tests.support import CONFIG_DIR


@pytest.fixture
def config_dir() -> Path:
    return CONFIG_DIR
