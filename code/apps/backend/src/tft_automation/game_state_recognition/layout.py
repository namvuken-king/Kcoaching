"""LayoutProfile: 1080p rects scaled by height/1080, with optional learned anchors.

TODO(OQ-06): coordinates ship as an illustrative profile, not a measured client.
"""

import json
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import Field

from tft_automation.shared.enums import ErrorClass, ErrorCode
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.base import ApiModel

RegionKind = Literal["digits", "stage", "icon", "mask"]


class RegionSpec(ApiModel):
    name: str = Field(min_length=1)
    x: int = 0
    y: int = 0
    w: int = Field(gt=0)
    h: int = Field(gt=0)
    kind: RegionKind
    cells: int = Field(default=1, ge=1)
    group: str = ""
    center: bool = False
    dx_h: float = 0.0


class LayoutProfile:
    """Normalized rects plus the template naming rules stored beside them."""

    def __init__(
        self,
        *,
        path: Path,
        normalized_width: int,
        normalized_height: int,
        template_size: int,
        digit_count: int,
        digit_prefix: str,
        empty_template: str,
        stage_from_level: dict[str, str],
        groups: dict[str, tuple[str, ...]],
        regions: tuple[RegionSpec, ...],
    ) -> None:
        self.path = path
        self.normalized_width = normalized_width
        self.normalized_height = normalized_height
        self.template_size = template_size
        self.digit_count = digit_count
        self.digit_prefix = digit_prefix
        self.empty_template = empty_template
        self.stage_from_level = dict(stage_from_level)
        self.groups = dict(groups)
        self.regions = regions
        self._by_name = {region.name: region for region in regions}
        self.anchors: dict[str, tuple[float, float]] = {}

    def region(self, name: str) -> RegionSpec | None:
        return self._by_name.get(name)

    def names(self, *, readable: bool = False) -> tuple[str, ...]:
        if not readable:
            return tuple(region.name for region in self.regions)
        return tuple(region.name for region in self.regions if region.kind != "mask")

    def scaled_box(
        self,
        region: RegionSpec,
        frame_width: int,
        frame_height: int,
    ) -> tuple[int, int, int, int]:
        """Map a 1080p rect onto this frame. Center regions use ``dx_h`` from YAML."""
        scale = frame_height / self.normalized_height
        dx, dy = self.anchors.get(region.name, (0.0, 0.0))
        if region.center:
            origin_x = frame_width / 2 + region.dx_h * frame_height
        else:
            origin_x = region.x * scale
        x = round(origin_x + dx * scale)
        y = round(region.y * scale + dy * scale)
        width = max(1, round(region.w * scale))
        height = max(1, round(region.h * scale))
        return x, y, width, height

    def name_box(self) -> tuple[int, int, int, int] | None:
        region = self.region("player_name")
        if region is None:
            return None
        return region.x, region.y, region.w, region.h


def load_layout(path: Path) -> LayoutProfile:
    """Load one profile YAML. A bad file is ``CFG_INVALID``."""
    if not path.is_file():
        raise _bad(f"layout profile is missing: {path}")
    loaded: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise _bad("layout profile must be a mapping")
    regions_raw = loaded.get("regions")
    if not isinstance(regions_raw, dict) or not regions_raw:
        raise _bad("layout profile needs regions")
    regions: list[RegionSpec] = []
    for name, body in regions_raw.items():
        if not isinstance(name, str) or not isinstance(body, dict):
            raise _bad("each region needs a name and a mapping")
        payload = dict(body)
        payload["name"] = name
        regions.append(RegionSpec.model_validate(payload))
    groups = _groups(loaded.get("groups"))
    return LayoutProfile(
        path=path,
        normalized_width=_positive(loaded, "normalized_width"),
        normalized_height=_positive(loaded, "normalized_height"),
        template_size=_positive(loaded, "template_size"),
        digit_count=_positive(loaded, "digit_count"),
        digit_prefix=_text(loaded, "digit_prefix"),
        empty_template=_text(loaded, "empty_template"),
        stage_from_level=_stage_table(loaded.get("stage_from_level")),
        groups=groups,
        regions=tuple(regions),
    )


def load_anchors(path: Path) -> dict[str, tuple[float, float]]:
    """Read learned offsets. A missing file means the YAML defaults."""
    if not path.is_file():
        return {}
    try:
        payload: Any = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise _bad(f"anchor file is not json: {path}") from exc
    regions = payload.get("regions") if isinstance(payload, dict) else None
    if not isinstance(regions, dict):
        raise _bad("anchor file needs a regions object")
    found: dict[str, tuple[float, float]] = {}
    for name, body in regions.items():
        if not isinstance(name, str) or not isinstance(body, dict):
            continue
        found[name] = (_number(body.get("dx")), _number(body.get("dy")))
    return found


def write_default_anchors(path: Path, names: tuple[str, ...]) -> None:
    """Create a zero-offset anchor file when learning is on and none exists."""
    if path.is_file():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {"regions": {name: {"dx": 0, "dy": 0} for name in names}}
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")


def _groups(raw: Any) -> dict[str, tuple[str, ...]]:
    if not isinstance(raw, dict):
        raise _bad("layout groups must be a mapping")
    groups: dict[str, tuple[str, ...]] = {}
    for name, values in raw.items():
        if not isinstance(name, str) or not isinstance(values, list):
            raise _bad("each layout group is a list of template ids")
        groups[name] = tuple(str(item) for item in values)
    return groups


def _stage_table(raw: Any) -> dict[str, str]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise _bad("stage_from_level must be a mapping")
    table: dict[str, str] = {}
    for key, value in raw.items():
        table[str(key)] = str(value)
    return table


def _positive(raw: dict[str, Any], key: str) -> int:
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise _bad(f"layout {key} must be a positive int")
    return value


def _text(raw: dict[str, Any], key: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or value == "":
        raise _bad(f"layout {key} must be a non-empty string")
    return value


def _number(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return 0.0
    return float(value)


def _bad(message: str) -> TftError:
    return TftError(
        ErrorCode.CFG_INVALID,
        ErrorClass.FATAL,
        {"rules": ["SCHEMA"], "message": message},
        message=message,
    )
