"""Opt-in local frame sink. Default off. TODO(OQ-17)."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from tft_automation.app_logging.logger import EventLogger
from tft_automation.config.schema_ops import ClipRecorderConfig, PrivacyConfig
from tft_automation.shared.contracts.observation import Frame
from tft_automation.shared.enums import Level
from tft_automation.shared.event_types import EventType


class ClipRecorder:
    """Write a png sequence only when the recorder and privacy flags are both on."""

    def __init__(
        self,
        clip: ClipRecorderConfig,
        privacy: PrivacyConfig,
        *,
        code_root: Path,
        logger: EventLogger | None = None,
        name_box: tuple[int, int, int, int] | None = None,
        normalized_height: int = 0,
        clock: datetime | None = None,
    ) -> None:
        self._clip = clip
        self._privacy = privacy
        self._root = _resolve(code_root, privacy.recordings_dir)
        self._logger = logger
        self._name_box = name_box
        self._normalized_height = normalized_height
        self._clock = clock or datetime.now(UTC)
        self._active = False
        self.stopped_for_disk = False
        self._clip_id = "clip"

    @property
    def enabled(self) -> bool:
        return self._clip.enabled and self._privacy.store_frames

    def write_frame(self, frame: Frame) -> None:
        if not self.enabled or self._clip.format != "png_sequence" or self.stopped_for_disk:
            return
        if frame.data_ref is None:
            return
        source = Path(frame.data_ref)
        if not source.is_file():
            return
        if self._over_budget():
            self._stop_disk()
            return
        dest_dir = self._root / self._clip_id
        dest_dir.mkdir(parents=True, exist_ok=True)
        if not self._active:
            self._active = True
            _write_meta(dest_dir, frame)
            self._emit(EventType.CLIP_RECORDING_STARTED, {"clip_id": self._clip_id})
        target = dest_dir / f"{frame.frame_id}.png"
        _save(
            source,
            target,
            frame,
            self._name_box,
            self._normalized_height,
            self._privacy.mask_player_names,
        )

    def cleanup(self, now: datetime | None = None) -> tuple[Path, ...]:
        """Delete clip directories older than privacy.retention_days."""
        moment = self._clock if now is None else now
        if not self._root.is_dir() or self._privacy.retention_days < 0:
            return ()
        cutoff = moment - timedelta(days=self._privacy.retention_days)
        removed: list[Path] = []
        for path in self._root.iterdir():
            if not path.is_dir():
                continue
            modified = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
            if modified < cutoff:
                _remove_tree(path)
                removed.append(path)
        return tuple(removed)

    def close(self) -> None:
        if self._active:
            self._emit(EventType.CLIP_RECORDING_STOPPED, {"clip_id": self._clip_id})
        self._active = False

    def _over_budget(self) -> bool:
        limit = self._clip.max_disk_mb * 1024 * 1024
        return _dir_size(self._root) >= limit

    def _stop_disk(self) -> None:
        self.stopped_for_disk = True
        self._emit(
            EventType.CLIP_RECORDING_STOPPED,
            {"clip_id": self._clip_id, "reason": "max_disk_mb"},
            level=Level.WARN,
        )

    def _emit(
        self,
        event_type: EventType,
        payload: dict[str, object],
        level: Level = Level.INFO,
    ) -> None:
        if self._logger is None:
            return
        self._logger.emit(event_type, payload, level=level)


def _save(
    source: Path,
    target: Path,
    frame: Frame,
    name_box: tuple[int, int, int, int] | None,
    normalized_height: int,
    mask: bool,
) -> None:
    from tft_automation.shared.raster import Raster, load_image

    image = load_image(source).convert("RGB")
    if mask and name_box is not None and normalized_height > 0:
        scale = frame.height / normalized_height
        x, y, width, height = name_box
        box = (
            round(x * scale),
            round(y * scale),
            round((x + width) * scale),
            round((y + height) * scale),
        )
        crop = image.crop(box)
        blank = Raster("RGB", crop.size, (0, 0, 0))
        image.paste(blank, (box[0], box[1]))
    image.save(target)


def _write_meta(dest: Path, frame: Frame) -> None:
    meta = {"frame_width": frame.width, "frame_height": frame.height, "format": "png_sequence"}
    (dest / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")


def _dir_size(path: Path) -> int:
    if not path.is_dir():
        return 0
    total = 0
    for item in path.rglob("*"):
        if item.is_file():
            total += item.stat().st_size
    return total


def _remove_tree(path: Path) -> None:
    for item in sorted(path.rglob("*"), reverse=True):
        if item.is_file():
            item.unlink()
        elif item.is_dir():
            item.rmdir()
    path.rmdir()


def _resolve(root: Path, configured: str) -> Path:
    path = Path(configured)
    if path.is_absolute():
        return path
    return root / path
