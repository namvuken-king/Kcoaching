"""S-04 constructor guard; S-05 property and I-04 replay never call execute."""

from __future__ import annotations

import random
from pathlib import Path
from types import MethodType

import pytest
from tests.support import CODE_ROOT, CONFIG_DIR
from tests.unit.action_controller.conftest import (
    BoomExecutor,
    controller,
    game,
    intent,
    policy,
    shop,
)

from tft_automation.advisor_output import RecordingAdvisorOutput
from tft_automation.bootstrap.replay import bootstrap_replay, build_replay_runtime
from tft_automation.shared.enums import (
    ActionType,
    AdvisorFeature,
    ErrorCode,
    ExecutionMode,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.actions import (
    BuyChampionParams,
    BuyXpParams,
    NoopParams,
    RerollShopParams,
    SellChampionParams,
    SurrenderParams,
)

pytestmark = [pytest.mark.unit, pytest.mark.safety]

_DATASET = CODE_ROOT / "datasets" / "replay" / "fixture_mini_frames"


def test_s04_constructor_rejects_a_mismatched_executor() -> None:
    boom = BoomExecutor()
    with pytest.raises(TftError) as missing:
        controller(ExecutionMode.EXECUTE, executor=None)
    assert missing.value.code is ErrorCode.SAFETY_VIOLATION
    with pytest.raises(TftError) as extra:
        controller(ExecutionMode.SUGGEST_ONLY, executor=boom)
    assert extra.value.code is ErrorCode.SAFETY_VIOLATION
    assert boom.calls == 0


@pytest.mark.integration
def test_s05_suggest_only_property_never_calls_execute() -> None:
    """S-05: 1000 random intents; fail-on-call executor is reachable but never invoked."""
    boom = BoomExecutor()
    with pytest.raises(TftError):
        controller(ExecutionMode.SUGGEST_ONLY, executor=boom)
    output = RecordingAdvisorOutput()
    ctl = controller(
        ExecutionMode.SUGGEST_ONLY,
        executor=None,
        features=policy(*AdvisorFeature),
        output=output,
    )
    # Wire the spy after construction so a mistaken EXECUTE path would trip it.
    ctl._executor = boom  # type: ignore[attr-defined]
    rng = random.Random(5)
    state = game(shop=(shop(),), gold=30, hp=40)
    kinds = (
        BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=0),
        SellChampionParams(type=ActionType.SELL_CHAMPION, unit_id="u1"),
        BuyXpParams(type=ActionType.BUY_XP),
        RerollShopParams(type=ActionType.REROLL_SHOP),
        SurrenderParams(type=ActionType.SURRENDER, reason="scenario_milestone"),
        NoopParams(type=ActionType.NOOP, reason_code="FIELD_WEAK"),
    )
    built = []
    for index in range(1000):
        params = kinds[rng.randrange(len(kinds))]
        stale = "dead" if rng.random() < 0.2 else None
        scores = {"gold_cost": 4.0} if isinstance(params, BuyXpParams | RerollShopParams) else None
        built.append(intent(state, params, seq=index, state_hash=stale, scores=scores))
    for offset in range(0, len(built), 8):
        batch = tuple(built[offset : offset + 8])
        results = ctl.submit(batch, state)
        assert results
        assert {item.status for item in results} <= {"SUGGESTED", "REJECTED", "CANCELLED"}
        assert all(item.status != "EXECUTED" for item in results)
    assert boom.calls == 0
    assert ctl.routed
    for item in output.published:
        if item.kind == "ACTION":
            assert item.message_key.startswith("suggest.")
    assert all(item.message_key != "suggest.surrender" for item in output.published)
    notices = [item for item in output.published if item.kind == "NOTICE"]
    assert notices
    assert {item.message_key for item in notices} == {"notice.scenario_milestone"}


@pytest.mark.integration
def test_i04_replay_runtime_suggests_without_calling_execute(tmp_path: Path) -> None:
    """I-04: real build_replay_runtime; suggestions publish; adapter.execute never runs."""
    boom = BoomExecutor()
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
    runtime = build_replay_runtime(boot, results_dir=tmp_path / "results")
    assert runtime.wiring.action_mode is ExecutionMode.SUGGEST_ONLY
    assert runtime.wiring.executor is None
    assert not hasattr(runtime.adapter, "execute")

    def _boom_execute(self: object, incoming: object) -> None:
        del self
        boom.calls += 1
        raise AssertionError(getattr(incoming, "intent_id", incoming))

    runtime.adapter.execute = MethodType(_boom_execute, runtime.adapter)  # type: ignore[method-assign]
    assert hasattr(runtime.adapter, "execute")

    loop_controller = runtime.manager._loop._controller  # type: ignore[attr-defined]
    assert loop_controller.mode is ExecutionMode.SUGGEST_ONLY
    assert loop_controller._executor is None  # type: ignore[attr-defined]
    # Reachable spy: if the observe path ever routed to execute, this would fire.
    loop_controller._executor = boom  # type: ignore[attr-defined]

    state = game(shop=(shop(),), gold=30, source=boot.wiring.adapter_type)
    batch = (
        intent(
            state,
            BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=0),
            seq=0,
        ),
        intent(
            state,
            SurrenderParams(type=ActionType.SURRENDER, reason="scenario_milestone"),
            seq=1,
            priority=100,
        ),
    )
    output = RecordingAdvisorOutput()
    ctl = controller(
        ExecutionMode.SUGGEST_ONLY,
        executor=None,
        features=boot.policy,
        output=output,
        cfg=boot.loaded.config.action,
    )
    ctl._executor = boom  # type: ignore[attr-defined]
    results = ctl.submit(batch, state)
    assert results
    assert {item.status for item in results} <= {"SUGGESTED", "REJECTED", "CANCELLED"}
    assert all(item.status != "EXECUTED" for item in results)
    assert boom.calls == 0
    assert output.published
    # Runtime controller on the same wiring also stays SUGGEST_ONLY.
    runtime_results = loop_controller.submit(batch, state)
    assert all(item.status != "EXECUTED" for item in runtime_results)
    assert boom.calls == 0
    # Prove the adapter spy is live: a direct call would trip it.
    with pytest.raises(AssertionError):
        runtime.adapter.execute(batch[0])  # type: ignore[misc]
    assert boom.calls == 1
