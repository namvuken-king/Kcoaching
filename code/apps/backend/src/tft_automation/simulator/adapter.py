"""SimulatorAdapter: the only ExecutableAdapter. Live and replay do not implement it."""

from collections.abc import Callable

from tft_automation.app_logging.logger import EventLogger
from tft_automation.config.schema_app import AppConfig
from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.shared.contracts.observation import StateObservation
from tft_automation.shared.contracts.wiring import AdapterContext, MatchHandle
from tft_automation.shared.enums import ErrorCode, Mode
from tft_automation.shared.errors import TftError, error_class_for
from tft_automation.shared.models.actions import (
    ActionEffect,
    ActionIntent,
    ActionResult,
    BuyChampionParams,
    BuyXpParams,
    EquipItemParams,
    NoopParams,
    PickCarouselParams,
    PickItemChoiceParams,
    PlaceUnitParams,
    RerollShopParams,
    SelectAugmentParams,
    SellChampionParams,
    SurrenderParams,
)
from tft_automation.shared.models.results import MatchResult
from tft_automation.simulator.context import SignalQueue
from tft_automation.simulator.engine import MatchEngine, open_engine
from tft_automation.simulator.faults import fault_profile
from tft_automation.simulator.logutil import LoggerSimLog, NullSimLog, SimLog
from tft_automation.simulator.outcome import Attempt
from tft_automation.simulator.rules.flow import noop, pick_carousel, pick_item, select_augment
from tft_automation.simulator.rules.items import equip_item
from tft_automation.simulator.rules.match_end import surrender
from tft_automation.simulator.rules.shop import buy_champion, buy_xp, reroll_shop
from tft_automation.simulator.rules.units import place_unit, sell_unit


class _Lifecycle:
    def __init__(self, signals: SignalQueue) -> None:
        self._signals = signals

    def poll(self) -> tuple[str, ...]:
        return self._signals.poll()


class SimulatorAdapter:
    """Drive one match. ``observe`` returns a state reading; it does not touch a real game."""

    adapter_type = Mode.SIMULATOR

    def __init__(
        self,
        config: AppConfig,
        catalog: LocalCatalog,
        *,
        logger: EventLogger | None = None,
        sleeper: Callable[[float], None] | None = None,
    ) -> None:
        self._config = config
        self._catalog = catalog
        self._log: SimLog = NullSimLog() if logger is None else LoggerSimLog(logger)
        self._sleeper = sleeper
        self._fault = fault_profile(
            environment=config.environment,
            enabled=config.simulator.fault_injection.enabled,
            profile=config.simulator.fault_injection.profile,
        )
        self._latency = config.simulator.action_latency_ticks
        self._session_id: str | None = None
        self._config_hash: str | None = None
        self._index = 0
        self._engine: MatchEngine | None = None
        self._signals = SignalQueue()
        self._rejected = 0

    def open(self, ctx: AdapterContext) -> None:
        self._session_id = ctx.session_id
        self._config_hash = ctx.config_hash

    def close(self) -> None:
        self._engine = None

    def start_match(self, seed: int) -> MatchHandle:
        if self._session_id is None:
            raise _unavailable("adapter is not open")
        self._index += 1
        match_id = f"{self._session_id}_m{self._index:02d}"
        self._signals = SignalQueue()
        self._rejected = 0
        self._engine = open_engine(
            self._config,
            self._catalog,
            session_id=self._session_id,
            match_id=match_id,
            index=self._index,
            seed=seed,
            log=self._log,
            sleeper=self._sleeper,
            fault=self._fault,
            signals=self._signals,
        )
        return MatchHandle(match_id=match_id, seed=seed)

    def observe(self, plan: object | None = None) -> StateObservation:
        del plan
        engine = self._require()
        state = engine.game_state(weak=self._fault == "weak_fields")
        return StateObservation(kind="state", state=state)

    def match_lifecycle(self) -> _Lifecycle:
        return _Lifecycle(self._signals)

    def tick(self, count: int = 1) -> None:
        self._require().tick(count)

    def match_result(self) -> MatchResult | None:
        engine = self._require()
        result = engine.result()
        if result is None:
            return None
        return result.model_copy(update={"rejected_intents": self._rejected})

    def execute(self, intent: ActionIntent) -> ActionResult:
        if self._fault == "reject_actions":
            self._rejected += 1
            return _result(intent, ok=False, detail="fault_injection:reject_actions", tick=None)
        if self._engine is None:
            self._rejected += 1
            return _result(
                intent,
                ok=False,
                detail="match has not started",
                tick=None,
                code=ErrorCode.ADAPTER_UNAVAILABLE,
            )
        current = self._engine.game_state(weak=self._fault == "weak_fields")
        if intent.expires_tick < current.tick or intent.based_on_state_hash != current.state_hash:
            self._rejected += 1
            return _result(
                intent,
                ok=False,
                detail="intent is stale",
                tick=current.tick,
                code=ErrorCode.INTENT_REJECTED_STALE,
            )
        if self._latency:
            self._engine.tick(self._latency)
            if self._engine.state.ended:
                self._rejected += 1
                return _result(
                    intent,
                    ok=False,
                    detail="match ended during latency",
                    tick=self._engine.state.tick,
                )
            refreshed = self._engine.game_state(weak=self._fault == "weak_fields")
            if refreshed.state_hash != current.state_hash:
                self._rejected += 1
                return _result(
                    intent,
                    ok=False,
                    detail="state changed during latency",
                    tick=refreshed.tick,
                    code=ErrorCode.INTENT_REJECTED_STALE,
                )
        attempt = _dispatch(self._engine, intent)
        self._engine.check()
        if not attempt.ok:
            self._rejected += 1
            return _result(
                intent,
                ok=False,
                detail=attempt.detail,
                tick=self._engine.state.tick,
                code=attempt.error_code,
            )
        after = self._engine.game_state(weak=self._fault == "weak_fields")
        return ActionResult(
            intent_id=intent.intent_id,
            status="EXECUTED",
            executed_tick=self._engine.state.tick,
            effect=ActionEffect(gold_delta=attempt.gold_delta, state_hash_after=after.state_hash),
        )

    def _require(self) -> MatchEngine:
        if self._engine is None:
            raise _unavailable("match has not started")
        return self._engine


