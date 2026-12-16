"""CLI version and config summary."""

from io import StringIO

import pytest
from tests.support import CONFIG_DIR

from tft_automation.cli.main import main
from tft_automation.shared.constants import PACKAGE_VERSION, SCHEMA_VERSION

pytestmark = pytest.mark.unit


def test_version_and_config_summary() -> None:
    out = StringIO()
    err = StringIO()
    assert main(["--version"], stdout=out, stderr=err) == 0
    text = out.getvalue()
    assert f"tft_automation {PACKAGE_VERSION}" in text
    assert f"schema_version={SCHEMA_VERSION}" in text
    again = StringIO()
    assert main([], stdout=again, stderr=err) == 0
    assert PACKAGE_VERSION in again.getvalue()
    summary = StringIO()
    code = main(
        [
            "config",
            "--env",
            "dev",
            "--config-dir",
            str(CONFIG_DIR),
            "--set",
            "session.max_matches_per_session=2",
        ],
        stdout=summary,
        stderr=err,
    )
    assert code == 0
    body = summary.getvalue()
    assert "environment=dev" in body
    assert "adapter=simulator" in body
    assert "policy_profile=riot_approved" in body
    assert "config_hash=" in body


def test_config_errors_go_to_stderr() -> None:
    out = StringIO()
    err = StringIO()
    assert (
        main(["config", "--env", "nope", "--config-dir", str(CONFIG_DIR)], stdout=out, stderr=err)
        == 1
    )
    assert "CFG_INVALID" in err.getvalue()
    bad_set = StringIO()
    assert (
        main(
            ["config", "--env", "dev", "--config-dir", str(CONFIG_DIR), "--set", "nope"],
            stdout=out,
            stderr=bad_set,
        )
        == 1
    )
    assert "CFG_INVALID" in bad_set.getvalue()
