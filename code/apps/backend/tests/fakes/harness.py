"""Build a SessionManager around the fake adapter without starting the simulator."""

from pathlib import Path

from tests.fakes.adapter import FakeExecutableAdapter
from tests.fakes.controller import make_controller
from tests.support import CONFIG_DIR
from tft_automation.action_controller.controller import ActionController
from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.simulator import SimulatorBoot, bootstrap_simulator
from tft_automation.reporting.repository import ResultRepository
from tft_automation.session_manager.manager import SessionManager
from tft_automation.session_manager.pipeline import DecisionPipeline
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import ExecutionMode, StateMachineMode
from tft_automation.shared.models.session import SessionRecord

SHORT: dict[str, object] = {
    "session.inter_match_delay_ms": 0,
    "simulator.tick_rate_hz": 1,
    "simulator.clock_mode": "accelerated",
    "simulator.speed_multiplier": 100,
    "simulator.queue_ticks": 1,
    "simulator.load_ticks": 1,
    "simulator.planning_seconds": 1,
    "simulator.combat_seconds": 1,
    "simulator.carousel_seconds": 1,
    "simulator.augment_select_seconds": 1,
    "simulator.action_latency_ticks": 0,
    "recovery.backoff_ms": 0,
    "monitoring.stale_state_seconds": 30,
    "timeouts.queue_seconds": 30,
    "timeouts.load_seconds": 60,
    "logging.console": False,
}


def boot(
    overrides: dict[str, object] | None = None,
    *,
    environment: str = "test",
) -> tuple[SimulatorBoot, InMemorySink]:
    merged = dict(SHORT)
    if overrides:
        merged.update(overrides)
    sink = InMemorySink()
    loaded = bootstrap_simulator(
        environment,
        config_dir=CONFIG_DIR,
        environ={},
        overrides=merged,
        sinks=[sink],
    )
    return loaded, sink


def manager_for(
    tmp_path: Path,
    *,
    overrides: dict[str, object] | None = None,
    source: FakeExecutableAdapter | None = None,
    mode: StateMachineMode = StateMachineMode.DRIVE,
    pipeline: DecisionPipeline | None = None,
    controller: ActionController | None = None,
    max_steps: int = 5_000,
    environment: str = "test",
) -> tuple[SessionManager, FakeExecutableAdapter, InMemorySink]:
    ready, sink = boot(overrides, environment=environment)
    fake = source or FakeExecutableAdapter()
    repository = ResultRepository(
        tmp_path / "results",
        write_retries=ready.loaded.config.storage.write_retries,
    )
    chosen = (
        controller
        if controller is not None
        else make_controller(
            ExecutionMode.EXECUTE,
            executor=fake,
            config=ready.loaded.config,
            guard=ready.guard,
            policy=ready.policy,
            log=ready.logger,
        )
    )
    manager = SessionManager(
        config=ready.loaded.config,
        config_hash=ready.loaded.config_hash,
        guard=ready.guard,
        logger=ready.logger,
        source=fake,
        repository=repository,
        pipeline=pipeline if pipeline is not None else DecisionPipeline(),
        controller=chosen,
        mode=mode,
        enabled_features=ready.policy.enabled(),
        max_steps=max_steps,
    )
    return manager, fake, sink


def run_session(
    manager: SessionManager,
    *,
    seeds: tuple[int, ...] | None = None,
) -> SessionRecord:
    return manager.start(StartSessionRequest(seeds=seeds))


def event_types(sink: InMemorySink) -> list[str]:
    return [event.type.value for event in sink.snapshot()]
