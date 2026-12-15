"""Paint a synthetic frame from layout rects and template ids."""

from typing import Any

from tft_automation.game_state_recognition.layout import LayoutProfile, RegionSpec
from tft_automation.shared.stage import StagePoint


def render_frame(
    layout: LayoutProfile,
    templates: dict[str, Any],
    values: dict[str, str | None],
    *,
    width: int | None = None,
    height: int | None = None,
) -> Any:
    """Return a grayscale image. Digit regions take a digit string; stage takes a label."""
    from tft_automation.shared.raster import Raster

    frame_w = layout.normalized_width if width is None else width
    frame_h = layout.normalized_height if height is None else height
    image = Raster("L", (frame_w, frame_h), 0)
    for region in layout.regions:
        if region.kind == "mask":
            continue
        painted = _glyph(layout, templates, region, values.get(region.name))
        if painted is None:
            continue
        x, y, box_w, box_h = layout.scaled_box(region, frame_w, frame_h)
        _paste(image, painted, x, y, box_w, box_h, region)
    return image


def format_digits(value: int, cells: int) -> str:
    text = str(abs(value))
    if len(text) > cells:
        text = text[-cells:]
    return text.zfill(cells)


def format_stage(label: str) -> str:
    point = StagePoint.parse(label)
    return f"{point.stage % 10}{point.round % 10}"


def _glyph(
    layout: LayoutProfile,
    templates: dict[str, Any],
    region: RegionSpec,
    value: str | None,
) -> Any | None:
    from tft_automation.shared.raster import Raster

    if region.kind in {"digits", "stage"}:
        text = "" if value is None else value
        if region.kind == "stage" and value is not None and "-" in value:
            text = format_stage(value)
        return _digit_strip(layout, templates, text, region.cells)
    template_id = layout.empty_template if value is None or value == "" else value
    grid = templates.get(template_id)
    if not isinstance(grid, Raster):
        return None
    return grid


def _digit_strip(
    layout: LayoutProfile,
    templates: dict[str, Any],
    text: str,
    cells: int,
) -> Any | None:
    from tft_automation.shared.raster import Raster

    if cells < 1 or text == "":
        return None
    padded = text.zfill(cells)[-cells:]
    size = layout.template_size
    strip = Raster("L", (size * cells, size), 0)
    for index, char in enumerate(padded):
        grid = templates.get(f"{layout.digit_prefix}{char}")
        if not isinstance(grid, Raster):
            continue
        strip.paste(grid, (index * size, 0))
    return strip


def _paste(
    image: Any,
    glyph: Any,
    x: int,
    y: int,
    width: int,
    height: int,
    region: RegionSpec,
) -> None:
    from tft_automation.shared.raster import Raster

    if not isinstance(image, Raster) or not isinstance(glyph, Raster):
        return
    if region.kind in {"digits", "stage"} and region.cells > 1:
        cell_w = max(1, width // region.cells)
        for index in range(region.cells):
            cell = glyph.crop(
                (
                    index * glyph.width // region.cells,
                    0,
                    (index + 1) * glyph.width // region.cells,
                    glyph.height,
                )
            )
            image.paste(cell.resize((cell_w, height)), (x + index * cell_w, y))
        return
    image.paste(glyph.resize((width, height)), (x, y))
