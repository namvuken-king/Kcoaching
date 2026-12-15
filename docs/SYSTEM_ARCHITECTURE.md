# SYSTEM_ARCHITECTURE – Kiến trúc hệ thống

Nhãn **ĐỀ XUẤT – CHỜ XÁC NHẬN (OQ-xx)** = chưa được người dùng chốt. Tên module/state/key trong tài liệu này là **chuẩn** cho cả bộ tài liệu (xem bảng ánh xạ ở MODULE_SPECIFICATION §1).

## 1. Nguyên tắc kiến trúc

1. **Một bộ não quyết định, nhiều "đầu vào/đầu ra"**: `Item/Resource/Augment` là hàm thuần `(GameState, DecisionContext) → ActionIntent[]`. Chúng không biết mode, không biết adapter.
2. **Action Controller là nơi duy nhất** thực thi/route intent. Không module nào khác gọi `execute`.
3. **Adapter hoá mọi thứ chạm bên ngoài** (simulator, replay, live capture). Logic lõi không import adapter cụ thể, chỉ import interface trong `shared`.
4. **Read-only là thuộc tính kiểu (type-level)**: `LiveAdvisorAdapter` và `ReplayAdapter` không có `execute`.
5. **Phụ thuộc một chiều theo tầng** (MODULE_SPECIFICATION §12); kiểm tra tự động.
6. **Mọi thứ cấu hình được nằm trong config/Data Catalog**; code chỉ chứa cơ chế.
7. **Fail-safe**: mơ hồ → `NOOP` (và log), không đoán. Mỗi trường nhận diện mang `FieldReading{value, confidence, second_best, margin, weak}`; trường `weak` không bao giờ trở thành gợi ý (R-05).
8. **Chính sách là ràng buộc kiến trúc (R-01, R-14)**: `policy_profile` + cờ tính năng (`FeaturePolicy`) bất biến sau khi nạp; `bootstrap` chỉ dựng những gì feature cho phép; Action Controller chặn intent của feature tắt. Mặc định: realtime theo state **tắt**.
9. **Session Manager là chủ sở hữu duy nhất của transition và event chuyển trạng thái** (RV-02); module thuần chỉ trả dữ liệu.
10. **Không sao chép bên thứ ba (R-10)**: chỉ tham khảo ý tưởng kiến trúc từ nghiên cứu (§13); model/dữ liệu do dự án tự tạo.

## 2. Các tầng

| Tầng | Thành phần | Trách nhiệm |
|---|---|---|
| Frontend | `code/apps/dashboard` (Dashboard, Overlay; i18n tiếng Việt `vi.json`) | Start/stop, STOP, trạng thái, health, log, báo cáo + timeline, gợi ý (chỉ feature đang bật) |
| API | `api` (REST + WebSocket) | Cầu nối frontend ↔ Session Manager, auth cục bộ |
| Orchestrator | Session Manager (+ `SessionStateMachine`, `DecisionPipeline`), Gameplay Scenario | Vòng đời phiên/trận, điều phối tick |
| Perception | Game State Recognition (`LayoutProfile`, `ScanScheduler`, Reader theo vùng, `InferenceWorker` – tiến trình riêng), `window_locator` (chỉ đọc) | `Frame → GameState` với `FieldReading` (R, L); xác định client rect/DPI (L) |
| Decision | Item Management, Resource Management, Augment Selection | Sinh `ActionIntent` thuần |
| Execution | Action Controller | Validate, ưu tiên, route, ghi kết quả |
| Adapters | `SimulatorAdapter`, `ReplayAdapter`, `LiveAdvisorAdapter`, `AdvisorOutput` | Nguồn dữ liệu/đích |
| Simulator engine | `simulator` | Luật TFT-like (§7) |
| Cross-cutting | Safety Guard (+ `FeaturePolicy`), Config, Data Catalog, Logging (+ `HealthReporter`), Reporting, `clip_recorder` (opt-in) | Xuyên suốt |

## 3. Sơ đồ thành phần

