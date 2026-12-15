"""Load a frame PNG and crop a rectangle. Empty paths yield no pixels."""

from pathlib import Path
from typing import Any

from tft_automation.shared.contracts.observation import Frame
from tft_automation.shared.raster import Raster, load_image


def load_frame_pixels(frame: Frame) -> Raster | None:
    """Read ``frame.data_ref`` as a grayscale raster, or None when it cannot be read."""
    if frame.data_ref is None or frame.data_ref == "":
        return None
    path = Path(frame.data_ref)
    if not path.is_file():
        return None
    try:
        return load_image(path).convert("L")
    except (OSError, ValueError):
        return None


def resize_nearest(crop: Any, width: int, height: int) -> Raster:
    """Nearest-neighbor resize so a painted template scales back to itself."""
    if width < 1 or height < 1:
        return Raster("L", (1, 1))
    if isinstance(crop, Raster):
        resized = crop.resize((width, height))
        return resized if resized.mode == "L" else resized.convert("L")
    return Raster("L", (width, height))


def crop_box(pixels: Any, box: tuple[int, int, int, int]) -> Raster:
    """Return the rectangle, or a 1x1 zero crop when it misses the image."""
    x, y, width, height = box
    if not isinstance(pixels, Raster):
        return Raster("L", (1, 1))
    cropped = pixels.crop((x, y, x + width, y + height))
    if cropped.width < 1 or cropped.height < 1:
        return Raster("L", (1, 1))
    return cropped if cropped.mode == "L" else cropped.convert("L")
