"""EXECUTE wiring only accepts the simulator adapter. Live never sends input."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.fakes.controller import make_controller
from tests.support import CODE_ROOT, CONFIG_DIR
from tests.unit.action_controller.conftest import SimExecutor

from tft_automation.action_controller.controller import ActionController
from tft_automation.adapters.replay import ReplayAdapter
from tft_automation.advisor_output import NullAdvisorOutput
from tft_automation.bootstrap.replay import bootstrap_replay, build_replay_runtime
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.data_catalog.loader import load_catalog
from tft_automation.safety_guard.feature_policy import FeaturePolicy
from tft_automation.safety_guard.gate import SafetyGate
from tft_automation.safety_guard.stop_signal import StopSignal
from tft_automation.shared.enums import ErrorCode, ExecutionMode, Mode, PolicyProfile
from tft_automation.shared.errors import TftError

pytestmark = [pytest.mark.unit, pytest.mark.safety]

_DATASET = CODE_ROOT / "datasets" / "replay" / "fixture_mini_frames"


def test_action_controller_execute_rejects_replay_adapter(tmp_path: Path) -> None:
    loaded_boot = bootstrap_replay(
        "test",
        config_dir=CONFIG_DIR,
        overrides={
            "adapter.type": "replay",
            "replay.dataset_dir": str(_DATASET),
            "logging.dir": str(tmp_path / "logs"),
            "logging.console": False,
        },
        sinks=[],
    )
    catalog = load_catalog(loaded_boot.loaded.config.data_catalog, loaded_boot.loaded.code_root)
    replay = ReplayAdapter(
        loaded_boot.loaded.config,
        loaded_boot.loaded.code_root,
        catalog=catalog,
        sleeper=None,
    )
    assert replay.adapter_type is Mode.REPLAY
    with pytest.raises(TftError) as caught:
        ActionController(
            mode=ExecutionMode.EXECUTE,
            executor=replay,  # type: ignore[arg-type]
            output=NullAdvisorOutput(),
            gate=SafetyGate(StopSignal()),
            features=FeaturePolicy(PolicyProfile.STUDY_ONLY, frozenset()),
            cfg=loaded_boot.loaded.config.action,
        )
    assert caught.value.code is ErrorCode.SAFETY_VIOLATION
    assert "simulator" in str(caught.value).lower()


def test_build_simulator_runtime_rejects_replay_source(tmp_path: Path) -> None:
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides={"logging.dir": str(tmp_path / "logs"), "logging.console": False},
        sinks=[],
    )
    replay_boot = bootstrap_replay(
        "test",
        config_dir=CONFIG_DIR,
        overrides={
            "adapter.type": "replay",
            "replay.dataset_dir": str(_DATASET),
            "logging.dir": str(tmp_path / "logs-replay"),
            "logging.console": False,
        },
        sinks=[],
    )
    catalog = load_catalog(replay_boot.loaded.config.data_catalog, replay_boot.loaded.code_root)
    replay = ReplayAdapter(
        replay_boot.loaded.config,
        replay_boot.loaded.code_root,
        catalog=catalog,
        sleeper=None,
    )
    with pytest.raises(TftError) as caught:
        build_simulator_runtime(
            ready,
            results_dir=tmp_path / "results",
            source=replay,
            sleeper=None,
        )
    assert caught.value.code is ErrorCode.SAFETY_VIOLATION


def test_build_replay_runtime_rejects_execute_controller(tmp_path: Path) -> None:
    boot = bootstrap_replay(
        "test",
        config_dir=CONFIG_DIR,
        overrides={
            "adapter.type": "replay",
            "replay.dataset_dir": str(_DATASET),
            "logging.dir": str(tmp_path / "logs"),
            "logging.console": False,
        },
        sinks=[],
    )
    execute_ctl = make_controller(
        ExecutionMode.EXECUTE,
        executor=SimExecutor(),  # type: ignore[arg-type]
        config=boot.loaded.config,
        policy=boot.policy,
    )
    assert execute_ctl.mode is ExecutionMode.EXECUTE
    with pytest.raises(TftError) as caught:
        build_replay_runtime(
            boot,
            results_dir=tmp_path / "results",
            controller=execute_ctl,
        )
    assert caught.value.code is ErrorCode.SAFETY_VIOLATION
    assert "live never sends input" in str(caught.value).lower()
