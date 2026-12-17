"""ReplayAdapter is read-only. It has no execute and no start_match (S-03)."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from tft_automation.adapters.replay.playback import state_from_label
from tft_automation.app_logging.logger import EventLogger
from tft_automation.config.schema_app import AppConfig
from tft_automation.data_catalog.reader import LocalCatalog
from tft_automation.shared.contracts.observation import (
    Frame,
    FrameObservation,
    ScanPlan,
    StateObservation,
)
from tft_automation.shared.contracts.protocols import FrameSink
from tft_automation.shared.contracts.wiring import AdapterContext
from tft_automation.shared.enums import ErrorCode, Level, Mode
from tft_automation.shared.errors import TftError, error_class_for
from tft_automation.shared.event_types import EventType
from tft_automation.shared.models.labels import LabelRecord, parse_label_line

_IMAGES = {".png", ".jpg", ".jpeg", ".webp"}
_VIDEO = {".mp4", ".avi", ".webm"}


class _Life:
    def __init__(self) -> None:
        self._pending: list[str] = []

    def push(self, name: str) -> None:
        self._pending.append(name)

    def poll(self) -> tuple[str, ...]:
        found = tuple(self._pending)
        self._pending.clear()
        return found


class ReplayAdapter:
    """Walk a dataset directory. Bad clips are skipped and logged (F-14)."""

    adapter_type = Mode.REPLAY

    def __init__(
        self,
        config: AppConfig,
        code_root: Path,
        *,
        logger: EventLogger | None = None,
        sleeper: Callable[[float], None] | None = None,
        catalog: LocalCatalog | None = None,
        sink: FrameSink | None = None,
    ) -> None:
        self._config = config
        self._root = code_root
        self._logger = logger
        self._sleep = sleeper or _no_sleep
        self._catalog = catalog
        self._sink = sink
        self._life = _Life()
        self.unreadable: list[str] = []
        self._labels: dict[str, LabelRecord] = {}
        self._order: list[Path] = []
        self._cursor = 0
        self._interval_ms = 0
        self._session_id = "replay"
        self._opened = False
        self._last: FrameObservation | StateObservation | None = None
        self._tick = 0
        self._exhausted = False

    @property
    def dataset_exhausted(self) -> bool:
        """True after the last readable frame was consumed (CLIP_END path)."""
        return self._exhausted

    def open(self, ctx: AdapterContext) -> None:
        dataset = _resolve(self._root, self._config.replay.dataset_dir)
        if not dataset.is_dir():
            raise _missing(dataset)
        label_path = dataset / "labels.jsonl"
        if self._config.replay.require_labels and not label_path.is_file():
            raise _missing(label_path)
        self._labels = _read_labels(label_path)
        self._interval_ms = _interval(dataset / "meta.json")
        self._order = _media(dataset)
        if not self._order:
            raise _missing(dataset)
        self._cursor = 0
        self._tick = 0
        self._exhausted = False
        self._session_id = ctx.session_id
        self._opened = True
        self._last = None
        self.unreadable.clear()
        self._life.push("MATCH_FOUND")

    def observe(self, plan: ScanPlan | None = None) -> FrameObservation | StateObservation:
        del plan
        if not self._opened:
            raise TftError(
                ErrorCode.ADAPTER_UNAVAILABLE,
                error_class_for(ErrorCode.ADAPTER_UNAVAILABLE),
                {},
                message="replay dataset is not open",
            )
        self._sleep((self._interval_ms / 1000.0) / self._config.replay.speed)
        while self._cursor < len(self._order):
            path = self._order[self._cursor]
            self._cursor += 1
            observed = self._one(path)
            if observed is None:
                continue
            self._last = observed
            return observed
        self._mark_exhausted()
        if self._last is not None:
            return self._last
        raise TftError(
            ErrorCode.CLIP_UNREADABLE,
            error_class_for(ErrorCode.CLIP_UNREADABLE),
            {"reason": "no readable frame"},
            message="replay clip is unreadable",
        )

    def match_lifecycle(self) -> _Life:
        return self._life

    def close(self) -> None:
        self._opened = False

    def _mark_exhausted(self) -> None:
        if self._exhausted:
            return
        self._exhausted = True
        self._life.push("MATCH_ENDED")
        if self._logger is None:
            return
        self._logger.emit(
            EventType.MATCH_ENDED,
            {
                "reason": "dataset_exhausted",
                "frames": self._tick,
                "match_end_reason": "CLIP_END",
            },
            level=Level.INFO,
        )

    def _one(self, path: Path) -> FrameObservation | StateObservation | None:
        if path.suffix.lower() in _VIDEO:
            self._skip(path.name, "video_stub")
            return None
        record = self._labels.get(path.stem)
        if self._config.replay.require_labels and record is None:
            self._skip(path.name, "missing_label")
            return None
        if not _readable_image(path):
            self._skip(path.name, "unreadable")
            return None
        self._tick += 1
        if self._config.replay.playback == "labeled_state" and record is not None:
            state = state_from_label(
                record.labeled_state,
                session_id=self._session_id,
                match_id=path.stem,
                tick=self._tick,
                ts="2026-01-01T00:00:00+00:00",
                frame_id=path.stem,
                catalog=self._catalog,
            )
            return StateObservation(kind="state", state=state)
        frame = _frame(path)
        if self._sink is not None:
            self._sink.write_frame(frame)
        return FrameObservation(kind="frame", frame=frame)

    def _skip(self, name: str, reason: str) -> None:
        self.unreadable.append(name)
        if self._logger is None:
            return
        self._logger.emit(
            EventType.ERROR_RAISED,
            {"error_code": ErrorCode.CLIP_UNREADABLE.value, "clip": name, "reason": reason},
            level=Level.WARN,
        )


def _media(dataset: Path) -> list[Path]:
    found = [
        path
        for path in dataset.iterdir()
        if path.is_file() and path.suffix.lower() in _IMAGES | _VIDEO
    ]
    return sorted(found, key=lambda path: path.name)


def _read_labels(path: Path) -> dict[str, LabelRecord]:
    if not path.is_file():
        return {}
    found: dict[str, LabelRecord] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            record = parse_label_line(line)
            found[record.frame_id] = record
    return found


def _interval(path: Path) -> int:
    if not path.is_file():
        return 0
    try:
        payload: Any = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return 0
    value = payload.get("frame_interval_ms") if isinstance(payload, dict) else None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return value


def _readable_image(path: Path) -> bool:
    from tft_automation.shared.raster import load_image

    try:
        load_image(path)
    except (OSError, ValueError):
        return False
    return True


def _frame(path: Path) -> Frame:
    from tft_automation.shared.raster import load_image

    image = load_image(path)
    return Frame(
        frame_id=path.stem,
        ts="2026-01-01T00:00:00+00:00",
        width=image.width,
        height=image.height,
        data_ref=str(path),
    )


def _resolve(root: Path, configured: str) -> Path:
    path = Path(configured)
    if path.is_absolute():
        return path
    return root / path


def _missing(path: Path) -> TftError:
    return TftError(
        ErrorCode.DATASET_NOT_FOUND,
        error_class_for(ErrorCode.DATASET_NOT_FOUND),
        {"path": str(path)},
        message=f"replay dataset not found: {path}",
    )


def _no_sleep(_seconds: float) -> None:
    return None