```mermaid
flowchart TB
  subgraph Frontend
    DB[Dashboard]
    OV[Overlay window]
  end
  subgraph Backend
    API[api: REST + WebSocket]
    subgraph Orchestrator
      SM[SessionManager]
      SSM[SessionStateMachine]
      DP[DecisionPipeline]
      GS[GameplayScenario]
    end
    subgraph Perception
      GSR[GameStateRecognition]
      SCH[ScanScheduler]
      IW[InferenceWorker - process riêng]
      WL[window_locator - chỉ đọc]
    end
    subgraph Decision[Decision - pure]
      IM[ItemManagement]
      RM[ResourceManagement]
      AS[AugmentSelection]
    end
    AC[ActionController]
    subgraph Adapters
      SIMA[SimulatorAdapter]
      RPLA[ReplayAdapter]
      LIVA[LiveAdvisorAdapter]
      ADV[AdvisorOutput]
    end
    SIME[simulator engine]
    subgraph Cross[Cross-cutting]
      SG[SafetyGuard + FeaturePolicy]
      CLP[clip_recorder - opt-in]
      CFG[Config]
      DC[DataCatalog]
      LOG[Logging]
      REP[Reporting]
    end
  end
  DB <--> API
  OV <--> API
  API --> SM
  SM --- SSM
  SM --> DP
  SM --> GS
  SM --> GSR
  SM --> SCH
  GSR --> IW
  SM -.DI WindowLocator.-> WL
  LIVA -.FrameSink.-> CLP
  DP --> IM
  DP --> RM
  DP --> AS
  SM --> AC
  AC -->|execute: ExecutableAdapter only| SIMA
  AC -->|publish| ADV
  SIMA --> SIME
  GSR -.Frame.-> RPLA
  GSR -.Frame.-> LIVA
  SM --> REP
  SM --> SG
  AC --> SG
  AC -->|allows feature?| SG
```

## 4. GameAdapter – thiết kế chi tiết

Hai họ interface (định nghĩa trong `shared/contracts`, chữ ký minh hoạ – không phải code triển khai):

```ts
// Quan sát: mọi adapter đều có
type Observation =
  | { kind: "state"; state: GameState }      // SimulatorAdapter
  | { kind: "frame"; frame: Frame };         // ReplayAdapter, LiveAdvisorAdapter

interface ScanPlan {                          // do Session Manager tính từ ScanScheduler (R-04)
  phase: Phase; regions: RegionId[];          // chỉ vùng cần chụp
  detectors: string[]; next_due_ms: number;   // cadence theo phase/round_schedule
  clientRect?: ClientInfo;                    // do window_locator cấp (L)
}

interface GameSource {
  readonly adapterType: "simulator" | "replay" | "live_advisor";
  open(ctx: AdapterContext): Promise<void>;
  observe(plan?: ScanPlan): Promise<Observation>;   // không có side-effect lên game; plan chỉ dùng ở R/L
  matchLifecycle(): MatchLifecycleSignals;   // MATCH_FOUND/LOADED/ENDED (S: drive; R/L: observe)
  close(): Promise<void>;
}

// CHỈ simulator implement interface này
interface ExecutableAdapter extends GameSource {
  readonly adapterType: "simulator";
  execute(intent: ActionIntent): Promise<ActionResult>;
  startMatch(seed: number): Promise<MatchHandle>;   // drive
}

// Read-only: KHÔNG có execute, KHÔNG có startMatch
interface ReadOnlyAdapter extends GameSource {
  readonly adapterType: "replay" | "live_advisor";
}

interface AdvisorOutput {                    // đích của intent ở R/L
  publish(s: Suggestion): Promise<void>;     // dashboard/overlay/log; KHÔNG chạm game
}
```

Ghi chú kiểu: `MatchLifecycleSignals` là luồng sự kiện `MATCH_FOUND/MATCH_LOADED/MATCH_ENDED` mà adapter phát (S: do simulator; R/L: do recognition suy ra từ màn hình). Quy ước đặt tên: chữ ký trong tài liệu dùng camelCase; mã Python dùng snake_case tương ứng (`startMatch` → `start_match`, `observe`, `execute`).

Ma trận chế độ:

| | SimulatorAdapter | ReplayAdapter | LiveAdvisorAdapter |
|---|---|---|---|
| Interface | `ExecutableAdapter` | `ReadOnlyAdapter` | `ReadOnlyAdapter` |
| `Observation.kind` | `state` | `frame` (kèm nhãn ground truth cho benchmark) | `frame` |
| Intent đi tới | `execute()` | `AdvisorOutput` (đích `log`) | `AdvisorOutput` (đích `dashboard + overlay`) |
| State machine | **drive** | **observe** | **observe** |
| Giới hạn số trận | Có (`max_matches_per_session`) | Có (số clip) | **Không** (RV-04); chỉ `live.max_matches_advised` (tuỳ chọn) → ngừng gợi ý – GAMEPLAY_WORKFLOW §8 |
| Nguồn thời gian | Tick của simulator | Timestamp frame (tốc độ `replay.speed`) | Đồng hồ thật |

