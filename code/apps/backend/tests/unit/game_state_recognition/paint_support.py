"""Shared painted-frame fixtures for recognition unit tests."""

import json
from pathlib import Path

from tests.decision_factory import mini_catalog
from tests.support import CODE_ROOT, load

from tft_automation.game_state_recognition.layout import load_layout
from tft_automation.game_state_recognition.recognizer import GameStateRecognizer
from tft_automation.game_state_recognition.templates import sync_templates
from tft_automation.shared.contracts.observation import Frame


def stack(tmp_path: Path, *, learn: bool = False) -> tuple[GameStateRecognizer, dict[str, object]]:
    templates = tmp_path / "templates"
    models = tmp_path / "models"
    anchors = tmp_path / "anchors"
    loaded = load(
        "test",
        overrides={
            "recognition.templates_dir": str(templates),
            "recognition.models_dir": str(models),
            "recognition.anchor.store_dir": str(anchors),
            "recognition.anchor.learn": learn,
        },
    )
    catalog = mini_catalog()
    layout = load_layout(CODE_ROOT / loaded.config.recognition.layout_profile)
    sync_templates(catalog, templates, layout)
    models.mkdir()
    contract = {
        "schema_version": 2,
        "tft_set": catalog.tft_set,
        "box_channels": 4,
        "output_channels": 9,
        "classes": ["c_bramble", "c_moss", "c_flint", "i_rod", "aug_gold"],
    }
    (models / "model_contract.json").write_text(json.dumps(contract), encoding="utf-8")
    recognizer = GameStateRecognizer(
        loaded.config,
        catalog,
        CODE_ROOT,
        session_id="s",
        match_id="m",
    )
    return recognizer, {
        "layout": layout,
        "templates": templates,
        "loaded": loaded,
        "catalog": catalog,
    }


def frame(path: Path, image: object) -> Frame:
    image.save(path)  # type: ignore[attr-defined]
    width = image.width  # type: ignore[attr-defined]
    height = image.height  # type: ignore[attr-defined]
    return Frame(
        frame_id=path.stem,
        ts="2026-01-01T00:00:00+00:00",
        width=width,
        height=height,
        data_ref=str(path),
    )


def confirm(recognizer: GameStateRecognizer, painted: Frame) -> object:
    """Recognize one still ``confirm_frames`` times (GAMEPLAY §3)."""
    need = max(1, int(recognizer._config.recognition.confirm_frames))
    prev = None
    output = None
    for _ in range(need):
        output = recognizer.recognize(painted, prev, None)
        prev = output.state
    assert output is not None
    return output


def values() -> dict[str, str | None]:
    return {
        "gold": "30",
        "hp": "88",
        "level": "5",
        "stage": "2-1",
        "phase": "PLANNING",
        "spectating": "flag_off",
        "shop_0": "c_bramble",
        "shop_1": "c_moss",
        "shop_2": "c_flint",
        "shop_3": "c_oak",
        "shop_4": "c_tide",
        "board_A1": "c_nova",
        "board_B1": None,
        "board_C4": None,
        "bench_0": "c_moss",
        "bench_1": None,
        "bench_2": None,
        "augment_0": "aug_gold",
        "augment_1": "aug_silver_b",
        "augment_2": "aug_power",
        "carousel_0": "c_oak",
        "item_choice_0": "i_rod",
        "item_choice_1": "i_bow",
        "item_0": "i_tear",
    }
