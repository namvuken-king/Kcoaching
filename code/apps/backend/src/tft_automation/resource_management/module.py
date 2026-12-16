"""Pure resource decisions. Imports nothing but shared."""

from typing import Literal, cast

from tft_automation.resource_management.plan import Planned, plan_resource
from tft_automation.shared.contracts.protocols import DecisionContext
from tft_automation.shared.contracts.wiring import DecisionResult
from tft_automation.shared.decisions import (
    IntentSeq,
    intent_ttl,
    make_intent,
    noop_result,
    priority_table,
    weak_keys,
)
from tft_automation.shared.enums import ActionType, SourceModule
from tft_automation.shared.models.actions import (
    BuyChampionParams,
    BuyXpParams,
    IntentParams,
    NoopParams,
    PlaceUnitParams,
    RerollShopParams,
    SellChampionParams,
)
from tft_automation.shared.models.game_state import GameState
from tft_automation.shared.models.units import BoardPos

_Row = Literal["A", "B", "C", "D"]
_Col = Literal[1, 2, 3, 4, 5, 6, 7]


class ResourceManagement:
    """Fill the board, then XP, reroll, and sell. No I/O."""

    @property
    def id(self) -> SourceModule:
        return SourceModule.RESOURCE_MANAGEMENT

    def decide(self, state: GameState, ctx: DecisionContext) -> DecisionResult:
        if state.spectating:
            return DecisionResult()
        fields = _weak(state)
        if fields:
            return noop_result(state, self.id, ctx, "FIELD_WEAK", fields=fields)
        table = priority_table(ctx)
        ttl = intent_ttl(ctx)
        seq = IntentSeq()
        intents = []
        for step in plan_resource(state, ctx):
            params = _params(step)
            if params is None:
                continue
            scores = None if step.gold_cost is None else {"gold_cost": float(step.gold_cost)}
            intents.append(
                make_intent(
                    state,
                    self.id,
                    params,
                    step.reason,
                    table,
                    ttl,
                    seq.next(),
                    scores,
                )
            )
        return DecisionResult(intents=tuple(intents))


def _weak(state: GameState) -> tuple[str, ...]:
    found: list[str] = []
    if state.gold is None:
        found.append("gold")
    if state.level is None:
        found.append("level")
    for key in weak_keys(state, "gold", "level", "shop"):
        if key not in found:
            found.append(key)
    return tuple(found)


def _params(step: Planned) -> IntentParams | None:
    if step.action is ActionType.PLACE_UNIT and step.unit_id and step.cell:
        cell = _cell(step.cell)
        if cell is None:
            return None
        return PlaceUnitParams(type=ActionType.PLACE_UNIT, unit_id=step.unit_id, to=cell)
    if step.action is ActionType.BUY_CHAMPION and step.shop_slot is not None:
        return BuyChampionParams(type=ActionType.BUY_CHAMPION, shop_slot=step.shop_slot)
    if step.action is ActionType.SELL_CHAMPION and step.unit_id:
        return SellChampionParams(type=ActionType.SELL_CHAMPION, unit_id=step.unit_id)
    if step.action is ActionType.BUY_XP:
        return BuyXpParams(type=ActionType.BUY_XP)
    if step.action is ActionType.REROLL_SHOP:
        return RerollShopParams(type=ActionType.REROLL_SHOP)
    if step.action is ActionType.NOOP:
        return NoopParams(type=ActionType.NOOP, reason_code=step.reason)
    return None


def _cell(label: str) -> BoardPos | None:
    if len(label) < 2 or label[0] not in {"A", "B", "C", "D"}:
        return None
    try:
        col = int(label[1:])
    except ValueError:
        return None
    if col not in {1, 2, 3, 4, 5, 6, 7}:
        return None
    return BoardPos(zone="board", row=cast(_Row, label[0]), col=cast(_Col, col))