**Cưỡng chế:** `ActionController` nhận `ExecutableAdapter | null` và `AdvisorOutput` qua dependency injection; ở `live_advisor`/`replay` composition root **không tạo** `ExecutableAdapter` (giá trị `null`). Xem SAFETY §3.

## 5. State machine phiên (nguồn chuẩn)

```mermaid
stateDiagram-v2
  [*] --> IDLE
  IDLE --> INITIALIZING: START_SESSION
  INITIALIZING --> QUEUEING: INIT_OK
  INITIALIZING --> ERROR: INIT_FAILED
  QUEUEING --> LOADING: MATCH_FOUND
  LOADING --> IN_GAME: MATCH_LOADED
  state IN_GAME {
    [*] --> PLANNING
    PLANNING --> AUGMENT_SELECT: AUGMENT_OFFERED
    AUGMENT_SELECT --> PLANNING: AUGMENT_CHOSEN
    PLANNING --> COMBAT: COMBAT_START
    COMBAT --> PLANNING: COMBAT_END
    COMBAT --> CAROUSEL: CAROUSEL_START
    CAROUSEL --> PLANNING: CAROUSEL_END
  }
  IN_GAME --> GAME_OVER: MATCH_ENDED / SURRENDER_TRIGGERED
  GAME_OVER --> RECORDING: RESULT_READY
  RECORDING --> QUEUEING: RESULT_RECORDED [matches_done < max]
  RECORDING --> SESSION_END: RESULT_RECORDED [matches_done >= max]
  QUEUEING --> RECOVERING: ERROR_RAISED
  LOADING --> RECOVERING: ERROR_RAISED
  IN_GAME --> RECOVERING: ERROR_RAISED
  RECORDING --> RECOVERING: ERROR_RAISED
  RECOVERING --> IN_GAME: RECOVERED [resume=IN_GAME]
  RECOVERING --> QUEUEING: RECOVERED [resume=QUEUEING/LOADING]
  RECOVERING --> ERROR: RECOVERY_EXHAUSTED
  SESSION_END --> IDLE: SESSION_CLOSED
  ERROR --> IDLE: SESSION_CLOSED
  STOPPED --> IDLE: SESSION_CLOSED
```

**STOPPED**: mọi state (kể cả RECOVERING, ERROR, SESSION_END) → `STOPPED` khi nhận `STOP_REQUESTED` (không vẽ để sơ đồ gọn). Từ `STOPPED` không có transition nào ngoài `SESSION_CLOSED → IDLE`.

### 5.1 Bảng transition chuẩn (nguồn dữ liệu cho test bảng)

| From | Event | Guard | To | Ghi chú |
|---|---|---|---|---|
| IDLE | START_SESSION | config hợp lệ | INITIALIZING | FR-01 |
| INITIALIZING | INIT_OK | startup guard OK, scenario nạp OK | QUEUEING | |
| INITIALIZING | INIT_FAILED | – | ERROR | `CFG_INVALID` / `SAFETY_VIOLATION` / `SCENARIO_INVALID` |
| QUEUEING | MATCH_FOUND | matches_done < max | LOADING | S: simulator tạo match; R: nạp clip; L: phát hiện loading screen |
| LOADING | MATCH_LOADED | – | IN_GAME (PLANNING) | |
| IN_GAME.PLANNING | AUGMENT_OFFERED | state có `offered_augments` | AUGMENT_SELECT | |
| IN_GAME.AUGMENT_SELECT | AUGMENT_CHOSEN | augment đã chọn hoặc hết giờ | PLANNING | |
| IN_GAME.PLANNING | COMBAT_START | phase = COMBAT | COMBAT | |
| IN_GAME.COMBAT | COMBAT_END | – | PLANNING | |
| IN_GAME.COMBAT | CAROUSEL_START | round là carousel | CAROUSEL | |
| IN_GAME.CAROUSEL | CAROUSEL_END | – | PLANNING | |
| IN_GAME | MATCH_ENDED | hp ≤ 0 hoặc thắng hoặc thoát | GAME_OVER | |
| IN_GAME | SURRENDER_TRIGGERED | chỉ khi `adapterType=simulator` và stage ≥ `surrender_at_stage`; **do Session Manager dispatch sau `ActionResult(SURRENDER, EXECUTED)`** (RV-02) | GAME_OVER | `match_end_reason=SURRENDERED` |
| GAME_OVER | RESULT_READY | `MatchResult` dựng xong | RECORDING | |
| RECORDING | RESULT_RECORDED | đã lưu `MatchResult`; matches_done < max | QUEUEING | |
| RECORDING | RESULT_RECORDED | matches_done ≥ max | SESSION_END | `session_end_reason=LIMIT_REACHED` |
| RECORDING | RESULT_RECORDED | Live: `advised_matches ≥ advise_limit` (nếu cấu hình) | SESSION_END | `session_end_reason=ADVISE_LIMIT` (RV-04) |
| QUEUEING, LOADING, IN_GAME, RECORDING | ERROR_RAISED | lỗi không FATAL | RECOVERING | lưu `resume_state` |
| RECOVERING | RECOVERED | attempts ≤ max | `resume_state` | |
| RECOVERING | RECOVERY_EXHAUSTED | attempts > `recovery.max_attempts` | ERROR | |
| (any) | ERROR_RAISED | lỗi FATAL | ERROR | |
| (any) | STOP_REQUESTED | – | STOPPED | ưu tiên cao nhất |
| SESSION_END / ERROR / STOPPED | SESSION_CLOSED | báo cáo đã sinh | IDLE | |

