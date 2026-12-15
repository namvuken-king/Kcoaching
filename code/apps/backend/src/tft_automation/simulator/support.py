"""Small helpers shared by the rule modules. No randomness here."""

from tft_automation.shared.contracts.catalog import RoundDef
from tft_automation.shared.enums import ActionType, MilestoneKind
from tft_automation.shared.stage import StagePoint
from tft_automation.simulator.context import SimContext
from tft_automation.simulator.state import (
    ItemState,
    MatchState,
    PendingMilestone,
    PlayerState,
    UnitState,
)


def agent(state: MatchState) -> PlayerState:
    return state.players[0]


def stage_label(state: MatchState, ctx: SimContext) -> str | None:
    if state.internal in {"QUEUE", "LOAD"}:
        return None
    schedule = ctx.catalog.round_schedule()
    if state.round_index < 0 or state.round_index >= len(schedule):
        return None
    return schedule[state.round_index].stage


def stage_number(state: MatchState, ctx: SimContext) -> int:
    label = stage_label(state, ctx)
    if label is None:
        return 1
    return StagePoint.parse(label).stage


def current_round(state: MatchState, ctx: SimContext) -> RoundDef | None:
    schedule = ctx.catalog.round_schedule()
    if state.round_index < 0 or state.round_index >= len(schedule):
        return None
    return schedule[state.round_index]


def add_milestone(
    state: MatchState,
    ctx: SimContext,
    kind: MilestoneKind,
    detail: dict[str, object],
) -> None:
    label = stage_label(state, ctx)
    if label is None:
        schedule = ctx.catalog.round_schedule()
        label = schedule[0].stage if schedule else "1-1"
    state.timeline.append(
        PendingMilestone(stage=label, kind=kind, detail=dict(detail), tick=state.tick)
    )


def note_action(state: MatchState, action: ActionType) -> None:
    state.actions[action.value] = state.actions.get(action.value, 0) + 1


def fresh_unit_id(state: MatchState) -> str:
    state.next_unit += 1
    return f"u{state.next_unit}"


def fresh_item_id(state: MatchState) -> str:
    state.next_item += 1
    return f"it{state.next_item}"


def held_items(state: MatchState, unit_id: str) -> list[ItemState]:
    return [item for item in state.items if item.holder_unit_id == unit_id]


def board_units(player: PlayerState) -> list[UnitState]:
    return [unit for unit in player.units if unit.zone == "board"]


def nearest[T](table: dict[int, T], stage_num: int) -> T:
    chosen = min(table)
    for key in sorted(table):
        if key <= stage_num:
            chosen = key
    return table[chosen]


def find_unit(player: PlayerState, unit_id: str) -> UnitState | None:
    for unit in player.units:
        if unit.unit_id == unit_id:
            return unit
    return None
