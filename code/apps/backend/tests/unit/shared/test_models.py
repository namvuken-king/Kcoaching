"""Schema 2 models, including ADVISE_LIMIT on SessionRecord."""

import pytest
from pydantic import ValidationError

from tft_automation.shared.constants import SCHEMA_VERSION
from tft_automation.shared.contracts.catalog import EconomyRules
from tft_automation.shared.contracts.observation import (
    ClientInfo,
    ClientRect,
    Frame,
    FrameObservation,
    ScanPlan,
    StateObservation,
)
from tft_automation.shared.contracts.wiring import (
    AdapterContext,
    Capabilities,
    DecisionParams,
    DecisionResult,
    Diagnostic,
    MatchHandle,
    OverlayWiring,
    ScenarioDirective,
    StartSessionRequest,
)
from tft_automation.shared.enums import (
    ActionType,
    AdvisorFeature,
    EnvironmentName,
    ErrorCode,
    MatchEndReason,
    MilestoneKind,
    Mode,
    Phase,
    PolicyProfile,
    SessionEndReason,
    SessionState,
    SourceModule,
)
from tft_automation.shared.models.actions import ActionIntent, ActionResult, Suggestion
from tft_automation.shared.models.event import Event
from tft_automation.shared.models.game_state import GameState, StageView, decision_content
from tft_automation.shared.models.results import MatchResult, RoundMilestone
from tft_automation.shared.models.session import ErrorInfo, SessionRecord, StopInfo
from tft_automation.shared.models.units import BenchSlot, CarouselOption, ItemChoice, ShopSlot

pytestmark = pytest.mark.unit


def _session(**updates: object) -> SessionRecord:
    payload: dict[str, object] = {
        "session_id": "s",
        "environment": EnvironmentName.DEV,
        "adapter_type": Mode.SIMULATOR,
        "policy_profile": PolicyProfile.STUDY_ONLY,
        "enabled_features": (AdvisorFeature.STATIC_REFERENCE,),
        "config_hash": "abc",
        "scenario_id": "default",
        "tft_set": "fixture_mini",
        "max_matches": 3,
        "advise_limit": None,
        "advised_matches": 0,
        "started_at": "2026-01-01T00:00:00Z",
        "state": SessionState.SESSION_END,
        "matches_done": 1,
    }
    payload.update(updates)
    return SessionRecord.model_validate(payload)


def test_session_advise_limit_is_explicit() -> None:
    ended = _session(
        adapter_type=Mode.LIVE_ADVISOR,
        max_matches=None,
        advise_limit=2,
        advised_matches=2,
        session_end_reason=SessionEndReason.ADVISE_LIMIT,
    )
    assert ended.session_end_reason is SessionEndReason.ADVISE_LIMIT
    assert ended.schema_version == SCHEMA_VERSION
    with pytest.raises(ValidationError):
        _session(session_end_reason=SessionEndReason.ADVISE_LIMIT, advise_limit=None)
    with pytest.raises(ValidationError):
        _session(adapter_type=Mode.LIVE_ADVISOR, max_matches=3)


def test_match_result_timeline_and_stage_view() -> None:
    milestone = RoundMilestone(
        stage="3-5",
        kind=MilestoneKind.SURRENDER,
        tick=4,
        ts="2026-01-01T00:00:00Z",
    )
    result = MatchResult(
        match_id="m",
        session_id="s",
        index=1,
        mode=Mode.SIMULATOR,
        started_at="2026-01-01T00:00:00Z",
        ended_at="2026-01-01T00:01:00Z",
        duration_s=60,
        status="COMPLETE",
        match_end_reason=MatchEndReason.SURRENDERED,
        actions={ActionType.SURRENDER: 1},
        timeline=(milestone,),
    )
    assert result.timeline[0].kind is MilestoneKind.SURRENDER
    stage = StageView(stage=3, round=5, label="3-5")
    assert stage.label == "3-5"
    with pytest.raises(ValidationError):
        StageView(stage=3, round=5, label="3-6")