Mọi cặp (state, event) không có trong bảng → `ILLEGAL_TRANSITION` (S: raise + RECOVERING; R/L: log + resync, xem §6).

## 6. Observe vs Drive

| Khía cạnh | Drive (simulator) | Observe (replay, live advisor) |
|---|---|---|
| Ai phát sinh event | Session Manager gọi `startMatch`, tick simulator; state machine **yêu cầu** chuyển | Session Manager **suy ra** event từ `GameState.phase`, màn hình loading/lobby (qua recognition) |
| Transition không hợp lệ | `ILLEGAL_TRANSITION` → RECOVERING | Ghi `OBSERVE_RESYNC`, nhảy thẳng tới state phù hợp nhất với GameState (nếu hợp lệ trong bảng "resync") rồi tiếp tục; không bao giờ cố "sửa" game |
| QUEUEING/LOADING | Do simulator | Chỉ quan sát: chờ người chơi tự vào trận; timeout chỉ gây cảnh báo trên dashboard, không hành động |
| Đếm trận | Session Manager tăng `matches_done` | Tăng khi quan sát `MATCH_ENDED`; **Live không có `max_matches`** – chỉ "ngừng gợi ý sau N trận" (`live.max_matches_advised`, `ADVISE_LIMIT`) (RV-04) |
| Dữ liệu "cũ"/xem bàn khác | – | Bắt đầu giữa trận: bỏ dữ liệu cũ (`started_mid_match`); `spectating=true` ⇒ ẩn gợi ý; round 1-1 dữ liệu giả bị bỏ (R-06) |
| Hậu quả của STOP | Dừng tick, dừng execute | Ngừng capture + ngừng publish gợi ý |
| Timeout queue/load | `QUEUE_TIMEOUT`/`MATCH_LOAD_TIMEOUT` → RECOVERING → `startMatch` lại | Chỉ cảnh báo trên dashboard (không có hành động nào để thử lại lên game) |
| `drive_enabled` | true | **false** (hằng, không cấu hình được) |

## 7. Simulator – phạm vi và đơn giản hoá (FR-20)

**Mục tiêu**: chạy được 9 bước, deterministic theo seed, realtime tick-driven. Không nhằm tái tạo chính xác TFT.

