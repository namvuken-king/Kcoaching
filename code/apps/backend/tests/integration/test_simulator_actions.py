"""I-01 and I-02. One simulator match through the real action controller."""

from pathlib import Path

import pytest
from tests.fakes.harness import SHORT
from tests.support import CONFIG_DIR

from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import MatchEndReason, SessionEndReason
from tft_automation.shared.stage import compare_stage_labels

pytestmark = pytest.mark.integration

_FAST = dict(SHORT)
_FAST["session.max_matches_per_session"] = 1
_FAST["simulator.fault_injection.enabled"] = False


def _run(tmp_path: Path, overrides: dict[str, object]) -> tuple[object, list[str], object]:
    sink = InMemorySink()
    merged = dict(_FAST)
    merged.update(overrides)
    merged["logging.dir"] = str(tmp_path / "logs")
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides=merged,
        sinks=[sink],
    )
    runtime = build_simulator_runtime(ready, results_dir=tmp_path / "results", sleeper=None)
    record = runtime.manager.start(StartSessionRequest(seeds=(1,)))
    types = [event.type.value for event in sink.snapshot()]
    return record, types, runtime


def test_i01_one_match_records_a_result(tmp_path: Path) -> None:
    record, types, runtime = _run(tmp_path, {})
    assert record.session_end_reason is SessionEndReason.LIMIT_REACHED  # type: ignore[attr-defined]
    assert record.matches_done == 1  # type: ignore[attr-defined]
    _stored, matches = runtime.repository.load_session(record.session_id)  # type: ignore[attr-defined]
    assert len(matches) == 1
    assert matches[0].status == "COMPLETE"
    assert matches[0].match_end_reason in {
        MatchEndReason.SURRENDERED,
        MatchEndReason.ELIMINATED,
        MatchEndReason.VICTORY,
    }
    assert types.index("SESSION_STARTED") < types.index("MATCH_STARTED")
    assert types.index("MATCH_STARTED") < types.index("RESULT_RECORDED")
    assert "SESSION_ENDED" in types
    assert (tmp_path / "test-reports" / f"{record.session_id}.json").is_file()  # type: ignore[attr-defined]


def test_i02_surrender_once_at_stage_3_5(tmp_path: Path) -> None:
    record, types, runtime = _run(tmp_path, {"scenario.surrender_at_stage": "3-5"})
    _stored, matches = runtime.repository.load_session(record.session_id)  # type: ignore[attr-defined]
    match = matches[0]
    assert match.final_stage is not None
    assert compare_stage_labels(match.final_stage, "3-5") <= 0
    if compare_stage_labels(match.final_stage, "3-5") >= 0:
        assert match.match_end_reason is MatchEndReason.SURRENDERED
    expected = 1 if match.match_end_reason is MatchEndReason.SURRENDERED else 0
    assert types.count("SURRENDER_TRIGGERED") == expected
    assert types.count("SURRENDER_TRIGGERED") <= 1
