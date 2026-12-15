"""Turn field readings into a schema-valid GameState."""

from collections.abc import Mapping
from typing import Literal

from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.shared.enums import Mode, Phase, ReadingSource
from tft_automation.shared.models.game_state import GameState, StageView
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

_Row = Literal["A", "B", "C", "D"]
_Col = Literal[1, 2, 3, 4, 5, 6, 7]


def to_readings(raw: Mapping[str, object]) -> dict[str, FieldReading]:
    """Accept RawRead-like objects. Kept local so assemble does not import match cycles."""
    output: dict[str, FieldReading] = {}
    for key, item in raw.items():
        value = getattr(item, "value", None)
        weak = bool(getattr(item, "weak", True))
        output[key] = FieldReading(
            value=None if weak else value,
            confidence=_unit(getattr(item, "confidence", 0.0)),
            second_best=getattr(item, "second_best", None),
            margin=_unit(getattr(item, "margin", 0.0)),
            weak=weak,
            derived=False,
            source=ReadingSource.VISION,
        )
    return output


def assemble_state(
    readings: dict[str, FieldReading],
    *,
    catalog: LocalCatalog,
    source: Mode,
    session_id: str,
    match_id: str,
    tick: int,
    ts: str,
    frame_id: str | None,
    spectating: bool,
    started_mid_match: bool,
    derived_fields: tuple[str, ...],
) -> GameState:
    """Build a GameState. Weak values stay null. Board length never exceeds level."""
    level = _int_value(readings.get("level"))
    board = _board(readings, frame_id or "frame", level)
    return GameState(
        source=source,
        session_id=session_id,
        match_id=match_id,
        tick=tick,
        ts=ts,
        stage=_stage(readings.get("stage")),
        phase=_phase(readings.get("phase")),
        hp=_int_value(readings.get("hp")),
        gold=_int_value(readings.get("gold")),
        level=level,
        board=board,
        bench=_bench(readings, frame_id or "frame"),
        shop=_shop(readings, catalog),
        items=_items(readings, frame_id or "frame"),
        offered_augments=_augments(readings),
        carousel_options=_carousel(readings),
        item_choices=_choices(readings),
        spectating=spectating,
        started_mid_match=started_mid_match,
        readings=readings,
        derived_fields=derived_fields,
        frame_ref=frame_id,
    )


def _stage(reading: FieldReading | None) -> StageView | None:
    if reading is None or reading.weak or not isinstance(reading.value, str):
        return None
    point = StagePoint.parse(reading.value)
    return StageView(stage=point.stage, round=point.round, label=point.label)


def _phase(reading: FieldReading | None) -> Phase:
    if reading is None or reading.weak or not isinstance(reading.value, str):
        return Phase.UNKNOWN
    try:
        return Phase(reading.value)
    except ValueError:
        return Phase.UNKNOWN


def _int_value(reading: FieldReading | None) -> int | None:
    if reading is None or reading.weak or reading.value is None:
        return None
    if isinstance(reading.value, int) and not isinstance(reading.value, bool):
        return reading.value
    if isinstance(reading.value, str) and reading.value.isdigit():
        return int(reading.value)
    return None


def _shop(readings: dict[str, FieldReading], catalog: LocalCatalog) -> tuple[ShopSlot | None, ...]:
    slots: list[ShopSlot | None] = []
    for index in range(5):
        reading = readings.get(f"shop_{index}")
        champion = _text(reading)
        if champion is None:
            slots.append(None)
            continue
        found = catalog.champion(champion)
        cost = 0 if found is None else found.cost
        slots.append(ShopSlot(slot=index, champion_id=champion, cost=cost))
    return tuple(slots)


def _board(
    readings: dict[str, FieldReading],
    frame_id: str,
    level: int | None,
) -> tuple[UnitInstance, ...]:
    units: list[UnitInstance] = []
    for name, reading in readings.items():
        if not name.startswith("board_"):
            continue
        champion = _text(reading)
        position = _board_pos(name.removeprefix("board_"))
        if champion is None or position is None:
            continue
        units.append(
            UnitInstance(
                unit_id=f"{frame_id}-{name}-{champion}",
                champion_id=champion,
                star=1,
                position=position,
                item_ids=(),
            )
        )
    if level is not None and len(units) > level:
        return tuple(units[:level])
    return tuple(units)


def _bench(readings: dict[str, FieldReading], frame_id: str) -> tuple[UnitInstance | None, ...]:
    slots: list[UnitInstance | None] = []
    names = sorted(name for name in readings if name.startswith("bench_"))
    for name in names:
        index = _suffix_index(name, "bench_")
        champion = _text(readings.get(name))
        if index is None or champion is None:
            slots.append(None)
            continue
        slots.append(
            UnitInstance(
                unit_id=f"{frame_id}-{name}-{champion}",
                champion_id=champion,
                star=1,
                position=BenchSlot(zone="bench", index=index),
            )
        )
    return tuple(slots)


def _items(readings: dict[str, FieldReading], frame_id: str) -> tuple[ItemInstance, ...]:
    found: list[ItemInstance] = []
    for name in sorted(readings):
        if not name.startswith("item_") or name.startswith("item_choice_"):
            continue
        item_id = _text(readings.get(name))
        if item_id is None:
            continue
        found.append(ItemInstance(item_instance_id=f"{frame_id}-{name}-{item_id}", item_id=item_id))
    return tuple(found)


def _augments(readings: dict[str, FieldReading]) -> tuple[AugmentOffer, ...]:
    offers: list[AugmentOffer] = []
    for index in range(3):
        key = f"augment_{index}"
        if key not in readings:
            continue
        offers.append(AugmentOffer(index=index, augment_id=_text(readings.get(key))))
    return tuple(offers)


def _carousel(readings: dict[str, FieldReading]) -> tuple[CarouselOption, ...]:
    options: list[CarouselOption] = []
    for index in range(3):
        key = f"carousel_{index}"
        if key not in readings:
            continue
        options.append(CarouselOption(index=index, champion_id=_text(readings.get(key))))
    return tuple(options)


def _choices(readings: dict[str, FieldReading]) -> tuple[ItemChoice, ...]:
    choices: list[ItemChoice] = []
    for index in range(3):
        key = f"item_choice_{index}"
        if key not in readings:
            continue
        choices.append(ItemChoice(index=index, item_id=_text(readings.get(key))))
    return tuple(choices)


def _text(reading: FieldReading | None) -> str | None:
    if reading is None or reading.weak or not isinstance(reading.value, str) or reading.value == "":
        return None
    return reading.value


def _board_pos(cell: str) -> BoardPos | None:
    if len(cell) < 2:
        return None
    row = _row(cell[0])
    col = _col(cell[1:])
    if row is None or col is None:
        return None
    return BoardPos(zone="board", row=row, col=col)


def _row(text: str) -> _Row | None:
    if text == "A":
        return "A"
    if text == "B":
        return "B"
    if text == "C":
        return "C"
    if text == "D":
        return "D"
    return None


def _col(text: str) -> _Col | None:
    if text == "1":
        return 1
    if text == "2":
        return 2
    if text == "3":
        return 3
    if text == "4":
        return 4
    if text == "5":
        return 5
    if text == "6":
        return 6
    if text == "7":
        return 7
    return None


def _suffix_index(name: str, prefix: str) -> int | None:
    tail = name.removeprefix(prefix)
    if not tail.isdigit():
        return None
    return int(tail)


def _unit(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return 0.0
    number = float(value)
    if number < 0.0:
        return 0.0
    if number > 1.0:
        return 1.0
    return number
