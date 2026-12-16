"""Simulator composition root loads config, policy, logging, and the startup guard."""

from pathlib import Path

import pytest
from tests.support import CONFIG_DIR

from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.shared.enums import ErrorCode, ExecutionMode, Mode, StateMachineMode
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType

pytestmark = pytest.mark.unit


def _boot(
    environment: str, overrides: dict[str, object] | None = None
) -> tuple[object, InMemorySink]:
    sink = InMemorySink()
    boot = bootstrap_simulator(
        environment,
        config_dir=CONFIG_DIR,
        environ={},
        overrides=overrides,
        sinks=[sink],
    )
    return boot, sink


def test_simulator_environments_boot() -> None:
    for environment in ("dev", "test", "sim"):
        boot, sink = _boot(environment)
        assert boot.loaded.config.adapter.type is Mode.SIMULATOR  # type: ignore[attr-defined]
        assert boot.policy.profile.value == "riot_approved"  # type: ignore[attr-defined]
        assert boot.wiring.action_mode is ExecutionMode.EXECUTE  # type: ignore[attr-defined]
        assert boot.wiring.state_machine_mode is StateMachineMode.DRIVE  # type: ignore[attr-defined]
        assert boot.wiring.executor is None  # type: ignore[attr-defined]
        assert boot.wiring.capabilities.can_surrender is True  # type: ignore[attr-defined]
        types = [event.type for event in sink.snapshot()]
        assert types[0] is EventType.CONFIG_LOADED
        assert EventType.SAFETY_CHECK_PASSED in types


def test_non_simulator_branch_is_rejected() -> None:
    with pytest.raises(TftError) as caught:
        _boot("live-advisor", {"safety.riot_policy_acknowledged": True})
    assert caught.value.code is ErrorCode.CFG_INVALID
    with pytest.raises(TftError) as live:
        _boot("live-advisor")
    assert live.value.code is ErrorCode.SAFETY_VIOLATION


def test_default_sinks_write_a_log(tmp_path: Path) -> None:
    relative = bootstrap_simulator(
        "dev",
        config_dir=CONFIG_DIR,
        environ={},
        overrides={"logging.dir": ".tmp/bootstrap-logs", "logging.console": True},
    )
    assert relative.loaded.config.logging.console is True
    boot = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides={"logging.dir": str(tmp_path), "logging.console": False},
    )
    assert (tmp_path / "events.jsonl").is_file()
    assert boot.guard.stop.is_set() is False
