"""Atomic MatchResult and SessionRecord storage."""

import os
from collections.abc import Callable
from pathlib import Path

from tft_automation.shared.enums import ErrorClass, ErrorCode
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.results import MatchResult
from tft_automation.shared.models.session import SessionRecord


class ResultRepository:
    """tmp + rename. Match writes are idempotent by match_id. Failures land in pending/."""

    def __init__(
        self,
        results_dir: Path,
        *,
        write_retries: int,
        replace: Callable[[Path, Path], None] | None = None,
    ) -> None:
        self._root = results_dir
        self._matches = results_dir / "matches"
        self._sessions = results_dir / "sessions"
        self._pending = results_dir / "pending"
        self._retries = write_retries
        self._replace = os.replace if replace is None else replace

    @property
    def root(self) -> Path:
        return self._root

    def save_match_result(self, result: MatchResult) -> None:
        dest = self._matches / f"{result.match_id}.json"
        if dest.is_file():
            return
        self._commit(dest, result.model_dump_json().encode("utf-8"), result.match_id)

    def save_session_record(self, record: SessionRecord) -> None:
        dest = self._sessions / f"{record.session_id}.json"
        self._commit(dest, record.model_dump_json().encode("utf-8"), record.session_id)

    def load_session(self, session_id: str) -> tuple[SessionRecord, tuple[MatchResult, ...]]:
        path = self._sessions / f"{session_id}.json"
        if not path.is_file():
            raise FileNotFoundError(session_id)
        record = SessionRecord.model_validate_json(path.read_text(encoding="utf-8"))
        matches = tuple(self._load_match(match_id) for match_id in record.match_ids)
        return record, matches

    def _commit(self, dest: Path, payload: bytes, key: str) -> None:
        last = "write failed"
        for _ in range(self._retries + 1):
            try:
                _atomic(dest, payload, self._replace)
            except OSError as exc:
                last = str(exc)
                self._write_pending(key, payload)
                continue
            pending = self._pending / f"{key}.json"
            pending.unlink(missing_ok=True)
            return
        raise TftError(
            ErrorCode.STORAGE_WRITE_FAILED,
            ErrorClass.FATAL,
            {"key": key, "error": last},
            message=f"storage write failed for {key}",
        )

    def _write_pending(self, key: str, payload: bytes) -> None:
        self._pending.mkdir(parents=True, exist_ok=True)
        (self._pending / f"{key}.json").write_bytes(payload)

    def _load_match(self, match_id: str) -> MatchResult:
        path = self._matches / f"{match_id}.json"
        if not path.is_file():
            path = self._pending / f"{match_id}.json"
        if not path.is_file():
            raise FileNotFoundError(match_id)
        return MatchResult.model_validate_json(path.read_text(encoding="utf-8"))


def _atomic(dest: Path, payload: bytes, replace: Callable[[Path, Path], None]) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    tmp.write_bytes(payload)
    try:
        replace(tmp, dest)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise
