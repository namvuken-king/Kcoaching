"""I-07: OpenAPI contract, start/stop/status/health/report, /ws/state, hotkey."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from tests.fakes.harness import SHORT
from tests.support import CONFIG_DIR, load

from tft_automation.api.app import bind_endpoint, create_app, serve
from tft_automation.api.hotkey_listener import listen_for_stop, to_pynput
from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.session_manager.pipeline import DecisionPipeline
from tft_automation.shared.enums import ErrorCode, StopSource
from tft_automation.shared.errors import TftError

pytestmark = pytest.mark.unit


def _client(tmp_path: Path, *, matches: int = 1) -> tuple[TestClient, object, object]:
    sink = InMemorySink()
    overrides = dict(SHORT)
    overrides["session.max_matches_per_session"] = matches
    overrides["logging.dir"] = str(tmp_path / "logs")
    # test.yaml nulls the hotkey; restore the base default from config merge.
    import yaml

    base_safety = yaml.safe_load((CONFIG_DIR / "base.yaml").read_text(encoding="utf-8"))["safety"]
    overrides["safety.emergency_stop_hotkey"] = base_safety["emergency_stop_hotkey"]
    ready = bootstrap_simulator(
        "test",
        config_dir=CONFIG_DIR,
        environ={},
        overrides=overrides,
        sinks=[sink],
    )
    runtime = build_simulator_runtime(
        ready,
        results_dir=tmp_path / "results",
        pipeline=DecisionPipeline(),
        sleeper=None,
    )
    app = create_app(
        runtime.manager,
        config=ready.loaded.config,
        guard=ready.guard,
        listen_hotkey=True,
    )
    return TestClient(app), runtime, ready.loaded.config


def test_openapi_contract_lists_p2_routes(tmp_path: Path) -> None:
    client, _runtime, _config = _client(tmp_path)
    app = client.app
    schema = app.openapi()  # type: ignore[attr-defined]
    rest = set(schema["paths"])
    assert rest >= {
        "/api/session/start",
        "/api/session/stop",
        "/api/session",
        "/api/health",
        "/api/sessions/{session_id}/report",
    }
    route_paths = {getattr(route, "path", "") for route in app.routes}
    assert "/ws/state" in route_paths
    assert schema["paths"]["/api/session/start"]["post"]
    assert schema["paths"]["/api/session/stop"]["post"]


def test_health_status_start_stop_and_report(tmp_path: Path) -> None:
    client, runtime, config = _client(tmp_path)
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["ok"] is True
    assert body["policy_profile"] == config.policy.profile.value
    assert body["state"] == "IDLE"
    with client.websocket_connect("/ws/state") as socket:
        snapshot = socket.receive_json()
        assert snapshot["state"] == "IDLE"
        socket.send_text("ping")
        ack = socket.receive_json()
        assert ack["type"] == "ack"
        assert "state" in ack
    started = client.post("/api/session/start", json={})
    assert started.status_code == 200
    second = client.post("/api/session/start", json={})
    assert second.status_code == 409
    status = client.get("/api/session")
    assert status.status_code == 200
    deadline = status.json()
    for _ in range(50):
        deadline = client.get("/api/session").json()
        if deadline["running"] is False and deadline["session_end_reason"] is not None:
            break
    assert deadline["session_end_reason"] == "LIMIT_REACHED"
    assert deadline["matches_done"] == 1
    stopped = client.post("/api/session/stop")
    assert stopped.status_code == 200
    again = client.post("/api/session/stop")
    assert again.status_code == 200
    assert again.json()["session_end_reason"] in {None, "LIMIT_REACHED", "STOPPED"}
    report = client.get(f"/api/sessions/{deadline['session_id']}/report")
    assert report.status_code == 200
    assert report.json()["record"]["matches_done"] == 1
    missing = client.get("/api/sessions/missing/report")
    assert missing.status_code == 404
    assert runtime.manager.running is False  # type: ignore[attr-defined]


def test_stop_while_session_running(tmp_path: Path) -> None:
    client, runtime, _config = _client(tmp_path, matches=20)
    started = client.post("/api/session/start", json={"seeds": list(range(1, 21))})
    assert started.status_code == 200
    stopped = client.post("/api/session/stop")
    assert stopped.status_code == 200
    body = stopped.json()
    assert body["session_end_reason"] == "STOPPED" or body["state"] in {
        "STOPPED",
        "IDLE",
        "SESSION_END",
    }
    assert runtime.manager.running is False  # type: ignore[attr-defined]


def test_hotkey_calls_manager_stop(tmp_path: Path) -> None:
    _client_obj, runtime, config = _client(tmp_path, matches=20)
    chord = config.safety.emergency_stop_hotkey
    assert chord is not None
    # Same wiring as create_app (app.py:54-58): chord from config → manager.stop(HOTKEY).
    calls: list[tuple[StopSource, str]] = []
    mapping_box: list[dict[str, object]] = []

    class _Keys:
        def __init__(self, mapping: dict[str, object]) -> None:
            mapping_box.append(mapping)

        def start(self) -> None:
            return None

        def stop(self) -> None:
            return None

    def on_stop() -> None:
        runtime.manager.stop(StopSource.HOTKEY, "emergency_stop_hotkey")
        calls.append((StopSource.HOTKEY, "emergency_stop_hotkey"))

    handle = listen_for_stop(chord, on_stop, factory=_Keys)
    mapped = to_pynput(chord)
    assert mapped in mapping_box[0]
    callback = mapping_box[0][mapped]
    assert callable(callback)
    callback()
    assert calls == [(StopSource.HOTKEY, "emergency_stop_hotkey")]
    handle.stop()


def test_bind_rejects_a_public_host() -> None:
    loaded = load("test")
    public = loaded.config.model_copy(
        update={"api": loaded.config.api.model_copy(update={"host": "8.8.8.8"})}
    )
    with pytest.raises(TftError) as caught:
        bind_endpoint(public)
    assert caught.value.code is ErrorCode.SAFETY_VIOLATION
    host, port = bind_endpoint(loaded.config)
    assert host == loaded.config.api.host
    assert port == loaded.config.api.port


def test_serve_uses_the_configured_endpoint() -> None:
    loaded = load("test")
    seen: dict[str, object] = {}

    def runner(app: object, host: str, port: int) -> None:
        seen["app"] = app
        seen["host"] = host
        seen["port"] = port

    serve(object(), loaded.config, runner=runner)  # type: ignore[arg-type]
    assert seen["host"] == loaded.config.api.host
    assert seen["port"] == loaded.config.api.port


def test_hotkey_listener_is_listen_only() -> None:
    chord = load(
        "test", {"safety.emergency_stop_hotkey": "ctrl+shift+f12"}
    ).config.safety.emergency_stop_hotkey
    assert chord is not None
    idle = listen_for_stop(None, lambda: None)
    idle.stop()
    fired: list[str] = []
    chords: list[dict[str, object]] = []

    class _Keys:
        def __init__(self, mapping: dict[str, object]) -> None:
            chords.append(mapping)
            self.mapping = mapping

        def start(self) -> None:
            return None

        def stop(self) -> None:
            return None

    handle = listen_for_stop(chord, lambda: fired.append("stop"), factory=_Keys)
    mapped = to_pynput(chord)
    assert chords[0][mapped] is not None
    callback = chords[0][mapped]
    assert callable(callback)
    callback()
    assert fired == ["stop"]
    handle.stop()
    source = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "tft_automation"
        / "api"
        / "hotkey_listener.py"
    )
    text = source.read_text(encoding="utf-8")
    assert "GlobalHotKeys" in text
    assert "pynput.mouse" not in text
    assert "Controller(" not in text
    assert ".press(" not in text
    assert "SendInput" not in text
