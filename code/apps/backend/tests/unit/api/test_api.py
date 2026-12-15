"""I-07: start, stop, status, health, report, and the listen-only hotkey."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from tests.fakes.harness import SHORT
from tests.support import CONFIG_DIR

from tft_automation.api.app import bind_endpoint, create_app, serve
from tft_automation.api.hotkey_listener import listen_for_stop, to_pynput
from tft_automation.app_logging.sinks import InMemorySink
from tft_automation.bootstrap.runtime import build_simulator_runtime
from tft_automation.bootstrap.simulator import bootstrap_simulator
from tft_automation.session_manager.pipeline import DecisionPipeline
from tft_automation.shared.enums import ErrorCode
from tft_automation.shared.errors import TftError

pytestmark = pytest.mark.unit


def _client(tmp_path: Path) -> tuple[TestClient, object]:
    sink = InMemorySink()
    overrides = dict(SHORT)
    overrides["session.max_matches_per_session"] = 1
    overrides["logging.dir"] = str(tmp_path / "logs")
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
    app = create_app(runtime.manager, config=ready.loaded.config, guard=ready.guard)
    return TestClient(app), runtime


def test_health_status_start_stop_and_report(tmp_path: Path) -> None:
    client, runtime = _client(tmp_path)
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["ok"] is True
    assert body["policy_profile"] == "study_only"
    assert body["state"] == "IDLE"
    with client.websocket_connect("/ws/state") as socket:
        snapshot = socket.receive_json()
        assert snapshot["state"] == "IDLE"
        socket.send_text("ping")
        assert socket.receive_json()["type"] == "ack"
    started = client.post("/api/session/start", json={})
    assert started.status_code == 200
    status = client.get("/api/session")
    assert status.status_code == 200
    # The short match may already have finished inside the worker.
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
    report = client.get(f"/api/sessions/{deadline['session_id']}/report")
    assert report.status_code == 200
    assert report.json()["record"]["matches_done"] == 1
    missing = client.get("/api/sessions/missing/report")
    assert missing.status_code == 404
    assert runtime.manager.running is False  # type: ignore[attr-defined]


def test_bind_rejects_a_public_host() -> None:
    from tests.support import load

    loaded = load("test")
    public = loaded.config.model_copy(
        update={"api": loaded.config.api.model_copy(update={"host": "8.8.8.8"})}
    )
    with pytest.raises(TftError) as caught:
        bind_endpoint(public)
    assert caught.value.code is ErrorCode.SAFETY_VIOLATION
    host, port = bind_endpoint(loaded.config)
    assert host == "127.0.0.1"
    assert port == 8000


def test_serve_uses_the_configured_endpoint() -> None:
    from tests.support import load

    seen: dict[str, object] = {}

    def runner(app: object, host: str, port: int) -> None:
        seen["app"] = app
        seen["host"] = host
        seen["port"] = port

    serve(object(), load("test").config, runner=runner)  # type: ignore[arg-type]
    assert seen["host"] == "127.0.0.1"
    assert seen["port"] == 8000


def test_hotkey_listener_is_listen_only(monkeypatch: pytest.MonkeyPatch) -> None:
    assert to_pynput("ctrl+shift+f12") == "<ctrl>+<shift>+<f12>"
    assert to_pynput("f12") == "<f12>"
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

    handle = listen_for_stop("ctrl+shift+f12", lambda: fired.append("stop"), factory=_Keys)
    assert chords[0]["<ctrl>+<shift>+<f12>"] is not None
    callback = chords[0]["<ctrl>+<shift>+<f12>"]
    assert callable(callback)
    callback()
    assert fired == ["stop"]
    handle.stop()
    monkeypatch.setattr(
        "tft_automation.api.hotkey_listener._load_global_hotkeys",
        lambda: None,
    )
    missing = listen_for_stop("ctrl+shift+f12", lambda: None)
    missing.stop()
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
