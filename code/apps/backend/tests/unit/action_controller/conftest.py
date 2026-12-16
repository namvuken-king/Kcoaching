"""Builders for action-controller unit tests."""

from tft_automation.action_controller.controller import ActionController
from tft_automation.advisor_output import RecordingAdvisorOutput
from tft_automation.config.schema_session import ActionConfig
from tft_automation.safety_guard.feature_policy import FeaturePolicy
from tft_automation.safety_guard.gate import SafetyGate
from tft_automation.safety_guard.stop_signal import StopSignal
from tft_automation.shared.enums import (
    ActionType,
    AdvisorFeature,
    ExecutionMode,
    Mode,
    Phase,
    PolicyProfile,
    SourceModule,
)
from tft_automation.shared.models.actions import (
    ActionIntent,
    BuyChampionParams,
    BuyXpParams,
    IntentParams,
    NoopParams,
    PlaceUnitParams,
    RerollShopParams,
    SelectAugmentParams,
    SellChampionParams,
    SurrenderParams,
)
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.units import BoardPos, ItemInstance, ShopSlot, UnitInstance


class BoomExecutor:
    """Fails if execute is ever called. Marked simulator so wiring mistakes surface loudly."""

    adapter_type = Mode.SIMULATOR

    def __init__(self) -> None:
        self.calls = 0

    def execute(self, intent: ActionIntent) -> None:
        self.calls += 1
        raise AssertionError(intent.intent_id)


class SimExecutor:
    """Minimal EXECUTE double with adapter_type=simulator."""

    adapter_type = Mode.SIMULATOR

    def __init__(self) -> None:
        self.calls: list[str] = []

    def execute(self, incoming: ActionIntent) -> object:
        from tft_automation.shared.models.actions import ActionResult

        self.calls.append(incoming.intent_id)
        return ActionResult(intent_id=incoming.intent_id, status="EXECUTED", executed_tick=1)


def action_config(**overrides: object) -> ActionConfig:
    raw: dict[str, object] = {
        "max_intents_per_tick": 3,
        "min_interval_ms": 0,
        "max_consecutive_rejections": 5,
        "intent_ttl_ticks": 5,
        "conflict_resolution": "priority",
    }
    raw.update(overrides)
    return ActionConfig.model_validate(raw)


def policy(*enabled: AdvisorFeature) -> FeaturePolicy:
    return FeaturePolicy(PolicyProfile.STUDY_ONLY, frozenset(enabled))


def controller(
    mode: ExecutionMode = ExecutionMode.EXECUTE,
    *,
    executor: object | None = None,
    features: FeaturePolicy | None = None,
    cfg: ActionConfig | None = None,
    output: RecordingAdvisorOutput | None = None,
    gate: SafetyGate | None = None,
    clock: object | None = None,
) -> ActionController:
    kwargs: dict[str, object] = {
        "mode": mode,
        "executor": executor,
        "output": RecordingAdvisorOutput() if output is None else output,
        "gate": SafetyGate(StopSignal()) if gate is None else gate,
        "features": policy() if features is None else features,
        "cfg": action_config() if cfg is None else cfg,
    }
    if clock is not None:
        kwargs["clock"] = clock
    return ActionController(**kwargs)  # type: ignore[arg-type]


def game(**overrides: object) -> GameState:
    raw: dict[str, object] = {
        "source": Mode.SIMULATOR,
        "session_id": "s",
        "match_id": "m",
        "tick": 1,
        "ts": "2026-01-01T00:00:00+00:00",
        "phase": Phase.PLANNING,
        "gold": 10,
        "level": 3,
        "hp": 80,
        "bench": (None,),
    }
    raw.update(overrides)
    return GameState.model_validate(raw)


def intent(
    state: GameState,
    params: IntentParams,
    *,
    priority: int = 40,
    seq: int = 0,
    expires: int | None = None,
    state_hash: str | None = None,
    scores: dict[str, float] | None = None,
) -> ActionIntent:
    kind = params.type.value
    return ActionIntent(
        intent_id=f"m:{seq}:{kind}",
        params=params,
        source_module=SourceModule.RESOURCE_MANAGEMENT,
        priority=priority,
        created_tick=state.tick,
        expires_tick=state.tick + 5 if expires is None else expires,
        based_on_state_hash=state.state_hash if state_hash is None else state_hash,
        reason_code="test",
        scores=scores,
    )


def buy(slot: int = 0) -> BuyChampionParams:
    return BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=slot)


def sell(unit_id: str = "u1") -> SellChampionParams:
    return SellChampionParams(type=ActionType.SELL_CHAMPION, unit_id=unit_id)


def place(unit_id: str = "u1", row: str = "A", col: int = 1) -> PlaceUnitParams:
    return PlaceUnitParams(
        type=ActionType.PLACE_UNIT,
        unit_id=unit_id,
        to=BoardPos(zone="board", row=row, col=col),  # type: ignore[arg-type]
    )


def xp(cost: float = 4) -> tuple[BuyXpParams, dict[str, float]]:
    return BuyXpParams(type=ActionType.BUY_XP), {"gold_cost": cost}


def roll(cost: float = 2) -> tuple[RerollShopParams, dict[str, float]]:
    return RerollShopParams(type=ActionType.REROLL_SHOP), {"gold_cost": cost}


def shop(slot: int = 0, cost: int = 1, champion: str = "c_bramble") -> ShopSlot:
    return ShopSlot(slot=slot, champion_id=champion, cost=cost)


def unit(unit_id: str = "u1", *, bench: int | None = 0) -> UnitInstance:
    if bench is None:
        position: object = BoardPos(zone="board", row="A", col=1)
    else:
        position = {"zone": "bench", "index": bench}
    return UnitInstance.model_validate(
        {
            "unit_id": unit_id,
            "champion_id": "c_bramble",
            "star": 1,
            "position": position if isinstance(position, dict) else position.model_dump(),
        }
    )


def item(instance: str = "item-1") -> ItemInstance:
    return ItemInstance(item_instance_id=instance, item_id="i_rod", holder_unit_id=None)


def augment(index: int = 0) -> SelectAugmentParams:
    return SelectAugmentParams(type=ActionType.SELECT_AUGMENT, index=index)


def surrender() -> SurrenderParams:
    return SurrenderParams(type=ActionType.SURRENDER, reason="scenario_milestone")


def noop() -> NoopParams:
    return NoopParams(type=ActionType.NOOP, reason_code="FIELD_WEAK")
