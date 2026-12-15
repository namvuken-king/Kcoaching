"""The scripted demo finishes one match on fixture_mini."""

from io import StringIO

import pytest
from tests.support import CONFIG_DIR

from tft_automation.cli.demo_sim_match import main
from tft_automation.shared.enums import MatchEndReason

pytestmark = pytest.mark.unit


def test_demo_sim_match_surrenders() -> None:
    out = StringIO()
    err = StringIO()
    code = main(
        [
            "--env",
            "test",
            "--config-dir",
            str(CONFIG_DIR),
            "--seed",
            "5",
            "--set",
            "simulator.planning_seconds=1",
            "--set",
            "simulator.combat_seconds=1",
            "--set",
            "simulator.carousel_seconds=1",
            "--set",
            "simulator.augment_select_seconds=1",
            "--set",
            "simulator.queue_ticks=1",
            "--set",
            "simulator.load_ticks=1",
            "--set",
            "simulator.action_latency_ticks=0",
            "--set",
            "simulator.fault_injection.enabled=false",
        ],
        stdout=out,
        stderr=err,
    )
    text = out.getvalue()
    assert code == 0, err.getvalue()
    assert f"match_end_reason={MatchEndReason.SURRENDERED.value}" in text
    assert "placement=" in text
    assert "BUY_CHAMPION" in text