def test_intent_suggestion_and_event() -> None:
    intent = ActionIntent(
        intent_id="i",
        params={"type": ActionType.NOOP, "reason_code": "FIELD_WEAK"},
        source_module=SourceModule.ITEM_MANAGEMENT,
        priority=1,
        created_tick=1,
        expires_tick=2,
        based_on_state_hash="abc",
        reason_code="FIELD_WEAK",
    )
    result = ActionResult(
        intent_id="i", status="REJECTED", error_code=ErrorCode.INTENT_REJECTED_STALE
    )
    suggestion = Suggestion(
        suggestion_id="sg",
        intent_id="i",
        feature=AdvisorFeature.SHOP_MARKS,
        kind="ACTION",
        message_key="shop.buy",
        params={"slot": 1},
        target=("dashboard",),
        ttl_ms=1000,
        based_on_state_hash="abc",
    )
    event = Event(
        event_id="01ARZ3NDEKTSV4RRFFQ69G5FAV",
        ts="2026-01-01T00:00:00Z",
        module="test",
        level="INFO",
        type="ADVISE_LIMIT_REACHED",
    )
    assert intent.params.type is ActionType.NOOP
    assert result.error_code is ErrorCode.INTENT_REJECTED_STALE
    assert suggestion.params["slot"] == 1
    assert event.type.value == "ADVISE_LIMIT_REACHED"


def test_decision_content_drops_volatile_keys() -> None:
    state = GameState(
        source=Mode.SIMULATOR,
        session_id="s",
        match_id="m",
        tick=3,
        ts="t",
        phase=Phase.CAROUSEL,
        carousel_options=(CarouselOption(index=0, champion_id="c"),),
        item_choices=(ItemChoice(index=0, item_id="item"),),
        shop=(ShopSlot(slot=0, champion_id="c", cost=1),),
        bench=(None,),
    )
    content = decision_content(state)
    assert "state_hash" not in content
    assert "readings" not in content
    assert content["carousel_options"][0]["champion_id"] == "c"


def test_contract_records_round_trip() -> None:
    state = GameState(
        source=Mode.REPLAY,
        session_id="s",
        match_id="m",
        tick=0,
        ts="t",
        phase=Phase.PLANNING,
    )
    rect = ClientRect(x=0, y=0, width=10, height=10)
    info = ClientInfo(rect=rect, dpi_scale=1, monitor=0, borderless=True, pid=1)
    plan = ScanPlan(phase=Phase.PLANNING, regions=("shop",), detectors=("ocr",), next_due_ms=0)
    frame = Frame(frame_id="f", ts="t", width=2, height=2)
    assert StateObservation(kind="state", state=state).kind == "state"
    assert FrameObservation(kind="frame", frame=frame).frame.frame_id == "f"
    directive = ScenarioDirective(
        stage="1-1",
        phase=Phase.PLANNING,
        economy=EconomyRules(bench_size=9, shop_size=5, hp_max=100),
    )
    assert directive.stage == "1-1"
    assert DecisionResult().intents == ()
    assert Diagnostic(code="OK", level="INFO").code == "OK"
    assert DecisionParams().values == {}
    assert (
        OverlayWiring(enabled=False, click_through=True, exclude_from_capture=True).enabled is False
    )
    assert Capabilities(can_surrender=True).can_surrender is True
    assert StartSessionRequest().seeds is None
    assert AdapterContext(session_id="s", config_hash="h").session_id == "s"
    assert MatchHandle(match_id="m", seed=1).seed == 1
    assert plan.client_rect is None
    assert info.borderless is True
    placed = BenchSlot(zone="bench", index=0)
    assert placed.zone == "bench"
    assert StopInfo(source="api", reason="stop", at="t").source == "api"
    assert ErrorInfo(code=ErrorCode.STOP_REQUESTED, message="stop").code is ErrorCode.STOP_REQUESTED
