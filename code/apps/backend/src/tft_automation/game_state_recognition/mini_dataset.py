"""Synthetic mini replay set. Dozens of frames, not the 500-frame NFR corpus.

TODO(OQ-06): replace this set with real self-labeled frames before claiming NFR-05.
"""

import json
from pathlib import Path
from typing import Any

from tft_automation.game_state_recognition.layout import LayoutProfile
from tft_automation.game_state_recognition.paint import render_frame
from tft_automation.shared.enums import Phase
from tft_automation.shared.models.labels import LabeledState, LabelRecord

_CHAMPS = ("c_bramble", "c_moss", "c_flint", "c_oak", "c_tide", "c_nova")
_ITEMS = ("i_rod", "i_bow", "i_tear", "i_rage", "i_shiv")
_AUGMENTS = ("aug_gold", "aug_silver_b", "aug_silver_c", "aug_item", "aug_gold_b", "aug_power")
_PHASES = (
    Phase.PLANNING,
    Phase.COMBAT,
    Phase.CAROUSEL,
    Phase.AUGMENT_SELECT,
    Phase.LOADING,
)
_STAGES = ("1-1", "1-2", "1-3", "1-4", "2-1", "2-2", "2-4", "3-2", "3-3", "3-5")
_COUNT = 40


def write_mini_dataset(
    dest: Path,
    layout: LayoutProfile,
    templates: dict[str, Any],
) -> Path:
    """Write PNGs, ``labels.jsonl``, and ``meta.json``. Returns the dataset directory."""
    dest.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for index in range(_COUNT):
        frame_id = f"mini_{index:03d}"
        state = _state(index)
        values = _paint_values(state)
        image = render_frame(layout, templates, values)
        image.save(dest / f"{frame_id}.png")
        record = LabelRecord(
            frame_id=frame_id,
            labeled_state=state,
            notes="synthetic mini frame TODO(OQ-06)",
            split="train" if index < 16 else "test",
        )
        lines.append(record.model_dump_json())
    (dest / "labels.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    meta = {
        "kind": "synthetic",
        "frame_interval_ms": 0,
        "frames": _COUNT,
        "resolution": f"{layout.normalized_width}x{layout.normalized_height}",
        "todo": "OQ-06",
    }
    (dest / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return dest


def _state(index: int) -> LabeledState:
    phase = _PHASES[index % len(_PHASES)]
    stage = _STAGES[index % len(_STAGES)]
    level = 2 + (index % 5)
    shop = tuple(_CHAMPS[(index + offset) % len(_CHAMPS)] for offset in range(5))
    return LabeledState(
        phase=phase,
        stage=stage,
        gold=12 + index,
        hp=70 + (index % 20),
        level=level,
        shop=shop,
        board={"A1": _CHAMPS[index % len(_CHAMPS)]},
        bench=(_CHAMPS[(index + 1) % len(_CHAMPS)], None, None),
        augments=tuple(_AUGMENTS[(index + offset) % len(_AUGMENTS)] for offset in range(3)),
        carousel=(_CHAMPS[(index + 2) % len(_CHAMPS)],),
        item_choices=(_ITEMS[index % len(_ITEMS)], _ITEMS[(index + 1) % len(_ITEMS)]),
        items=(_ITEMS[(index + 2) % len(_ITEMS)],),
        spectating=index % 11 == 0,
        started_mid_match=stage != "1-1",
        player_name=None,
    )


def _paint_values(state: LabeledState) -> dict[str, str | None]:
    values: dict[str, str | None] = {
        "gold": str(state.gold),
        "hp": str(state.hp),
        "level": str(state.level),
        "stage": state.stage,
        "phase": state.phase.value,
        "spectating": "flag_on" if state.spectating else "flag_off",
        "board_B1": None,
        "board_C4": None,
    }
    for index, champion in enumerate(state.shop):
        values[f"shop_{index}"] = champion
    for index, champion in enumerate(state.bench):
        values[f"bench_{index}"] = champion
    for cell, champion in state.board.items():
        values[f"board_{cell}"] = champion
    for index, augment in enumerate(state.augments):
        values[f"augment_{index}"] = augment
    for index, champion in enumerate(state.carousel):
        values[f"carousel_{index}"] = champion
    for index, item in enumerate(state.item_choices):
        values[f"item_choice_{index}"] = item
    for index, item in enumerate(state.items):
        values[f"item_{index}"] = item
    return values
