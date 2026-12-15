"""Build a GameState from a label row. Used only for labeled_state playback."""

from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.shared.enums import Mode
from tft_automation.shared.models.game_state import GameState, StageView
from tft_automation.shared.models.labels import LabeledState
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


def state_from_label(
    labeled: LabeledState,
    *,
    session_id: str,
    match_id: str,
    tick: int,
    ts: str,
    frame_id: str,
    catalog: LocalCatalog | None,
) -> GameState:
    """Ground-truth playback. Recognition accuracy is not involved."""
    stage = None
    if labeled.stage is not None:
        point = StagePoint.parse(labeled.stage)
        stage = StageView(stage=point.stage, round=point.round, label=point.label)
    return GameState(
        source=Mode.REPLAY,
        session_id=session_id,
        match_id=match_id,
        tick=tick,
        ts=ts,
        stage=stage,
        phase=labeled.phase,
        hp=labeled.hp,
        gold=labeled.gold,
        level=labeled.level,
        board=_board(labeled, frame_id),
        bench=_bench(labeled, frame_id),
        shop=_shop(labeled, catalog),
        items=_items(labeled, frame_id),
        offered_augments=tuple(
            AugmentOffer(index=index, augment_id=augment)
            for index, augment in enumerate(labeled.augments)
        ),
        carousel_options=tuple(
            CarouselOption(index=index, champion_id=champion)
            for index, champion in enumerate(labeled.carousel)
        ),
        item_choices=tuple(
            ItemChoice(index=index, item_id=item) for index, item in enumerate(labeled.item_choices)
        ),
        spectating=labeled.spectating,
        started_mid_match=labeled.started_mid_match,
        frame_ref=frame_id,
    )


def _shop(labeled: LabeledState, catalog: LocalCatalog | None) -> tuple[ShopSlot | None, ...]:
    slots: list[ShopSlot | None] = []
    for index, champion in enumerate(labeled.shop):
        if champion is None:
            slots.append(None)
            continue
        cost = 1
        if catalog is not None:
            found = catalog.champion(champion)
            cost = 1 if found is None else found.cost
        slots.append(ShopSlot(slot=index, champion_id=champion, cost=cost))
    return tuple(slots)


def _board(labeled: LabeledState, frame_id: str) -> tuple[UnitInstance, ...]:
    units: list[UnitInstance] = []
    for cell, champion in labeled.board.items():
        if len(cell) < 2 or cell[0] not in {"A", "B", "C", "D"} or not cell[1:].isdigit():
            continue
        row = cell[0]
        col = int(cell[1:])
        if not 1 <= col <= 7:
            continue
        units.append(
            UnitInstance(
                unit_id=f"{frame_id}-{cell}-{champion}",
                champion_id=champion,
                star=1,
                position=BoardPos(zone="board", row=row, col=col),  # type: ignore[arg-type]
                item_ids=(),
            )
        )
    return tuple(units)


def _bench(labeled: LabeledState, frame_id: str) -> tuple[UnitInstance | None, ...]:
    slots: list[UnitInstance | None] = []
    for index, champion in enumerate(labeled.bench):
        if champion is None:
            slots.append(None)
            continue
        slots.append(
            UnitInstance(
                unit_id=f"{frame_id}-bench-{index}-{champion}",
                champion_id=champion,
                star=1,
                position=BenchSlot(zone="bench", index=index),
            )
        )
    return tuple(slots)


def _items(labeled: LabeledState, frame_id: str) -> tuple[ItemInstance, ...]:
    return tuple(
        ItemInstance(item_instance_id=f"{frame_id}-item-{index}-{item_id}", item_id=item_id)
        for index, item_id in enumerate(labeled.items)
    )
