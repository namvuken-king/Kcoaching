"""I-07: OpenAPI contract, start/stop/status/health/report, /ws/state, hotkey."""

from pathlib import Path

import pytest
import yaml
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


def _base_hotkey() -> str:
    safety = yaml.safe_load((CONFIG_DIR / "base.yaml").read_text(encoding="utf-8"))["safety"]
    chord = safety["emergency_stop_hotkey"]
    assert isinstance(chord, str) and chord
    return chord


def _client(
    tmp_path: Path,
    *,
    matches: int = 1,
    hotkey_factory: object | None = None,
) -> tuple[TestClient, object, object]:
    sink = InMemorySink()
    overrides = dict(SHORT)
    overrides["session.max_matches_per_session"] = matches
    overrides["logging.dir"] = str(tmp_path / "logs")
    overrides["safety.emergency_stop_hotkey"] = _base_hotkey()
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
    kwargs: dict[str, object] = {
        "config": ready.loaded.config,
        "guard": ready.guard,
        "listen_hotkey": True,
    }
    if hotkey_factory is not None:
        kwargs["hotkey_factory"] = hotkey_factory
    app = create_app(runtime.manager, **kwargs)  # type: ignore[arg-type]
    return TestClient(app), runtime, ready.loaded.config


def test_openapi_contract_lists_p2_routes(tmp_path: Path) -> None:
    client, _runtime, _config = _client(tmp_path)
    app = client.app
    schema = app.openapi()  # type: ignore[attr-defined]
    paths = schema["paths"]
    assert paths.keys() >= {
        "/api/session/start",
        "/api/session/stop",
        "/api/session",
        "/api/health",
        "/api/sessions/{session_id}/report",
    }
    start = paths["/api/session/start"]["post"]
    start_body = start["requestBody"]["content"]["application/json"]["schema"]
    assert start_body.get("$ref") or start_body.get("properties") is not None
    assert {"200", "409"} <= set(start["responses"])
    stop = paths["/api/session/stop"]["post"]
    assert "200" in stop["responses"]
    status = paths["/api/session"]["get"]
    assert "200" in status["responses"]
    health = paths["/api/health"]["get"]
    assert "200" in health["responses"]
    report = paths["/api/sessions/{session_id}/report"]["get"]
    assert {"200", "404"} <= set(report["responses"])
    # Response schemas: FastAPI documents return annotation; status view is a JSON object.
    for path, method in (
        ("/api/session/start", "post"),
        ("/api/session/stop", "post"),
        ("/api/session", "get"),
        ("/api/health", "get"),
        ("/api/sessions/{session_id}/report", "get"),
    ):
        response = paths[path][method]["responses"]["200"]
        assert "description" in response
    components = schema.get("components", {}).get("schemas", {})
    assert "StartSessionRequest" in components
    route_paths = {getattr(route, "path", "") for route in app.routes}
    assert "/ws/state" in route_paths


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

    # 409 while a multi-match session is still running (1-match SHORT can finish
    # before the second POST; do not use sleep).
    busy_client, busy_runtime, _busy_cfg = _client(tmp_path / "busy", matches=20)
    started = busy_client.post("/api/session/start", json={"seeds": list(range(1, 21))})
    assert started.status_code == 200
    assert busy_runtime.manager.running is True  # type: ignore[attr-defined]
    second = busy_client.post("/api/session/start", json={})
    assert second.status_code == 409
    stopped_busy = busy_client.post("/api/session/stop")
    assert stopped_busy.status_code == 200
    assert busy_runtime.manager.running is False  # type: ignore[attr-defined]

    one_match = client.post("/api/session/start", json={})
    assert one_match.status_code == 200
    status = client.get("/api/session")
    assert status.status_code == 200
    deadline = status.json()
    for _ in range(50):
        deadline = client.get("/api/session").json()
        if deadline["running"] is False and deadline["session_end_reason"] is not None:
            break
    assert deadline["session_end_reason"] == "LIMIT_REACHED"
    assert deadline["matches_done"] == 1
    report = client.get(f"/api/sessions/{deadline['session_id']}/report")
    assert report.status_code == 200
    assert report.json()["record"]["matches_done"] == 1
    missing = client.get("/api/sessions/missing/report")
    assert missing.status_code == 404

    long_client, long_runtime, _cfg = _client(tmp_path / "stop", matches=20)
    running = long_client.post("/api/session/start", json={"seeds": list(range(1, 21))})
    assert running.status_code == 200
    stopped = long_client.post("/api/session/stop")
    assert stopped.status_code == 200
    assert stopped.json()["session_end_reason"] == "STOPPED"
    again = long_client.post("/api/session/stop")
    assert again.status_code == 200
    assert again.json()["session_end_reason"] == "STOPPED"
    assert long_runtime.manager.running is False  # type: ignore[attr-defined]
    assert runtime.manager.running is False  # type: ignore[attr-defined]


def test_stop_while_session_running(tmp_path: Path) -> None:
    client, runtime, _config = _client(tmp_path, matches=20)
    started = client.post("/api/session/start", json={"seeds": list(range(1, 21))})
    assert started.status_code == 200
    stopped = client.post("/api/session/stop")
    assert stopped.status_code == 200
    body = stopped.json()
    assert body["session_end_reason"] == "STOPPED"
    assert body["state"] == "STOPPED"
    assert runtime.manager.running is False  # type: ignore[attr-defined]


def test_hotkey_calls_manager_stop(tmp_path: Path) -> None:
    mapping_box: list[dict[str, object]] = []
    calls: list[tuple[StopSource, str]] = []

    class _Keys:
        def __init__(self, mapping: dict[str, object]) -> None:
            mapping_box.append(mapping)

        def start(self) -> None:
            return None

        def stop(self) -> None:
            return None

    _client_obj, runtime, config = _client(tmp_path, matches=20, hotkey_factory=_Keys)
    chord = config.safety.emergency_stop_hotkey
    assert chord is not None
    assert mapping_box, "create_app did not start the hotkey listener"
    mapped = to_pynput(chord)
    assert mapped in mapping_box[0]
    callback = mapping_box[0][mapped]
    assert callable(callback)
    original_stop = runtime.manager.stop

    def tracked(source: StopSource, reason: str) -> None:
        calls.append((source, reason))
        original_stop(source, reason)

    runtime.manager.stop = tracked  # type: ignore[method-assign]
    callback()
    assert calls == [(StopSource.HOTKEY, "emergency_stop_hotkey")]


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
    chord = _base_hotkey()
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