| Hạng mục | Mô phỏng | Đơn giản hoá / bỏ qua |
|---|---|---|
| Người chơi | 8 (1 agent + 7 bot) | Bot chỉ có "power curve" theo stage + nhiễu, không có AI mua bán |
| Vòng | `round_schedule` từ Data Catalog: PVE, PVP, CAROUSEL, vòng có augment | Lịch cụ thể phụ thuộc set (OQ-06); file mẫu chỉ minh hoạ |
| Shop | 5 ô, reroll, pool tướng hữu hạn theo cost, tỉ lệ cost theo level | Tỉ lệ cost/pool lấy từ catalog |
| Bench / Board | Bench 9 ô; board 4 hàng (A–D) × 7 cột (1–7), ký hiệu `C4` = hàng C cột 4; giới hạn tướng trên board = level | Không có vị trí chiến thuật ảnh hưởng combat |
| Kinh tế | Thu nhập cơ bản, lãi (interest) theo mốc, streak, mua XP, level up | Hằng số lấy từ catalog `economy_rules` (mặc định minh hoạ, cần đối chiếu set) |
| Hợp nhất tướng | 3 bản cùng tên → nâng sao (★2, ★3) tự động | |
| Item | Item thành phần rơi theo lịch; trang bị lên tướng; ghép item hoàn chỉnh khi gắn 2 thành phần theo công thức catalog | Hiệu ứng item chỉ là hệ số cộng vào `power` |
| Augment | Tại vòng augment: đưa `simulator.augment_offer_count` (mặc định 3) lựa chọn theo tier; có thể chọn trong thời gian giới hạn, hết giờ → chọn ngẫu nhiên theo seed | Hiệu ứng augment = hệ số/tiền/item đơn giản theo catalog |
| Carousel / item-select | Pha chờ, agent chọn 1 trong N option (`carousel_options`) / vòng chọn item (`item_choices`) bằng `PICK_CAROUSEL`/`PICK_ITEM_CHOICE`; không chọn → mặc định theo seed | Không mô phỏng chọn theo thứ tự HP |
| Combat | **Đơn giản hoá**: `power = Σ(unit_base(cost) × star_mult × (1 + item_bonus) × trait_mult)` so với đối thủ; thắng/thua quyết định bởi `power` + nhiễu seed; sát thương = hằng theo stage + số tướng sống | Không có kỹ năng, mana, vị trí, target; công thức và hệ số trong `simulator.combat.*` |
| Loại người chơi | HP ≤ 0 → loại, xếp hạng theo thứ tự loại | |
| Đầu hàng | Agent gọi `SURRENDER` khi ≥ `surrender_at_stage` → trận kết thúc; `placement = số người còn sống` tại thời điểm đó | Quy tắc thật của TFT về đầu hàng không được tái tạo (OQ-06) |
| Thời gian | Tick `tick_rate_hz`; thời lượng pha tính theo giây ảo; `clock_mode` `realtime` hoặc `accelerated` | |
| Lỗi giả lập | Có hook inject lỗi (độ trễ, hành động bị từ chối, state hỏng) cho failure-injection | Chỉ bật ở môi trường test |

**Hợp đồng deterministic**: toàn bộ ngẫu nhiên đi qua một `Rng(seed)` duy nhất do simulator sở hữu; không dùng `random`/`time` toàn cục trong logic luật.

## 8. Xử lý lỗi và phục hồi

| Lớp lỗi | Ví dụ `error_code` | Xử lý |
|---|---|---|
| TRANSIENT | `ADAPTER_TIMEOUT`, `FRAME_CAPTURE_FAILED`, `INFERENCE_TIMEOUT` | Retry tại chỗ tối đa `recovery.transient_retries` với exponential backoff (`recovery.backoff_ms`), không đổi state |
| RECOVERABLE | `INFERENCE_WORKER_CRASHED` (restart + CPU fallback), `NO_VALID_STATE`, `STATE_STALE`, `STATE_INCONSISTENT`, `ILLEGAL_TRANSITION` (S), `MATCH_LOAD_TIMEOUT`, `QUEUE_TIMEOUT`, `INTENT_REJECTED_PRECONDITION` lặp lại | → `RECOVERING`: huỷ intent đang chờ, đọc lại state, đối chiếu, quay về `resume_state`; đếm `attempts` |
| FATAL | `MODEL_CONTRACT_MISMATCH`, `CFG_INVALID`, `SAFETY_VIOLATION`, `SCENARIO_INVALID`, `SIM_INVARIANT_BROKEN`, `STORAGE_WRITE_FAILED` (lặp) | → `ERROR` ngay; vẫn cố sinh báo cáo từ dữ liệu đã có |
| STOP | `STOP_REQUESTED` | → `STOPPED`; không retry, không recovery |

Quy tắc: (1) RECOVERING có tổng thời gian tối đa `recovery.max_total_seconds`; (2) lỗi tại `RECORDING` không được làm mất `MatchResult` – ghi tạm vào `results/pending/` rồi retry; (3) Mọi lỗi → event `ERROR_RAISED` với `error_code` và `context`; (4) không nuốt exception: lỗi không phân loại được = FATAL.

## 9. Mô hình tiến trình/luồng (ĐỀ XUẤT – gắn với tech stack, OQ-01)

