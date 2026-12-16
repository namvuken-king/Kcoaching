"""Wire a simulator SessionManager. bootstrap_simulator itself stays guard-only."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import cast

from tft_automation.action_controller.controller import ActionController
from tft_automation.advisor_output import NullAdvisorOutput
from tft_automation.bootstrap.simulator import SimulatorBoot
from tft_automation.data_catalog.loader import load_catalog
from tft_automation.gameplay_scenario import ScenarioEngine
from tft_automation.reporting.repository import ResultRepository
from tft_automation.session_manager.manager import SessionManager
from tft_automation.session_manager.pipeline import DecisionPipeline
from tft_automation.shared.contracts.protocols import ExecutableAdapter, GameSource
from tft_automation.shared.contracts.wiring import Wiring
from tft_automation.shared.enums import (
    AdvisorFeature,
    ErrorClass,
    ErrorCode,
    ExecutionMode,
    Level,
    Mode,
    StateMachineMode,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.event_types import EventType


class SimulatorRuntime:
    """A booted simulator branch plus a session manager that can start."""

    def __init__(
        self,
        boot: SimulatorBoot,
        manager: SessionManager,
        repository: ResultRepository,
        wiring: Wiring,
    ) -> None:
        self.boot = boot
        self.manager = manager
        self.repository = repository
        self.wiring = wiring


def build_simulator_runtime(
    boot: SimulatorBoot,
    *,
    results_dir: Path | None = None,
    source: GameSource | None = None,
    pipeline: DecisionPipeline | None = None,
    controller: ActionController | None = None,
    sleeper: Callable[[float], None] | None = None,
) -> SimulatorRuntime:
    """Load the catalog, attach the executor, and build a SessionManager.

    ``bootstrap_simulator`` still leaves ``wiring.executor`` empty. This function
    re-runs the startup guard with the executor set.
    """
    loaded = boot.loaded
    adapter = source if source is not None else _simulator(boot, sleeper)
    _require_simulator_source(adapter, boot)
    root = (
        results_dir
        if results_dir is not None
        else _resolve(loaded.code_root, loaded.config.reporting.results_dir)
    )
    repository = ResultRepository(root, write_retries=loaded.config.storage.write_retries)
    features = boot.policy.enabled()
    chosen_pipeline = pipeline if pipeline is not None else _decision_pipeline(boot, features)
    mode = boot.wiring.state_machine_mode
    executor = cast(ExecutableAdapter, adapter) if mode is StateMachineMode.DRIVE else None
    chosen_controller = controller
    if chosen_controller is None:
        chosen_controller = _action_controller(boot, executor)
    elif chosen_controller.mode is ExecutionMode.EXECUTE:
        _require_simulator_executor(chosen_controller, boot)
    wiring = replace(boot.wiring, executor=executor)
    boot.guard.assert_startup(loaded.config, wiring)
    manager = SessionManager(
        config=loaded.config,
        config_hash=loaded.config_hash,
        guard=boot.guard,
        logger=boot.logger,
        source=adapter,
        repository=repository,
        pipeline=chosen_pipeline,
        controller=chosen_controller,
        mode=mode,
        enabled_features=features,
    )
    return SimulatorRuntime(boot, manager, repository, wiring)


def open_api(runtime: SimulatorRuntime) -> object:
    """Return the FastAPI app for this runtime. Import is local so tests can skip it."""
    from tft_automation.api.app import create_app

    return create_app(
        runtime.manager,
        config=runtime.boot.loaded.config,
        guard=runtime.boot.guard,
    )


def _action_controller(
    boot: SimulatorBoot,
    executor: ExecutableAdapter | None,
) -> ActionController:
    """EXECUTE always runs. The feature gate applies only in SUGGEST_ONLY."""
    loaded = boot.loaded
    mode = ExecutionMode.EXECUTE if executor is not None else ExecutionMode.SUGGEST_ONLY
    return ActionController(
        mode=mode,
        executor=executor,
        output=NullAdvisorOutput(),
        gate=boot.guard.gate(),
        features=boot.policy,
        cfg=loaded.config.action,
        log=boot.logger,
        suggestion_ttl_ms=loaded.config.advisor.suggestion_ttl_ms,
    )


def _decision_pipeline(
    boot: SimulatorBoot,
    features: tuple[AdvisorFeature, ...],
) -> DecisionPipeline:
    """Load the catalog and scenario. Realtime flags stay at their config values."""
    loaded = boot.loaded
    catalog = load_catalog(loaded.config.data_catalog, loaded.code_root)
    engine = ScenarioEngine(catalog)
    path = _resolve(loaded.code_root, loaded.config.scenario.path)
    scenario = engine.load(
        path,
        strict=loaded.config.scenario.strict_catalog_refs,
        tft_set=catalog.tft_set,
    )
    return DecisionPipeline(
        features,
        catalog=catalog,
        scenario=scenario,
        surrender_at=loaded.config.scenario.surrender_at_stage,
        capabilities=boot.wiring.capabilities,
        intent_ttl=loaded.config.action.intent_ttl_ticks,
        engine=engine,
    )


def _simulator(boot: SimulatorBoot, sleeper: Callable[[float], None] | None) -> GameSource:
    from tft_automation.simulator.adapter import SimulatorAdapter

    return SimulatorAdapter(
        boot.loaded.config,
        load_catalog(boot.loaded.config.data_catalog, boot.loaded.code_root),
        logger=boot.logger,
        sleeper=sleeper,
    )


def _require_simulator_source(source: GameSource, boot: SimulatorBoot) -> None:
    adapter_type = getattr(source, "adapter_type", None)
    if adapter_type is not Mode.SIMULATOR or not hasattr(source, "execute"):
        boot.logger.emit(
            EventType.SAFETY_VIOLATION,
            {
                "guard": "execute_simulator_only",
                "adapter_type": None if adapter_type is None else str(adapter_type),
            },
            level=Level.ERROR,
        )
        raise TftError(
            ErrorCode.SAFETY_VIOLATION,
            ErrorClass.FATAL,
            {
                "guard": "execute_simulator_only",
                "adapter_type": None if adapter_type is None else str(adapter_type),
            },
            message="build_simulator_runtime only accepts a simulator source",
        )


def _require_simulator_executor(controller: ActionController, boot: SimulatorBoot) -> None:
    executor = getattr(controller, "_executor", None)
    adapter_type = None if executor is None else getattr(executor, "adapter_type", None)
    if adapter_type is not Mode.SIMULATOR:
        boot.logger.emit(
            EventType.SAFETY_VIOLATION,
            {
                "guard": "execute_simulator_only",
                "adapter_type": None if adapter_type is None else str(adapter_type),
            },
            level=Level.ERROR,
        )
        raise TftError(
            ErrorCode.SAFETY_VIOLATION,
            ErrorClass.FATAL,
            {
                "guard": "execute_simulator_only",
                "adapter_type": None if adapter_type is None else str(adapter_type),
            },
            message="EXECUTE controller requires a simulator executor",
        )


def _resolve(root: Path, configured: str) -> Path:
    path = Path(configured)
    if path.is_absolute():
        return path
    return root / path