def _dispatch(engine: MatchEngine, intent: ActionIntent) -> Attempt:
    state = engine.state
    ctx = engine.context
    params = intent.params
    if isinstance(params, BuyChampionParams):
        return buy_champion(state, ctx, params.shop_slot)
    if isinstance(params, SellChampionParams):
        return sell_unit(state, ctx, params.unit_id)
    if isinstance(params, PlaceUnitParams):
        return place_unit(state, ctx, params.unit_id, params.to)
    if isinstance(params, RerollShopParams):
        return reroll_shop(state, ctx)
    if isinstance(params, BuyXpParams):
        return buy_xp(state, ctx)
    if isinstance(params, EquipItemParams):
        return equip_item(state, ctx, params.item_instance_id, params.unit_id)
    if isinstance(params, SelectAugmentParams):
        return select_augment(state, ctx, params.index)
    if isinstance(params, PickCarouselParams):
        return pick_carousel(state, ctx, params.option_index)
    if isinstance(params, PickItemChoiceParams):
        return pick_item(state, ctx, params.option_index)
    if isinstance(params, SurrenderParams):
        return surrender(state, ctx)
    if isinstance(params, NoopParams):
        return noop(state, ctx)
    return Attempt(False, "unsupported action", ErrorCode.INTENT_REJECTED_PRECONDITION, 0)


def _result(
    intent: ActionIntent,
    *,
    ok: bool,
    detail: str,
    tick: int | None,
    code: ErrorCode | None = None,
) -> ActionResult:
    del ok
    return ActionResult(
        intent_id=intent.intent_id,
        status="REJECTED",
        error_code=code or ErrorCode.INTENT_REJECTED_PRECONDITION,
        detail=detail,
        executed_tick=tick,
    )


def _unavailable(message: str) -> TftError:
    code = ErrorCode.ADAPTER_UNAVAILABLE
    return TftError(code, error_class_for(code), {}, message=message)
