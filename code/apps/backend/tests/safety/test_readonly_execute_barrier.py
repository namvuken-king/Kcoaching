"""Readonly branches never reach EXECUTE (replay today; live-shaped wiring for P6).

session_manager and bootstrap import action_controller by design (shared for
simulator EXECUTE and observe SUGGEST_ONLY). import-linter therefore cannot
forbid that edge without breaking the simulator path. Runtime proof below
plus existing contracts that keep adapters.live_advisor / adapters.replay
from importing action_controller.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.fakes.controller import make_controller
from tests.support import CODE_ROOT, CONFIG_DIR, load
from tests.unit.action_controller.conftest import BoomExecutor, game, intent, shop

from tft_automation.bootstrap.replay import bootstrap_replay, build_replay_runtime
from tft_automation.safety_guard.feature_policy import FeaturePolicy
from tft_automation.shared.enums import (
    ActionType,
    AdvisorFeature,
    ErrorCode,
    ExecutionMode,
    Mode,
    StateMachineMode,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.actions import BuyChampionParams

pytestmark = [pytest.mark.unit, pytest.mark.safety]

_DATASET = CODE_ROOT / "datasets" / "replay" / "fixture_mini_frames"


def test_replay_runtime_is_suggest_only_and_never_executes(tmp_path: Path) -> None:
    """Boots real replay runtime; SUGGEST_ONLY controller built by hand with BoomExecutor."""
    boot = bootstrap_replay(
        "test",
        config_dir=CONFIG_DIR,
        overrides={
            "adapter.type": "replay",
            "replay.dataset_dir": str(_DATASET),
        },
    )
    assert boot.wiring.action_mode is ExecutionMode.SUGGEST_ONLY
    assert boot.wiring.executor is None
    assert boot.wiring.state_machine_mode is StateMachineMode.OBSERVE
    assert boot.wiring.adapter_type is Mode.REPLAY

    runtime = build_replay_runtime(boot, results_dir=tmp_path / "results")
    assert runtime.wiring.executor is None
    assert runtime.wiring.action_mode is ExecutionMode.SUGGEST_ONLY
    assert not hasattr(runtime.adapter, "execute")
    assert not hasattr(runtime.adapter, "start_match")

    boom = BoomExecutor()
    with pytest.raises(TftError) as caught:
        make_controller(
            ExecutionMode.SUGGEST_ONLY,
            executor=boom,
            config=boot.loaded.config,
            policy=boot.policy,
        )
    assert caught.value.code is ErrorCode.SAFETY_VIOLATION
    assert boom.calls == 0

    controller = make_controller(
        ExecutionMode.SUGGEST_ONLY,
        executor=None,
        config=boot.loaded.config,
        policy=boot.policy,
    )
    assert controller.mode is ExecutionMode.SUGGEST_ONLY
    state = game(shop=(shop(),), gold=30)
    batch = (
        intent(
            state,
            BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=0),
            seq=0,
        ),
    )
    results = controller.submit(batch, state)
    assert results
    assert {item.status for item in results} <= {"SUGGESTED", "REJECTED", "CANCELLED"}
    assert all(item.status != "EXECUTED" for item in results)
    assert boom.calls == 0


def test_live_shaped_controller_never_executes_even_with_group_c_attempt() -> None:
    """No live bootstrap (P6). load() only; SUGGEST_ONLY controller built by hand."""
    with pytest.raises(TftError) as blocked:
        load(
            "live-advisor",
            overrides={
                "safety.riot_policy_acknowledged": True,
                "advisor.features.augment_hint": True,
            },
        )
    assert blocked.value.code is ErrorCode.SAFETY_VIOLATION
    assert "V-20" in blocked.value.context["rules"]

    loaded = load("live-advisor", overrides={"safety.riot_policy_acknowledged": True})
    policy = FeaturePolicy.from_config(loaded.config)
    boom = BoomExecutor()
    # Observe path forbids an executor (same constructor rule as S-04/S-05).
    with pytest.raises(TftError):
        make_controller(
            ExecutionMode.SUGGEST_ONLY,
            executor=boom,
            config=loaded.config,
            policy=policy,
        )
    assert boom.calls == 0

    controller = make_controller(
        ExecutionMode.SUGGEST_ONLY,
        executor=None,
        config=loaded.config,
        policy=policy,
    )
    assert controller.mode is ExecutionMode.SUGGEST_ONLY
    state = game(shop=(shop(),), gold=30)
    results = controller.submit(
        (
            intent(
                state,
                BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=0),
                seq=1,
            ),
        ),
        state,
    )
    assert all(item.status != "EXECUTED" for item in results)
    assert boom.calls == 0
    assert AdvisorFeature.AUGMENT_HINT not in policy.enabled()


def test_bootstrap_simulator_rejects_live_and_replay_envs() -> None:
    from tft_automation.bootstrap.simulator import bootstrap_simulator

    with pytest.raises(TftError) as live:
        bootstrap_simulator(
            "live-advisor",
            config_dir=CONFIG_DIR,
            environ={},
            overrides={"safety.riot_policy_acknowledged": True},
        )
    assert live.value.code is ErrorCode.CFG_INVALID
    with pytest.raises(TftError) as replay:
        bootstrap_simulator(
            "test",
            config_dir=CONFIG_DIR,
            environ={},
            overrides={"adapter.type": "replay"},
        )
    assert replay.value.code is ErrorCode.CFG_INVALID