- Backend một tiến trình, `asyncio` event loop: tick loop, API, WebSocket.
- Capture (R, L) ở worker thread riêng, đẩy `Frame` vào queue có giới hạn (`capture.queue_size`, drop-oldest để realtime không bị trễ tích luỹ).
- Recognition: suy luận model chạy ở **tiến trình tách riêng** (`InferenceWorker`, onnxruntime) có timeout/watchdog; treo/chết ⇒ restart + fallback CPU (R-11). Giao tiếp qua queue/pipe, không chia sẻ bộ nhớ với tiến trình game.
- `ScanScheduler` (trong luồng tick) quyết định vùng/detector theo phase + `round_schedule`; `frame_signature` bỏ qua frame trùng; hồ sơ `low` tự bật khi suy luận chậm (R-04).
- Capture mất stream ⇒ mở lại với backoff, log thưa (R-11). Nhả tài nguyên khi rảnh (`idle_release_seconds`).
- `window_locator` chạy polling nhẹ (`window_locator.poll_ms`), chỉ đọc (R-15).
- `StopSignal` (từ Safety Guard) là đối tượng thread-safe; **mọi vòng lặp** kiểm tra nó ở mỗi vòng.
- Hotkey STOP: listener **chỉ lắng nghe** (không gửi phím) chạy trong tiến trình backend, nằm ngoài các package bị cấm input (SAFETY §5).

## 10. Tech stack (ĐỀ XUẤT – CHỜ XÁC NHẬN, OQ-01, OQ-02, OQ-12)

| Lớp | Đề xuất | Lý do |
|---|---|---|
| Backend + simulator + recognition | Python 3.12, FastAPI, pydantic v2, uvicorn | Hệ sinh thái CV/OCR mạnh; pydantic cho schema/validation |
| Recognition | **Lai theo loại đối tượng (R-02, chốt OQ-02)**: OpenCV template matching + NCC (icon cố định), anchor + classifier nhỏ **ONNX Runtime** (thẻ lõi/augment), template chữ số hoặc OCR vùng nhỏ (EasyOCR/PaddleOCR/Tesseract – chọn qua benchmark) cho số; chạy ở tiến trình riêng | Đo bằng replay benchmark; không cần detector lớn toàn màn hình; không dùng model bên thứ ba |
| Capture (live) | Thư viện chụp màn hình chỉ đọc (vd `mss`, theo vùng/`ScanPlan`) + `window_locator` (4 hàm đọc Windows) | Chỉ đọc pixel; cần borderless windowed (người chơi tự đổi) |
| Realtime | WebSocket (FastAPI) | Đẩy state/gợi ý |
| Frontend | React + TypeScript + Vite | Khớp kỹ năng người dùng |
| Overlay | Cửa sổ top-level trong suốt riêng, always-on-top, **click-through**, **loại khỏi capture**; `overlay.backend: window` (mặc định; Electron hoặc Tauri, OQ-12): `contextIsolation:true`, `nodeIntegration:false`, preload tối thiểu; hoặc `overlay.backend: overwolf` (ow-electron/Overwolf SDK chính thức, tuỳ chọn, cần phê duyệt Overwolf + xác nhận Riot – V-24); **cấm** DLL injection/hook tự viết | Không hook vào game; tránh vòng phản hồi (R-07, R-16) |
| i18n | `apps/dashboard/src/i18n/vi.json`; backend chỉ phát `message_key` + `params` | Giao diện tiếng Việt (RV-08) |
| Scenario/config | YAML + JSON Schema/pydantic | Dễ đọc, validate được |
| Test | pytest, hypothesis, pytest-asyncio; Vitest + Playwright cho frontend | |
| Chất lượng | ruff, mypy --strict, import-linter | NFR-01, NFR-11 |

**Phương án thay thế: NestJS (TypeScript toàn stack)** – ưu: một ngôn ngữ cho cả repo (người dùng đã quen TS/NestJS), chia sẻ type giữa FE/BE; nhược: hệ sinh thái CV/OCR kém hơn Python (opencv4nodejs, tesseract.js chậm và khó bảo trì), nhiều khả năng vẫn phải thêm sidecar Python cho recognition → hai runtime. **Khuyến nghị: Python core + React; dùng JSON Schema sinh type TS từ pydantic để chia sẻ model.** Chọn phương án khác chỉ thay đổi phần "Triển khai" của CURSOR_IMPLEMENTATION_GUIDE, không đổi kiến trúc/module/hợp đồng.

**Cập nhật v2 (R-17, OQ-01)**: nghiên cứu CoachingTFT cho thấy pipeline kiểu này (onnxruntime-node + canvas, worker/utility process) **chạy được hoàn toàn trên Node/Electron**, nên **TypeScript toàn stack khả thi** cho nhận diện dựa model/NCC đơn giản. Tuy nhiên template matching/OCR nặng và công cụ gán nhãn vẫn thuận Python. **Giữ khuyến nghị Python core + React**; nếu chọn NestJS thì dùng `onnxruntime-node` + worker thread/utility process, **không** dùng `tesseract.js` trên đường nóng. Quyết định cuối thuộc về người dùng (OQ-01: khuyến nghị đã gửi, chờ xác nhận cuối).

