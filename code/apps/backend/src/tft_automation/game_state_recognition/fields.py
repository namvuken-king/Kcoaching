"""Read layout regions into raw matches. Numbers, icons, phase, and flags share NCC."""

from typing import Any

from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.game_state_recognition.layout import LayoutProfile, RegionSpec
from tft_automation.game_state_recognition.match import RawRead, apply_threshold, best_template
from tft_automation.game_state_recognition.pixels import crop_box

_ICON_GROUPS = {"champion", "item", "augment", "phase", "flag"}


def read_regions(
    pixels: Any,
    layout: LayoutProfile,
    templates: dict[str, Any],
    catalog: LocalCatalog,
    names: tuple[str, ...],
    *,
    min_confidence: float,
    min_margin: float,
) -> dict[str, RawRead]:
    """Read each requested region. A missing crop is weak."""
    reject = frozenset(catalog.old_season_classes())
    found: dict[str, RawRead] = {}
    frame_h, frame_w = pixels.shape[:2]
    for name in names:
        region = layout.region(name)
        if region is None or region.kind == "mask":
            continue
        box = layout.scaled_box(region, int(frame_w), int(frame_h))
        crop = crop_box(pixels, box)
        found[name] = _read_one(
            crop,
            region,
            layout,
            templates,
            catalog,
            reject,
            min_confidence=min_confidence,
            min_margin=min_margin,
        )
    return found


def _read_one(
    crop: Any,
    region: RegionSpec,
    layout: LayoutProfile,
    templates: dict[str, Any],
    catalog: LocalCatalog,
    reject: frozenset[str],
    *,
    min_confidence: float,
    min_margin: float,
) -> RawRead:
    if region.kind in {"digits", "stage"}:
        return _read_digits(
            crop,
            region,
            layout,
            templates,
            min_confidence=min_confidence,
            min_margin=min_margin,
        )
    candidates = _candidates(region.group, layout, catalog)
    winner, confidence, second, margin = best_template(crop, templates, candidates)
    reading = apply_threshold(
        winner,
        confidence,
        second,
        margin,
        min_confidence=min_confidence,
        min_margin=min_margin,
        empty_id=layout.empty_template,
        reject_ids=reject,
    )
    phases = layout.groups.get("phase", ())
    if region.group == "phase" and reading.value is not None and reading.value not in phases:
        return RawRead(None, confidence, second, margin, True, winner)
    return reading


def _read_digits(
    crop: Any,
    region: RegionSpec,
    layout: LayoutProfile,
    templates: dict[str, Any],
    *,
    min_confidence: float,
    min_margin: float,
) -> RawRead:
    digits = tuple(f"{layout.digit_prefix}{index}" for index in range(layout.digit_count))
    cells = _split(crop, region.cells)
    chars: list[str] = []
    weakest = 1.0
    tightest = 1.0
    second: str | None = None
    for cell in cells:
        winner, confidence, runner, margin = best_template(cell, templates, digits)
        if (
            winner is None
            or confidence < min_confidence
            or margin < min_margin
            or not winner.startswith(layout.digit_prefix)
        ):
            return RawRead(None, confidence, runner, margin, True, winner)
        chars.append(winner.removeprefix(layout.digit_prefix))
        weakest = min(weakest, confidence)
        tightest = min(tightest, margin)
        second = runner
    text = "".join(chars)
    if region.kind == "stage":
        label = _stage_label(text)
        if label is None:
            return RawRead(None, weakest, second, tightest, True, text)
        return RawRead(label, weakest, second, tightest, False, None)
    if not text.isdigit():
        return RawRead(None, weakest, second, tightest, True, text)
    return RawRead(str(int(text)), weakest, second, tightest, False, None)


def _stage_label(text: str) -> str | None:
    if len(text) < 2 or not text.isdigit():
        return None
    half = max(1, len(text) // 2)
    stage = int(text[:half])
    round_number = int(text[half:])
    if stage < 1 or round_number < 1:
        return None
    return f"{stage}-{round_number}"


def _split(crop: Any, cells: int) -> list[Any]:
    width = int(getattr(crop, "width", 0))
    height = int(getattr(crop, "height", 0))
    if cells <= 1 or width // cells < 1 or not hasattr(crop, "crop"):
        return [crop]
    cell_w = width // cells
    return [
        crop.crop((index * cell_w, 0, (index + 1) * cell_w, height)) for index in range(cells)
    ]


def _candidates(group: str, layout: LayoutProfile, catalog: LocalCatalog) -> tuple[str, ...]:
    if group in layout.groups:
        return layout.groups[group]
    empty = (layout.empty_template,)
    if group == "champion":
        return empty + catalog.champion_ids() + catalog.old_season_classes()
    if group == "item":
        return empty + catalog.item_ids() + catalog.old_season_classes()
    if group == "augment":
        return empty + catalog.augment_ids()
    if group not in _ICON_GROUPS:
        return empty
    return empty
