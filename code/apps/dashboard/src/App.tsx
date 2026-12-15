import { useEffect, useState } from "react";
import { translate } from "./i18n/translate";

const API = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8000";

type GameSnap = {
  phase: string;
  tick: number;
  gold: number | null;
  hp: number | null;
  level: number | null;
  stage: string | null;
  board: number;
  weak: string[];
};

type SessionView = {
  state: string;
  running: boolean;
  matches_done: number;
  session_end_reason: string | null;
  session_id: string | null;
  game: GameSnap | null;
  events: { type?: string; state?: string }[];
  report_url: string | null;
};

const empty: SessionView = {
  state: "IDLE",
  running: false,
  matches_done: 0,
  session_end_reason: null,
  session_id: null,
  game: null,
  events: [],
  report_url: null,
};

export function App() {
  const [view, setView] = useState<SessionView>(empty);
  const [offline, setOffline] = useState(false);

  useEffect(() => {
    let stop = false;
    const pull = async () => {
      try {
        const response = await fetch(`${API}/api/session`);
        if (!response.ok) {
          throw new Error(String(response.status));
        }
        const body = (await response.json()) as SessionView;
        if (!stop) {
          setView(body);
          setOffline(false);
        }
      } catch {
        if (!stop) {
          setOffline(true);
        }
      }
    };
    void pull();
    const timer = window.setInterval(() => void pull(), 500);
    const socket = new WebSocket(`${API.replace(/^http/, "ws")}/ws/state`);
    socket.onmessage = (message) => {
      try {
        const body = JSON.parse(String(message.data)) as SessionView & { type?: string };
        if (body.type === "ack") {
          setView((current) => ({ ...current, state: body.state }));
          return;
        }
        if (body.state) {
          setView(body);
          setOffline(false);
        }
      } catch {
        setOffline(true);
      }
    };
    socket.onerror = () => setOffline(true);
    return () => {
      stop = true;
      window.clearInterval(timer);
      socket.close();
    };
  }, []);

  const start = async () => {
    await fetch(`${API}/api/session/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    });
  };
  const stop = async () => {
    await fetch(`${API}/api/session/stop`, { method: "POST" });
  };

  const game = view.game;
  return (
    <main style={{ fontFamily: "Segoe UI, sans-serif", margin: "1.5rem", maxWidth: 720 }}>
      <h1>TFT Automation</h1>
      <p>
        <button type="button" onClick={() => void start()} disabled={view.running}>
          {translate("buttons.start")}
        </button>{" "}
        <button type="button" onClick={() => void stop()}>
          {translate("buttons.stop")}
        </button>
      </p>
      {offline ? <p>{translate("labels.disconnected")}</p> : null}
      <section>
        <h2>{translate("labels.session_state")}</h2>
        <p>
          {view.state} · {translate("labels.matches")}: {view.matches_done}
          {view.session_end_reason ? ` · ${view.session_end_reason}` : ""}
        </p>
        {view.report_url ? (
          <p>
            <a href={`${API}${view.report_url}`}>{translate("labels.report")}</a>
          </p>
        ) : null}
      </section>
      <section>
        <h2>{translate("labels.game_state")}</h2>
        {game ? (
          <ul>
            <li>
              {translate("labels.phase")}: {game.phase}
            </li>
            <li>
              {translate("labels.stage")}: {game.stage ?? "—"}
            </li>
            <li>
              {translate("labels.gold")}: {game.gold ?? "—"}
            </li>
            <li>
              {translate("labels.hp")}: {game.hp ?? "—"}
            </li>
            <li>
              {translate("labels.level")}: {game.level ?? "—"}
            </li>
            <li>
              {translate("labels.board")}: {game.board}
            </li>
            {game.weak.length > 0 ? (
              <li>
                {translate("recognition.weak")}: {game.weak.join(", ")}
              </li>
            ) : null}
          </ul>
        ) : (
          <p>{translate("labels.idle")}</p>
        )}
      </section>
      <section>
        <h2>{translate("labels.log")}</h2>
        <ul>
          {view.events.slice(-12).map((event, index) => (
            <li key={`${event.type ?? "ev"}-${index}`}>
              {event.type} {event.state ? `(${event.state})` : ""}
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