## 11. Triển khai

| Môi trường | Thành phần | Ghi chú |
|---|---|---|
| `dev` | Backend + dashboard local, simulator tốc độ cao | Log DEBUG |
| `test` | CI, headless, seed cố định, virtual/accelerated clock | Không cần màn hình |
| `sim` | Chạy phiên 20 trận simulator | Báo cáo đầy đủ |
| `live-advisor` | Máy Windows chạy client TFT + backend + overlay | Startup guard bắt buộc |

## 12. Quyết định kiến trúc (ADR rút gọn)

| ADR | Quyết định | Lý do | Hệ quả |
|---|---|---|---|
| ADR-1 | Decision modules thuần | Test không cần game; tái dùng 3 mode | Cần `DecisionContext` chứa catalog/scenario |
| ADR-2 | Read-only enforced bằng kiểu + guard + test | Giảm rủi ro vi phạm | Không có "cờ bật execute" |
| ADR-3 | State machine thuộc Session Manager | Tránh module thứ 10 chỉ để chạy FSM | Session Manager lớn → tách file |
| ADR-4 | Simulator cung cấp `GameState` trực tiếp | Tách việc đo recognition (R) khỏi việc kiểm thử luồng (S) | Chưa kiểm tra nhận diện end-to-end trên S (OQ-13: có nên render frame từ simulator) |
| ADR-5 | `PLACE_UNIT` thuộc Resource Management | Giữ đúng 9 module; slot board là tài nguyên | OQ-10: có thể tách `BoardManagement` |
| ADR-6 | `policy_profile` + cờ tính năng bất biến; mặc định realtime tắt (R-01, R-14) | Chính sách Riot hạn chế gợi ý theo state hiện tại; không thể "sửa sau" | Có thêm `FeaturePolicy`, G-13, V-18…V-20; Live ở `personal_local` chỉ quan sát/ghi |
| ADR-7 | Nhận diện lai theo loại đối tượng; model nhỏ ONNX chỉ khi cần (R-02, R-10) | Tránh phụ thuộc model lớn; dễ retrain theo set | Cần `LayoutProfile` chuẩn hoá, catalog giàu (R-09), tập nhãn tự dựng |
| ADR-8 | Suy luận ở tiến trình riêng + watchdog (R-11) | Cô lập treo/văng khỏi tick loop | Thêm `INFERENCE_*` errors, restart/fallback CPU |
| ADR-9 | Overlay click-through, loại khỏi capture; backend `window` (mặc định) hoặc `overwolf` (chính thức, tuỳ chọn, cần phê duyệt) (R-07; quyết định 15/12/2026) | Tránh vòng phản hồi; không có DLL injection/hook tự viết | Checklist S-15 + S-18 + S-22; V-24; G-15 |
| ADR-12 | `game_config_tool` tách riêng, người dùng kích hoạt, chỉ `WindowMode` (R-15; quyết định 15/12/2026) | Đường live giữ read-only tuyệt đối nhưng vẫn giúp bật borderless | G-16, S-21, OQ-19 |
| ADR-10 | Vision là mặc định; Overwolf GEP là `StateSource` **tuỳ chọn, chỉ đọc** (`live.state_source: vision\|gep\|hybrid`) (R-08; OQ-02b; quyết định 15/12/2026) | GEP cho state có cấu trúc, ít tải CPU nhưng chỉ phủ một phần (không khay đồ/thẻ lõi) và cần Overwolf approval + tuân thủ Riot | `adapters_gep`, `FieldReading.source`, G-15, V-25; backend Python không phụ thuộc SDK |
| ADR-11 | Session Manager sở hữu duy nhất transition + event chuyển trạng thái (RV-02) | Tránh hai module cùng phát `SURRENDER_TRIGGERED` | Scenario chỉ trả intent; AC chỉ phát event intent |


## 13. Tham khảo từ CoachingTFT (nghiên cứu v2 – chỉ ý tưởng kiến trúc)

Nguồn: research/COACHINGTFT_TEARDOWN.md (phân tích kiến trúc ứng dụng thương mại bên thứ ba; **không sao chép mã/model/dữ liệu** – SAFETY §1.2 mục 8). Bảng dưới là ánh xạ **ý tưởng → quyết định của dự án**:

