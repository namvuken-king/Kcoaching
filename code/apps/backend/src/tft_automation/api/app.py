"""Loopback session API. REST commands never send input to a game."""

import threading
import time
from collections.abc import Callable

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from tft_automation.api.hotkey_listener import HotkeyHandle, listen_for_stop
from tft_automation.config.schema_app import AppConfig
from tft_automation.safety_guard.guard import SafetyGuard
from tft_automation.session_manager.manager import SessionManager
from tft_automation.shared.contracts.wiring import StartSessionRequest
from tft_automation.shared.enums import ErrorClass, ErrorCode, StopSource
from tft_automation.shared.errors import TftError
from tft_automation.shared.net import is_loopback_host


def bind_endpoint(config: AppConfig) -> tuple[str, int]:
    """Return host and port. Non-loopback binds require ``api.allow_remote``."""
    if not config.api.allow_remote and not is_loopback_host(config.api.host):
        raise TftError(
            ErrorCode.SAFETY_VIOLATION,
            ErrorClass.FATAL,
            {"host": config.api.host},
            message="api.host is not loopback",
        )
    return config.api.host, config.api.port


def create_app(
    manager: SessionManager,
    *,
    config: AppConfig,
    guard: SafetyGuard,
    listen_hotkey: bool = True,
    hotkey_factory: Callable[[dict[str, Callable[[], None]]], object] | None = None,
) -> FastAPI:
    """Build the P2 API. The hotkey listener only calls ``request_stop``."""
    host, port = bind_endpoint(config)
    app = FastAPI(title="TFT Automation")
    app.state.manager = manager
    app.state.host = host
    app.state.port = port
    app.state.events = []
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(config.api.allowed_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )
    manager.subscribe(lambda notice: _remember(app.state.events, notice))
    handle: HotkeyHandle
    if listen_hotkey:
        handle = listen_for_stop(
            config.safety.emergency_stop_hotkey,
            lambda: manager.stop(StopSource.HOTKEY, "emergency_stop_hotkey"),
            factory=hotkey_factory,
        )
    else:
        handle = listen_for_stop(None, lambda: None)
    app.state.hotkey = handle

    @app.post(
        "/api/session/start",
        responses={
            200: {"description": "session started"},
            409: {"description": "session already running"},
        },
    )
    def start_session(body: StartSessionRequest) -> dict[str, object]:
        if manager.running:
            raise HTTPException(status_code=409, detail="session already running")
        worker = threading.Thread(
            target=lambda: _run(manager, body),
            name="tft-session",
            daemon=True,
        )
        app.state.worker = worker
        worker.start()
        _wait(lambda: manager.status().session_id is not None or not manager.running, 2.0)
        return manager.status().model_dump(mode="json")

    @app.post("/api/session/stop", responses={200: {"description": "stop accepted"}})
    def stop_session() -> dict[str, object]:
        manager.stop(StopSource.API, "api")
        worker = getattr(app.state, "worker", None)
        if isinstance(worker, threading.Thread):
            worker.join(timeout=5)
        return manager.status().model_dump(mode="json")

    @app.get("/api/session", responses={200: {"description": "session status"}})
    def session_status() -> dict[str, object]:
        return _view(manager, app.state.events)

    @app.get("/api/health", responses={200: {"description": "health"}})
    def health() -> dict[str, object]:
        status = manager.status()
        enabled = [
            name for name, value in config.advisor.features.model_dump().items() if value is True
        ]
        return {
            "ok": True,
            "policy_profile": config.policy.profile.value,
            "enabled_features": enabled,
            "state": status.state.value,
            "running": status.running,
        }

    @app.get(
        "/api/sessions/{session_id}/report",
        responses={
            200: {"description": "session report"},
            404: {"description": "session not found"},
        },
    )
    def report(session_id: str) -> dict[str, object]:
        try:
            record, matches = manager.repository.load_session(session_id)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail="session not found") from exc
        return {
            "record": record.model_dump(mode="json"),
            "matches": [item.model_dump(mode="json") for item in matches],
        }

    @app.websocket("/ws/state")
    async def ws_state(socket: WebSocket) -> None:
        await socket.accept()
        await socket.send_json(_view(manager, app.state.events))
        try:
            while True:
                incoming = await socket.receive_text()
                if incoming == "ping":
                    await socket.send_json({"type": "ack", "state": manager.status().state.value})
        except WebSocketDisconnect:
            return

    return app


def serve(
    app: FastAPI,
    config: AppConfig,
    runner: Callable[..., None] | None = None,
) -> None:
    """Bind the app on the configured loopback address."""
    host, port = bind_endpoint(config)
    if runner is None:
        import uvicorn

        uvicorn.run(app, host=host, port=port)
        return
    runner(app, host=host, port=port)


def _remember(events: list[dict[str, object]], notice: dict[str, object]) -> None:
    events.append({"type": notice.get("type"), "state": notice.get("state")})
    del events[:-40]


def _view(manager: SessionManager, events: list[dict[str, object]]) -> dict[str, object]:
    payload: dict[str, object] = manager.status().model_dump(mode="json")
    game = manager.last_game()
    if game is None:
        payload["game"] = None
    else:
        payload["game"] = {
            "phase": game.phase.value,
            "tick": game.tick,
            "gold": game.gold,
            "hp": game.hp,
            "level": game.level,
            "stage": None if game.stage is None else game.stage.label,
            "board": len(game.board),
            "weak": [key for key, reading in game.readings.items() if reading.weak],
        }
    payload["events"] = list(events)
    session_id = payload.get("session_id")
    payload["report_url"] = None if not session_id else f"/api/sessions/{session_id}/report"
    return payload


def _run(manager: SessionManager, body: StartSessionRequest) -> None:
    try:
        manager.start(body)
    except TftError:
        return


def _wait(ready: Callable[[], bool], timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if ready():
            return
        time.sleep(0.01)
