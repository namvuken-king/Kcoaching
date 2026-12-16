"""Atomic, idempotent MatchResult storage and the pending folder."""

from pathlib import Path

import pytest

from tft_automation.reporting.repository import ResultRepository
from tft_automation.shared.enums import (
    EnvironmentName,
    ErrorCode,
    MatchEndReason,
    Mode,
    PolicyProfile,
    SessionEndReason,
    SessionState,
)
from tft_automation.shared.errors import TftError
from tft_automation.shared.models.results import MatchResult
from tft_automation.shared.models.session import SessionRecord

pytestmark = pytest.mark.unit


def _result(match_id: str = "m1") -> MatchResult:
    return MatchResult(
        match_id=match_id,
        session_id="s1",
        index=1,
        mode=Mode.SIMULATOR,
        seed=3,
        started_at="2026-01-01T00:00:00+00:00",
        ended_at="2026-01-01T00:00:02+00:00",
        duration_s=2,
        status="COMPLETE",
        match_end_reason=MatchEndReason.ELIMINATED,
        placement=8,
    )


def _record() -> SessionRecord:
    return SessionRecord(
        session_id="s1",
        environment=EnvironmentName.TEST,
        adapter_type=Mode.SIMULATOR,
        policy_profile=PolicyProfile.STUDY_ONLY,
        config_hash="abc",
        scenario_id="default",
        tft_set="fixture_mini",
        max_matches=1,
        advise_limit=None,
        advised_matches=0,
        started_at="2026-01-01T00:00:00+00:00",
        ended_at="2026-01-01T00:00:03+00:00",
        state=SessionState.SESSION_END,
        session_end_reason=SessionEndReason.LIMIT_REACHED,
        matches_done=1,
        match_ids=("m1",),
    )


def test_save_is_atomic_and_idempotent(tmp_path: Path) -> None:
    repository = ResultRepository(tmp_path, write_retries=2)
    repository.save_match_result(_result())
    first = (tmp_path / "matches" / "m1.json").read_text(encoding="utf-8")
    # Same match_id, different payload: first write wins (idempotent by id).
    changed = _result().model_copy(update={"placement": 1})
    repository.save_match_result(changed)
    assert (tmp_path / "matches" / "m1.json").read_text(encoding="utf-8") == first
    repository.save_session_record(_record())
    stored, matches = repository.load_session("s1")
    assert stored.session_id == "s1"
    assert matches[0].placement == 8
    assert list(tmp_path.rglob("*.tmp")) == []
    assert (tmp_path / "matches" / "m1.json").is_file()


def test_failed_replace_leaves_no_partial_dest(tmp_path: Path) -> None:
    def boom(src: Path, dest: Path) -> None:
        del src, dest
        raise OSError("interrupted")

    repository = ResultRepository(tmp_path, write_retries=0, replace=boom)
    with pytest.raises(TftError) as caught:
        repository.save_match_result(_result())
    assert caught.value.code is ErrorCode.STORAGE_WRITE_FAILED
    assert not (tmp_path / "matches" / "m1.json").exists()
    assert list(tmp_path.rglob("*.tmp")) == []
    pending = tmp_path / "pending" / "m1.json"
    assert pending.is_file()
    assert MatchResult.model_validate_json(pending.read_text(encoding="utf-8")).placement == 8


def test_failed_replace_retries_then_succeeds(tmp_path: Path) -> None:
    calls = {"n": 0}

    def flaky(src: Path, dest: Path) -> None:
        calls["n"] += 1
        if calls["n"] < 3:
            raise OSError("busy")
        dest.write_bytes(src.read_bytes())

    repository = ResultRepository(tmp_path, write_retries=3, replace=flaky)
    repository.save_match_result(_result())
    assert (tmp_path / "matches" / "m1.json").is_file()
    assert not (tmp_path / "pending" / "m1.json").exists()
    assert calls["n"] == 3


def test_exhausted_writes_pending_and_raises(tmp_path: Path) -> None:
    def fail(src: Path, dest: Path) -> None:
        del src, dest
        raise OSError("disk")

    repository = ResultRepository(tmp_path, write_retries=1, replace=fail)
    with pytest.raises(TftError) as caught:
        repository.save_match_result(_result())
    assert caught.value.code is ErrorCode.STORAGE_WRITE_FAILED
    pending = tmp_path / "pending" / "m1.json"
    assert pending.is_file()
    assert "ELIMINATED" in pending.read_text(encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        repository.load_session("missing")
