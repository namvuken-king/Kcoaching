"""Drop intents that fight over the same cell, item, shop slot, or exclusive choice."""

from tft_automation.shared.models.actions import (
    ActionIntent,
    BuyChampionParams,
    BuyXpParams,
    EquipItemParams,
    PickCarouselParams,
    PickItemChoiceParams,
    PlaceUnitParams,
    RerollShopParams,
    SelectAugmentParams,
    SellChampionParams,
    SurrenderParams,
)
from tft_automation.shared.models.units import BenchSlot, BoardPos


def conflict_keys(intent: ActionIntent) -> tuple[str, ...]:
    """Keys that cannot be shared. NOOP has none, so notices do not crowd out actions."""
    params = intent.params
    if isinstance(params, BuyChampionParams):
        return (f"shop:{params.shop_slot}",)
    if isinstance(params, SellChampionParams):
        return (f"unit:{params.unit_id}",)
    if isinstance(params, PlaceUnitParams):
        return (f"unit:{params.unit_id}", f"cell:{cell_key(params.to)}")
    if isinstance(params, EquipItemParams):
        return (f"item:{params.item_instance_id}",)
    if isinstance(params, SelectAugmentParams):
        return ("augment",)
    if isinstance(params, PickCarouselParams):
        return ("carousel",)
    if isinstance(params, PickItemChoiceParams):
        return ("item-choice",)
    if isinstance(params, SurrenderParams):
        return ("surrender",)
    if isinstance(params, RerollShopParams):
        return ("reroll",)
    if isinstance(params, BuyXpParams):
        return ("xp",)
    return ()


def cell_key(position: BoardPos | BenchSlot) -> str:
    if isinstance(position, BoardPos):
        return f"{position.row}{position.col}"
    return f"bench:{position.index}"


def losers(intents: tuple[ActionIntent, ...], mode: str) -> set[int]:
    """Indexes to drop. ``priority`` keeps the higher score; a tie keeps the earlier intent."""
    kept: list[int] = []
    dropped: set[int] = set()
    for index, intent in enumerate(intents):
        keys = set(conflict_keys(intent))
        if not keys:
            kept.append(index)
            continue
        clashes = [other for other in kept if keys & set(conflict_keys(intents[other]))]
        if not clashes:
            kept.append(index)
            continue
        if mode == "first_wins" or not _beats_all(intent, index, intents, clashes):
            dropped.add(index)
            continue
        for other in clashes:
            dropped.add(other)
            kept.remove(other)
        kept.append(index)
    return dropped


def _beats_all(
    intent: ActionIntent,
    index: int,
    intents: tuple[ActionIntent, ...],
    clashes: list[int],
) -> bool:
    return all(_outranks(intent, index, intents[other], other) for other in clashes)


def _outranks(challenger: ActionIntent, index: int, owner: ActionIntent, owner_index: int) -> bool:
    if challenger.priority != owner.priority:
        return challenger.priority > owner.priority
    return index < owner_index
