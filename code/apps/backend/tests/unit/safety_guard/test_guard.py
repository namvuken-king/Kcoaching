"""Stop signal, run limit, gate, and startup guards G-01, G-02, G-09, G-10, G-11, G-13."""

import threading
from dataclasses import dataclass, replace
from datetime import UTC, datetime

import pytest
from tests.support import load, wiring_for

from tft_automation.app_logging.logger import EventLogger
from tft_automation.app_logging.options import LoggerOptions
from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.safety_guard.guard import SafetyGuard
from tft_automation.safety_guard.stop_signal import StopSignal
from tft_automation.shared.contracts.wiring import Wiring
from tft_automation.shared.enums import (
    EnvironmentName,
    ErrorCode,
    ExecutionMode,
    Level,
    Mode,
    PolicyProfile,
    RunLimitStatus,
    SourceModule,
    StopSource,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.actions import ActionIntent

pytestmark = pytest.mark.unit


class _Broken(StopSignal):
    def self_check(self) -> bool:
        return False


@dataclass
class _Clock:
    now: datetime

    def __call__(self) -> datetime:
        return self.now


def _intent() -> ActionIntent:
    return ActionIntent(
        intent_id="i",
        params={"type": "NOOP", "reason_code": "FIELD_WEAK"},
        source_module=SourceModule.ITEM_MANAGEMENT,
        priority=0,
        created_tick=0,
        expires_tick=1,
        based_on_state_hash="abc",
        reason_code="FIELD_WEAK",
    )


def _guard(config: object, stop: StopSignal | None = None) -> tuple[SafetyGuard, InMemorySink]:
    memory = InMemorySink()
    logger = EventLogger(
        [memory],
        LoggerOptions(Level.DEBUG, frozenset(), frozenset(), 10, 3),
        module="safety",
        console=memory,
        clock=_Clock(datetime(2026, 1, 1, tzinfo=UTC)),
    )
    return SafetyGuard(config, logger=logger, clock=logger._clock, stop=stop), memory  # type: ignore[arg-type]


def test_stop_signal_is_idempotent() -> None:
    signal = StopSignal()
    assert signal.self_check() is True
    assert signal.wait(0) is False
    signal.set()
    signal.set()
    assert signal.is_set() is True
    assert signal.wait(0) is True
    assert signal.self_check() is True


def test_request_stop_keeps_the_first_reason() -> None:
    config = load("dev").config
    guard, memory = _guard(config)
    guard.request_stop(StopSource.API, "first")
    guard.request_stop(StopSource.HOTKEY, "second")
    request = guard.stop_request()
    assert request is not None
    assert request.reason == "first"
    assert request.source is StopSource.API
    stops = [event for event in memory.snapshot() if event.type is EventType.STOP_REQUESTED]
    assert len(stops) == 1
    assert guard.config.environment.value == "dev"
    assert guard.gate().permit(_intent(), ExecutionMode.EXECUTE) is False
    assert guard.gate().is_stopped() is True


def test_request_stop_from_many_threads() -> None:
    guard, _memory = _guard(load("dev").config)
    barrier = threading.Barrier(8)

    def _hit(index: int) -> None:
        barrier.wait()
        guard.request_stop(StopSource.INTERNAL, f"reason-{index}")

    threads = [threading.Thread(target=_hit, args=(index,)) for index in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert guard.stop.is_set() is True
    assert guard.stop_request() is not None


def test_run_limit() -> None:
    dev = SafetyGuard(load("dev").config)
    assert dev.check_run_limit(0) is RunLimitStatus.OK
    assert dev.check_run_limit(2) is RunLimitStatus.OK
    assert dev.check_run_limit(3) is RunLimitStatus.LIMIT_REACHED
    with pytest.raises(TftError) as caught:
        dev.check_run_limit(-1)
    assert caught.value.code is ErrorCode.CFG_INVALID
    live = SafetyGuard(
        load("live-advisor", overrides={"safety.riot_policy_acknowledged": True}).config
    )
    assert live.check_run_limit(10_000) is RunLimitStatus.OK


def test_startup_guards() -> None:
    dev = load("dev").config
    guard, memory = _guard(dev)
    guard.assert_startup(dev, wiring_for(dev))
    assert any(event.type is EventType.SAFETY_CHECK_PASSED for event in memory.snapshot())

    sim = load("sim").config
    live_env = sim.model_copy(update={"environment": EnvironmentName.LIVE_ADVISOR})
    _expect("G-01", live_env, wiring_for(sim))
    mismatched = replace(wiring_for(dev), adapter_type=Mode.REPLAY)
    _expect("G-01", dev, mismatched)

    live = load("live-advisor", overrides={"safety.riot_policy_acknowledged": True}).config
    readonly = live.model_copy(
        update={"safety": live.safety.model_copy(update={"live_read_only": False})}
    )
    _expect("G-02", readonly, wiring_for(live))

    fault = dev.model_copy(
        update={
            "simulator": dev.simulator.model_copy(
                update={
                    "fault_injection": dev.simulator.fault_injection.model_copy(
                        update={"enabled": True}
                    )
                }
            )
        }
    )
    _expect("G-09", fault, wiring_for(dev))

    no_hotkey = sim.model_copy(
        update={"safety": sim.safety.model_copy(update={"emergency_stop_hotkey": None})}
    )
    _expect("G-10", no_hotkey, wiring_for(sim))
    broken, _memory = _guard(dev, stop=_Broken())
    with pytest.raises(TftError) as caught:
        broken.assert_startup(dev, wiring_for(dev))
    assert "G-10" in caught.value.context["rules"]

    remote = dev.model_copy(update={"api": dev.api.model_copy(update={"host": "8.8.8.8"})})
    _expect("G-11", remote, wiring_for(dev))

    # V-20 (17/12/2026): group C on sim/dev is allowed with riot_approved + ref + ack.
    hinted = dev.model_copy(
        update={
            "advisor": dev.advisor.model_copy(
                update={"features": dev.advisor.features.model_copy(update={"augment_hint": True})}
            )
        }
    )
    SafetyGuard(hinted).assert_startup(hinted, wiring_for(hinted))
    # Missing approval on simulator + C → G-13 (V-20). Use approved wiring so
    # FeaturePolicy.from_config is not asked to resolve an illegal snapshot.
    unapproved = dev.model_copy(
        update={
            "policy": dev.policy.model_copy(
                update={"profile": PolicyProfile.STUDY_ONLY, "riot_approval_ref": None}
            ),
            "safety": dev.safety.model_copy(update={"riot_policy_acknowledged": False}),
        }
    )
    _expect("G-13", unapproved, wiring_for(dev))
    empty = replace(wiring_for(dev), enabled_features=())
    _expect("G-13", dev, empty)

    # D-5: live + riot_approved + ref + ack + group C still fails G-13 (V-20).
    live_c = live.model_copy(
        update={
            "policy": live.policy.model_copy(
                update={"profile": PolicyProfile.RIOT_APPROVED, "riot_approval_ref": "REF-TEST"}
            ),
            "advisor": live.advisor.model_copy(
                update={"features": live.advisor.features.model_copy(update={"augment_hint": True})}
            ),
        }
    )
    _expect("G-13", live_c, wiring_for(live))

    unacked = live.model_copy(
        update={"safety": live.safety.model_copy(update={"riot_policy_acknowledged": False})}
    )
    quiet = SafetyGuard(unacked)
    quiet.assert_startup(unacked, wiring_for(live))
    silent = SafetyGuard(dev)
    silent.assert_startup(dev, wiring_for(dev))


def _expect(guard_id: str, config: object, wiring: Wiring) -> None:
    guard, memory = _guard(config)
    with pytest.raises(TftError) as caught:
        guard.assert_startup(config, wiring)  # type: ignore[arg-type]
    assert guard_id in caught.value.context["rules"]
    assert caught.value.code is ErrorCode.SAFETY_VIOLATION
    assert any(event.type is EventType.SAFETY_VIOLATION for event in memory.snapshot())
    assert any(event.level is Level.ERROR for event in memory.snapshot())
