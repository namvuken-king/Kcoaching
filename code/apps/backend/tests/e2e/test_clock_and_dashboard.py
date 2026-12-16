"""E-02 clock spacing and E-09 dashboard contract. Playwright runs when it is installed."""

from pathlib import Path

import pytest
from tests.fakes.harness import SHORT
from tests.support import CONFIG_DIR

from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.session_manager.pipeline import DecisionPipeline
from tft_automation.simulator.clock import Clock

pytestmark = pytest.mark.e2e


def test_e02_accelerated_clock_shrinks_the_sleep() -> None:
    slept: list[float] = []
    clock = Clock(
        tick_rate_hz=10,
        clock_mode="accelerated",
        speed_multiplier=100,
        sleeper=slept.append,
    )
    clock.advance()
    assert slept == [pytest.approx(0.001)]
    realtime = Clock(
        tick_rate_hz=10,
        clock_mode="realtime",
        speed_multiplier=1,
        sleeper=slept.append,
    )
    realtime.advance()
    assert slept[1] == pytest.approx(0.1)


def test_e09_api_start_shows_state_and_stop_stays_available(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    sink_overrides = dict(SHORT)
    sink_overrides["session.max_matches_per_session"] = 20
    sink_overrides["logging.dir"] = str(tmp_path / "logs")
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides=sink_overrides,
        sinks=[],
    )
    runtime = build_simulator_runtime(
        ready,
        results_dir=tmp_path / "results",
        pipeline=DecisionPipeline(),
        sleeper=None,
    )
    from tft_automation.api.app import create_app

    app = create_app(
        runtime.manager,
        config=ready.loaded.config,
        guard=ready.guard,
        listen_hotkey=False,
    )
    client = TestClient(app)
    idle = client.get("/api/session")
    assert idle.status_code == 200
    assert idle.json()["state"] == "IDLE"
    assert "game" in idle.json()
    with client.websocket_connect("/ws/state") as socket:
        snapshot = socket.receive_json()
        assert snapshot["state"] == "IDLE"
        socket.send_text("ping")
        assert socket.receive_json()["type"] == "ack"
    before = client.get("/api/session").json()
    assert before["state"] == "IDLE"
    started = client.post("/api/session/start", json={"seeds": list(range(1, 21))})
    assert started.status_code == 200
    mid = started.json()
    assert mid.get("session_id")
    seen_states = {before["state"], mid["state"]}
    for _ in range(30):
        snap = client.get("/api/session").json()
        seen_states.add(snap["state"])
        if snap.get("running") is True and snap["state"] not in {"IDLE", "STOPPED"}:
            break
    assert mid["state"] != "IDLE" or mid.get("running") is True
    assert seen_states - {"IDLE"}, "session never left IDLE"
    stopped = client.post("/api/session/stop")
    assert stopped.status_code == 200
    body = stopped.json()
    assert body.get("session_end_reason") == "STOPPED"
    assert body["state"] == "STOPPED"


def test_e09_playwright_spec_is_optional() -> None:
    pytest.importorskip("playwright.sync_api")
    pytest.skip("browser E-09 is the dashboard Playwright spec; run npm run e2e")
