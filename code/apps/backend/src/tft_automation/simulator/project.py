"""Project the mutable match into a schema_version 2 GameState."""

from typing import Literal, cast

from tft_automation.shared.enums import Mode, ReadingSource
from tft_automation.shared.models.game_state import GameState, StageView, assert_catalog_bounds
from tft_automation.shared.models.readings import FieldReading
from tft_automation.shared.models.units import (
    AugmentOffer,
    BenchSlot,
    BoardPos,
    CarouselOption,
    ItemChoice,
    ItemInstance,
    ShopSlot,
    UnitInstance,
)
from tft_automation.shared.stage import StagePoint
from tft_automation.simulator.context import SimContext
from tft_automation.simulator.state import MatchState, UnitState
from tft_automation.simulator.support import agent, board_units, held_items, stage_label

_Row = Literal["A", "B", "C", "D"]
_Col = Literal[1, 2, 3, 4, 5, 6, 7]
_Star = Literal[1, 2, 3]


def build_state(state: MatchState, ctx: SimContext, *, weak: bool) -> GameState:
    """Observe fills readings at confidence=1.0 / weak=false (MODULE_SPEC §11.4).

    The weak_fields fault replaces those readings and clears the scalar values.
    """
    rules = ctx.catalog.economy_rules()
    player = agent(state)
    label = stage_label(state, ctx)
    stage = None
    if label is not None:
        point = StagePoint.parse(label)
        stage = StageView(stage=point.stage, round=point.round, label=label)
    nxt = 0
    if player.level < rules.level_max and player.level < len(rules.xp_to_next):
        nxt = rules.xp_to_next[player.level]
    gold: int | None = player.gold
    hp: int | None = player.hp
    level: int | None = player.level
    if weak:
        readings = {
            "gold": _weak(player.gold),
            "hp": _weak(player.hp),
            "level": _weak(player.level),
        }
        gold = None
        hp = None
        level = None
    else:
        readings = _strong_readings(state, label, player.gold, player.hp, player.level, player.xp)
    built = GameState(
        source=Mode.SIMULATOR,
        session_id=state.session_id,
        match_id=state.match_id,
        tick=state.tick,
        ts=ctx.clock.iso_at(state.tick),
        stage=stage,
        phase=state.phase,
        hp=hp,
        gold=gold,
        level=level,
        xp=player.xp,
        xp_to_next=nxt,
        streak=player.streak,
        players_alive=sum(1 for row in state.players if row.alive),
        board=_board(state),
        bench=_bench(state, rules.bench_size),
        shop=_shop(state),
        items=_items(state),
        offered_augments=_augments(state, ctx),
        chosen_augments=tuple(player.augments),
        carousel_options=_carousel(state),
        item_choices=_choices(state),
        spectating=False,
        started_mid_match=False,
        readings=readings,
        derived_fields=(),
        frame_ref=None,
    )
    assert_catalog_bounds(built, hp_max=rules.hp_max, max_augments=ctx.offer_count)
    return built


def _strong_readings(
    state: MatchState,
    label: str | None,
    gold: int,
    hp: int,
    level: int,
    xp: int,
) -> dict[str, FieldReading]:
    readings: dict[str, FieldReading] = {
        "gold": _strong(gold),
        "hp": _strong(hp),
        "level": _strong(level),
        "xp": _strong(xp),
        "phase": _strong(state.phase.value),
    }
    if label is not None:
        readings["stage"] = _strong(label)
    for index, entry in enumerate(state.shop):
        readings[f"shop_{index}"] = _strong(entry.champion_id)
    for unit in board_units(agent(state)):
        readings[f"board_{unit.row}{unit.col}"] = _strong(unit.champion_id)
    for unit in agent(state).units:
        if unit.zone == "bench":
            readings[f"bench_{unit.bench_index}"] = _strong(unit.champion_id)
    return readings


def _strong(value: object) -> FieldReading:
    return FieldReading(
        value=value,
        confidence=1.0,
        second_best=None,
        margin=1.0,
        weak=False,
        source=ReadingSource.SIMULATOR,
    )


def _weak(value: object) -> FieldReading:
    return FieldReading(
        value=value,
        confidence=0.0,
        second_best=None,
        margin=0.0,
        weak=True,
        source=ReadingSource.SIMULATOR,
    )


def _board(state: MatchState) -> tuple[UnitInstance, ...]:
    units = sorted(board_units(agent(state)), key=lambda unit: (unit.row, unit.col))
    return tuple(_unit(state, unit) for unit in units)


def _bench(state: MatchState, bench_size: int) -> tuple[UnitInstance | None, ...]:
    slots: list[UnitInstance | None] = [None] * bench_size
    for unit in agent(state).units:
        if unit.zone == "bench" and 0 <= unit.bench_index < bench_size:
            slots[unit.bench_index] = _unit(state, unit)
    return tuple(slots)


def _unit(state: MatchState, unit: UnitState) -> UnitInstance:
    item_ids = tuple(item.item_id for item in held_items(state, unit.unit_id))
    if unit.zone == "board":
        position: BoardPos | BenchSlot = BoardPos(
            zone="board",
            row=cast(_Row, unit.row),
            col=cast(_Col, unit.col),
        )
    else:
        position = BenchSlot(zone="bench", index=unit.bench_index)
    return UnitInstance(
        unit_id=unit.unit_id,
        champion_id=unit.champion_id,
        star=cast(_Star, unit.star),
        position=position,
        item_ids=item_ids,
    )


def _shop(state: MatchState) -> tuple[ShopSlot | None, ...]:
    slots: list[ShopSlot | None] = []
    for index, entry in enumerate(state.shop):
        if entry.champion_id is None:
            slots.append(None)
        else:
            slots.append(ShopSlot(slot=index, champion_id=entry.champion_id, cost=entry.cost))
    return tuple(slots)


def _items(state: MatchState) -> tuple[ItemInstance, ...]:
    rows = [
        ItemInstance(
            item_instance_id=item.instance_id,
            item_id=item.item_id,
            holder_unit_id=item.holder_unit_id,
        )
        for item in state.items
    ]
    return tuple(rows)


def _augments(state: MatchState, ctx: SimContext) -> tuple[AugmentOffer, ...]:
    if state.internal != "AUGMENT":
        return ()
    offers: list[AugmentOffer] = []
    for index, augment_id in enumerate(state.offers):
        row = ctx.catalog.augment(augment_id)
        offers.append(
            AugmentOffer(
                index=index,
                augment_id=augment_id,
                name_raw=None if row is None else row.name_en,
                tier=None if row is None else row.tier,
            )
        )
    return tuple(offers)


def _carousel(state: MatchState) -> tuple[CarouselOption, ...]:
    if state.internal != "CAROUSEL":
        return ()
    return tuple(
        CarouselOption(
            index=index,
            champion_id=entry.champion_id,
            item_ids=(entry.item_id,) if entry.item_id is not None else (),
        )
        for index, entry in enumerate(state.carousel)
    )


def _choices(state: MatchState) -> tuple[ItemChoice, ...]:
    if state.internal != "ITEM":
        return ()
    rows = [
        ItemChoice(index=index, item_id=item_id) for index, item_id in enumerate(state.item_choices)
    ]
    return tuple(rows)
