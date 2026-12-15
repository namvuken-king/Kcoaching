"""E-01 and the lighter E-03, E-07, and E-08 slices on the accelerated simulator."""

from pathlib import Path

import pytest
from tests.fakes.harness import SHORT
from tests.support import CONFIG_DIR

from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import ActionType, MatchEndReason, SessionEndReason
from tft_automation.shared.models.results import MatchResult
from tft_automation.shared.models.session import SessionRecord
from tft_automation.shared.stage import compare_stage_labels

pytestmark = pytest.mark.e2e

_AUGMENT_ROUNDS = ("2-1", "3-2")


def _session(
    tmp_path: Path,
    *,
    matches: int,
    seeds: tuple[int, ...],
    extra: dict[str, object] | None = None,
) -> tuple[SessionRecord, tuple[MatchResult, ...], list[str], Path]:
    sink = InMemorySink()
    overrides = dict(SHORT)
    overrides["session.max_matches_per_session"] = matches
    overrides["simulator.fault_injection.enabled"] = False
    overrides["logging.dir"] = str(tmp_path / "logs")
    if extra:
        overrides.update(extra)
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides=overrides,
        sinks=[sink],
    )
    runtime = build_simulator_runtime(ready, results_dir=tmp_path / "results", sleeper=None)
    record = runtime.manager.start(StartSessionRequest(seeds=seeds))
    _stored, rows = runtime.repository.load_session(record.session_id)
    for event in sink.snapshot():
        assert event.payload.get("error_class") != "FATAL", event.payload
    types = [event.type.value for event in sink.snapshot()]
    return record, rows, types, tmp_path / "test-reports"


def _comparable(match: MatchResult) -> dict[str, object]:
    payload = match.model_dump(mode="json")
    for key in ("started_at", "ended_at", "session_id", "match_id"):
        payload.pop(key, None)
    return payload


def test_e01_twenty_matches(tmp_path: Path) -> None:
    seeds = tuple(range(1, 21))
    record, rows, types, reports = _session(tmp_path, matches=20, seeds=seeds)
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED
    assert len(rows) == 20
    assert record.matches_done == 20
    reasons = {item.match_end_reason for item in rows}
    assert reasons <= {MatchEndReason.SURRENDERED, MatchEndReason.ELIMINATED}
    assert "RECOVERY_EXHAUSTED" not in types
    for match in rows:
        assert match.final_stage is not None
        assert compare_stage_labels(match.final_stage, "3-5") <= 0
        if compare_stage_labels(match.final_stage, "3-5") >= 0:
            assert match.match_end_reason is MatchEndReason.SURRENDERED
        needed = sum(
            1 for stage in _AUGMENT_ROUNDS if compare_stage_labels(match.final_stage, stage) > 0
        )
        assert len(match.augments_chosen) >= needed
        acted = match.actions.get(ActionType.BUY_CHAMPION, 0) + match.actions.get(
            ActionType.PLACE_UNIT, 0
        )
        if compare_stage_labels(match.final_stage, "1-3") >= 0:
            assert acted >= 1, match.model_dump(mode="json")
    session_id = record.session_id
    for suffix in ("json", "md", "html"):
        assert (reports / f"{session_id}.{suffix}").is_file()


def test_e03_twenty_matches_repeat(tmp_path: Path) -> None:
    seeds = tuple(range(1, 21))
    first = _session(tmp_path / "a", matches=20, seeds=seeds)[1]
    second = _session(tmp_path / "b", matches=20, seeds=seeds)[1]
    assert len(first) == 20
    assert [_comparable(item) for item in first] == [_comparable(item) for item in second]


def test_e07_without_surrender(tmp_path: Path) -> None:
    record, rows, types, _reports = _session(
        tmp_path,
        matches=1,
        seeds=(1,),
        extra={"scenario.surrender_at_stage": None},
    )
    assert record.matches_done == 1
    assert rows[0].match_end_reason in {MatchEndReason.ELIMINATED, MatchEndReason.VICTORY}
    assert "SURRENDER_TRIGGERED" not in types


def test_e08_surrender_stage_is_not_hardcoded(tmp_path: Path) -> None:
    _record, rows, types, _reports = _session(
        tmp_path,
        matches=1,
        seeds=(4,),
        extra={"scenario.surrender_at_stage": "2-1"},
    )
    match = rows[0]
    assert match.match_end_reason is MatchEndReason.SURRENDERED
    assert match.final_stage is not None
    assert compare_stage_labels(match.final_stage, "2-1") >= 0
    assert compare_stage_labels(match.final_stage, "3-5") < 0
    assert types.count("SURRENDER_TRIGGERED") == 1
