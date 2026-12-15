"""Pure intent helpers. Priority defaults are DATA_FLOW §2.2, not strategy numbers."""

from collections.abc import Mapping
from typing import Any

from tft_automation.shared.contracts.protocols import DecisionContext
from tft_automation.shared.contracts.wiring import DecisionResult, Diagnostic
from tft_automation.shared.enums import ActionType, SourceModule
from tft_automation.shared.models.actions import ActionIntent, IntentParams, NoopParams
from tft_automation.shared.models.game_state import GameState

# DATA_FLOW §2.2. A scenario intent_priority map replaces any of these keys.
DEFAULT_INTENT_PRIORITY: dict[str, int] = {
    ActionType.SURRENDER.value: 100,
    ActionType.SELECT_AUGMENT.value: 90,
    ActionType.PICK_CAROUSEL.value: 60,
    ActionType.PICK_ITEM_CHOICE.value: 60,
    ActionType.EQUIP_ITEM.value: 50,
    ActionType.BUY_CHAMPION.value: 40,
    ActionType.PLACE_UNIT.value: 40,
    ActionType.BUY_XP.value: 30,
    ActionType.REROLL_SHOP.value: 30,
    ActionType.SELL_CHAMPION.value: 20,
    ActionType.NOOP.value: 0,
}

# Same number as action.intent_ttl_ticks in base.yaml when the caller omits a ttl.
DEFAULT_INTENT_TTL_TICKS = 5


class IntentSeq:
    """Monotonic sequence so intent ids stay stable inside one decide call."""

    def __init__(self) -> None:
        self._n = 0

    def next(self) -> int:
        value = self._n
        self._n += 1
        return value


def mapping(value: object) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    return {}


def string_list(value: object) -> tuple[str, ...]:
    if isinstance(value, list | tuple):
        return tuple(item for item in value if isinstance(item, str))
    return ()


def dict_list(value: object) -> tuple[dict[str, Any], ...]:
    if isinstance(value, list | tuple):
        return tuple(item for item in value if isinstance(item, dict))
    return ()


def as_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def section(ctx: DecisionContext, name: str) -> dict[str, Any]:
    """Scenario bag from params, then the matching directive bag."""
    raw = ctx.params.values.get(name)
    if isinstance(raw, dict):
        return raw
    bags = {
        "items": ctx.directive.items,
        "augments": ctx.directive.augments,
        "board": ctx.directive.board,
    }
    bag = bags.get(name)
    if isinstance(bag, dict):
        return bag
    return {}


def target_units(ctx: DecisionContext) -> tuple[str, ...]:
    raw = ctx.params.values.get("target_units")
    found = string_list(raw)
    if found:
        return found
    return ctx.directive.target_units


def priority_table(ctx: DecisionContext) -> dict[str, int]:
    table = dict(DEFAULT_INTENT_PRIORITY)
    raw = ctx.params.values.get("intent_priority")
    if isinstance(raw, dict):
        for key, value in raw.items():
            if isinstance(key, str) and isinstance(value, int) and not isinstance(value, bool):
                table[key] = value
    return table


def intent_ttl(ctx: DecisionContext) -> int:
    raw = ctx.params.values.get("intent_ttl_ticks")
    if isinstance(raw, int) and not isinstance(raw, bool) and raw >= 0:
        return raw
    return DEFAULT_INTENT_TTL_TICKS


def weak_keys(state: GameState, *keys: str) -> tuple[str, ...]:
    found: list[str] = []
    for key in keys:
        reading = state.readings.get(key)
        if reading is not None and reading.weak:
            found.append(key)
    return tuple(found)


def make_intent(
    state: GameState,
    module: SourceModule,
    params: IntentParams,
    reason_code: str,
    table: Mapping[str, int],
    ttl: int,
    seq: int,
    scores: dict[str, float] | None = None,
) -> ActionIntent:
    action = params.type.value
    priority = table.get(action, DEFAULT_INTENT_PRIORITY.get(action, 0))
    return ActionIntent(
        intent_id=f"{state.match_id}:{state.tick}:{module.value}:{seq}:{action}",
        params=params,
        source_module=module,
        priority=priority,
        created_tick=state.tick,
        expires_tick=state.tick + ttl,
        based_on_state_hash=state.state_hash,
        reason_code=reason_code,
        scores=scores,
    )


def noop_result(
    state: GameState,
    module: SourceModule,
    ctx: DecisionContext,
    reason: str,
    *,
    fields: tuple[str, ...] = (),
) -> DecisionResult:
    intent = make_intent(
        state,
        module,
        _noop(reason),
        reason,
        priority_table(ctx),
        intent_ttl(ctx),
        0,
    )
    detail: dict[str, Any] | None = {"fields": list(fields)} if fields else None
    diagnostic = Diagnostic(code=reason, level="WARN", detail=detail)
    return DecisionResult(intents=(intent,), diagnostics=(diagnostic,))


def intent_key(intent: ActionIntent) -> tuple[str, str]:
    """Dedupe identity: action type plus the field that identifies the target."""
    kind = intent.params.type.value
    if kind == ActionType.BUY_CHAMPION.value:
        return kind, str(getattr(intent.params, "shop_slot", ""))
    if kind in {ActionType.SELL_CHAMPION.value, ActionType.PLACE_UNIT.value}:
        return kind, str(getattr(intent.params, "unit_id", ""))
    if kind == ActionType.EQUIP_ITEM.value:
        return kind, str(getattr(intent.params, "item_instance_id", ""))
    if kind in {
        ActionType.SELECT_AUGMENT.value,
        ActionType.PICK_CAROUSEL.value,
        ActionType.PICK_ITEM_CHOICE.value,
    }:
        index = getattr(intent.params, "index", None)
        if index is None:
            index = getattr(intent.params, "option_index", "")
        return kind, str(index)
    if kind == ActionType.NOOP.value:
        return kind, str(getattr(intent.params, "reason_code", ""))
    if kind == ActionType.SURRENDER.value:
        return kind, str(getattr(intent.params, "reason", ""))
    return kind, ""


def _noop(reason: str) -> IntentParams:
    return NoopParams(type=ActionType.NOOP, reason_code=reason)
