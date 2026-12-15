"""Single intent-to-feature map (DATA_FLOW §2.2). Priority numbers stay in the scenario file."""

from tft_automation.shared.enums import ActionType, AdvisorFeature

# Group C. Group A/B are static_reference and post_game_report.
REALTIME_FEATURES: tuple[AdvisorFeature, ...] = (
    AdvisorFeature.AUGMENT_HINT,
    AdvisorFeature.SHOP_MARKS,
    AdvisorFeature.ITEM_CRAFT,
    AdvisorFeature.BOARD_HINT,
    AdvisorFeature.ECONOMY_HINT,
    AdvisorFeature.CAROUSEL,
    AdvisorFeature.ITEM_SELECT,
    AdvisorFeature.MILESTONE_NOTICE,
)

REFERENCE_FEATURES: tuple[AdvisorFeature, ...] = (
    AdvisorFeature.STATIC_REFERENCE,
    AdvisorFeature.POST_GAME_REPORT,
)

# TODO(OQ-15): PLACE_UNIT, PICK_CAROUSEL, and PICK_ITEM_CHOICE use the documented default owners.
# TODO(OQ-09): SURRENDER on replay/live is a neutral milestone notice, gated by milestone_notice.
_ACTION_FEATURE: dict[ActionType, AdvisorFeature] = {
    ActionType.SELECT_AUGMENT: AdvisorFeature.AUGMENT_HINT,
    ActionType.BUY_CHAMPION: AdvisorFeature.SHOP_MARKS,
    ActionType.EQUIP_ITEM: AdvisorFeature.ITEM_CRAFT,
    ActionType.PLACE_UNIT: AdvisorFeature.BOARD_HINT,
    ActionType.BUY_XP: AdvisorFeature.ECONOMY_HINT,
    ActionType.REROLL_SHOP: AdvisorFeature.ECONOMY_HINT,
    ActionType.SELL_CHAMPION: AdvisorFeature.ECONOMY_HINT,
    ActionType.PICK_CAROUSEL: AdvisorFeature.CAROUSEL,
    ActionType.PICK_ITEM_CHOICE: AdvisorFeature.ITEM_SELECT,
    ActionType.SURRENDER: AdvisorFeature.MILESTONE_NOTICE,
}


def feature_for_action(action: ActionType) -> AdvisorFeature | None:
    """Return the advisor feature that gates an action. NOOP has no feature."""
    if action is ActionType.NOOP:
        return None
    return _ACTION_FEATURE[action]
