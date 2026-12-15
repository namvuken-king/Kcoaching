"""Build binary icon templates and prune them to one tft_set.

TODO(OQ-06): patterns are synthetic stand-ins until public icon art is approved.
Old-season ids stay on disk so a hit can be marked weak (R-05) instead of
being matched to a current champion. ``prune_templates`` still reports them dropped.
"""

import hashlib
from pathlib import Path
from typing import Any

from tft_automation.data_catalog.prune import PruneManifest, prune_templates
from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.game_state_recognition.layout import LayoutProfile


def sync_templates(catalog: LocalCatalog, dest: Path, layout: LayoutProfile) -> PruneManifest:
    """Write structural, catalog, and old-season templates. Delete anything else."""
    dest.mkdir(parents=True, exist_ok=True)
    catalog_ids = (
        *catalog.champion_ids(),
        *catalog.item_ids(),
        *catalog.augment_ids(),
    )
    manifest = prune_templates(catalog, catalog_ids)
    keep = set(manifest.kept)
    keep.update(catalog.old_season_classes())
    keep.add(layout.empty_template)
    keep.update(layout.groups.get("phase", ()))
    keep.update(layout.groups.get("flag", ()))
    for index in range(layout.digit_count):
        keep.add(f"{layout.digit_prefix}{index}")
    for template_id in sorted(keep):
        _write(dest / f"{template_id}.png", _pattern(template_id, layout.template_size))
    for path in dest.glob("*.png"):
        if path.stem not in keep:
            path.unlink()
    return manifest


def load_templates(directory: Path) -> dict[str, Any]:
    """Load grayscale templates keyed by file stem."""
    from tft_automation.shared.raster import load_image

    found: dict[str, Any] = {}
    if not directory.is_dir():
        return found
    for path in sorted(directory.glob("*.png")):
        found[path.stem] = load_image(path).convert("L")
    return found


def _pattern(key: str, size: int) -> Any:
    from tft_automation.shared.raster import Raster

    digest = hashlib.sha256(key.encode("utf-8")).digest()
    bits: list[int] = []
    block = digest
    while len(bits) < size * size:
        block = hashlib.sha256(block).digest()
        for byte in block:
            bits.append(255 if byte & 1 else 0)
            bits.append(255 if byte & 2 else 0)
            bits.append(255 if byte & 4 else 0)
            bits.append(255 if byte & 8 else 0)
    image = Raster("L", (size, size))
    image.data[:] = bytes(bits[: size * size])
    image.data[0:size] = bytes(size)
    image.data[(size - 1) * size : size * size] = bytes([255]) * size
    for column in range(size):
        flag = digest[column % len(digest)] & (1 << (column % 8))
        image.data[size + column] = 255 if flag else 0
    return image


def _write(path: Path, grid: Any) -> None:
    grid.save(path)