| Ý tưởng quan sát được | Quyết định trong dự án | Mã | Nơi áp dụng |
|---|---|---|---|
| Tách edition cắt tính năng theo kênh | `policy_profile` + `FeaturePolicy` + bootstrap không dựng feature tắt | R-01, R-14 | SAFETY §2.2, MODULE_SPEC §11.2/§11.9, CONFIGURATION §3/§5 |
| Detector nhỏ + template/NCC theo vùng thay vì model lớn | Nhận diện lai theo loại đối tượng | R-02 | MODULE_SPEC §3, §10 trên |
| Toạ độ chuẩn hoá theo chiều cao, anchor học được | `LayoutProfile` nền 1080p + anchor | R-03 | MODULE_SPEC §3, CONFIGURATION §8 |
| Quét theo phase, cache theo chữ ký frame | `ScanScheduler`, `frame_signature`, hồ sơ `low` | R-04 | MODULE_SPEC §3, CONFIGURATION §3 |
| Ngưỡng + margin, xác nhận nhiều frame | `FieldReading`, "không đoán" cụ thể | R-05 | DATA_FLOW §2.1, MODULE_SPEC §3 |
| Suy stage từ cấp, bỏ dữ liệu cũ | Stage fallback có gắn cờ, `spectating`, `started_mid_match` | R-06 | GAMEPLAY_WORKFLOW §3/§7/§10 |
| Overlay top-level click-through, capture-guard (và gói overlay qua Overwolf) | Overlay loại khỏi capture; backend `window` mặc định, `overwolf` chính thức tuỳ chọn (không tự viết injection) | R-07 | MODULE_SPEC §11.7, SAFETY §7.1–7.2 |
| GEP làm nguồn state | `StateSource` tuỳ chọn chỉ đọc (`adapters_gep`), vision vẫn mặc định; dùng schema GEP đặt tên trường | R-08 | MODULE_SPEC §11.13, SAFETY §7.2, OQ-02b |
| Meta/catalog giàu | Data Catalog theo set | R-09 | MODULE_SPEC §11.3 |
| Pipeline dữ liệu tự dựng | Train 2 bước, tự gán nhãn | R-10 | TESTING_PLAN §7 |
| Worker tách riêng, watchdog | `InferenceWorker` + restart/fallback | R-11 | §9 trên |
| Health/crash log, sample có lọc | `HealthReporter`, `HEALTH_SUMMARY` | R-12 | MODULE_SPEC §10.1 |
| Match timeline/recorder | `timeline`, `clip_recorder` opt-in | R-13 | MODULE_SPEC §10.2/§11.11 |
| Ghi `game.cfg` (nút "Chuyển Không viền"), telemetry, IPC lỏng | `game.cfg`: **cho phép dạng tiện ích riêng** `game_config_tool` (chỉ khi game tắt, sao lưu, xác nhận, log, khôi phục; không nằm trong đường live). **Không làm**: telemetry, IPC lỏng (`contextIsolation:true`) | R-15, R-16 | SAFETY §7.3/§8, MODULE_SPEC §11.12 |
| Meta/model/dữ liệu của CoachingTFT | **Không tái sử dụng** (bản quyền – quyết định 15/12/2026); tự huấn luyện + Community Dragon/nguồn công khai | R-10 | TESTING_PLAN §7, SAFETY §1.2 mục 8 |
| Pipeline chạy trên Node | Tín hiệu cho OQ-01; giữ Python | R-17 | §10 trên |

**Không áp dụng**: mọi thành phần thương mại hoá/bảo vệ (gói thành viên, mã hoá model, chặn debug), telemetry/quảng cáo, và bất kỳ kỹ thuật nào tiếp cận bộ nhớ/hook **tự viết**.

**Quyết định của người dùng ngày 15/12/2026 (áp dụng cho §13 và toàn bộ v2)**: (1) overlay/GEP **chỉ qua nền tảng Overwolf chính thức** là tuỳ chọn được phép (`overlay.backend`, `live.state_source`), cần phê duyệt Overwolf + tuân thủ Riot; DLL injection/hook tự viết vẫn cấm; (2) sửa `game.cfg` được phép **chỉ** như tiện ích người dùng kích hoạt; (3) model/dữ liệu meta của CoachingTFT **không** tái sử dụng; (4) Live không gửi chuột/bàn phím, không đọc/ghi bộ nhớ game; tự động hoá chỉ ở simulator.
