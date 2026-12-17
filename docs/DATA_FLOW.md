# DATA_FLOW – Mô hình dữ liệu và luồng dữ liệu

## 1. Nguyên tắc
- Mọi dữ liệu trao đổi giữa module là **model có schema** (pydantic/JSON Schema), có `schema_version`; phía frontend sinh type TS từ JSON Schema.
- Model bất biến (immutable) sau khi tạo; module không sửa object của module khác.
- Một chiều: `Observation → GameState → ActionIntent[] → ActionResult/Suggestion → Event → Report`.
- ID: `session_id = ses_<yyyyMMddHHmmss>_<rand4>`, `match_id = <session_id>_m<nn>`, `intent_id = <match_id>_i<seq>`, `event_id = ULID`.
- **i18n (RV-08)**: backend không nhúng câu chữ hiển thị; gợi ý/cảnh báo mang `message_key` + `params`, dashboard/overlay render bằng `apps/dashboard/src/i18n/vi.json` (mặc định tiếng Việt; thêm ngôn ngữ = thêm file, không sửa code).
- Chỉ số hiển thị cho người (ô shop, augment) là **1-based** (`display_index = index + 1`); nội bộ **0-based**. Ô board ký hiệu `<hàng A–D><cột 1–7>` (vd `C4`).

## 2. Mô hình dữ liệu cốt lõi

### 2.1 GameState
```ts
// R-05: mỗi trường nhận diện mang bằng chứng, không chỉ một số confidence
interface FieldReading<T> {
  value: T | null;            // giá trị ứng viên của frame hiện tại
  confidence: number;         // 0..1 (top-1)
  second_best: T | null;      // ứng viên thứ hai (debug/benchmark)
  margin: number | null;      // confidence(top1) − confidence(top2)
  weak: boolean;              // true nếu confidence < ngưỡng loại đối tượng HOẶC margin < recognition.min_margin HOẶC lớp ngoài catalog của set (old-season)
  derived?: boolean;          // true nếu suy luận dự phòng (vd stage suy từ cấp) – giảm tin cậy, UI gắn cờ
  source?: "vision" | "gep" | "derived" | "simulator";   // nguồn của giá trị (OQ-02b: GEP tuỳ chọn, chỉ đọc; hybrid ghép theo trường). Mâu thuẫn gep↔vision ⇒ weak=true
}
interface GameState {
  schema_version: 2;
  source: Mode;                              // "simulator" | "replay" | "live_advisor"
  session_id: string; match_id: string;
  tick: number;                              // S: tick sim; R/L: frame index
  ts: string;                                // ISO-8601, kèm offset
  stage: { stage: number; round: number; label: StageLabel } | null;
  phase: Phase;
  hp: number | null;
  gold: number | null;
  level: number | null; xp: number | null; xp_to_next: number | null;
  streak: number | null;                     // +thắng / −thua
  players_alive: number | null;
  board: UnitInstance[];                     // tối đa = level
  bench: (UnitInstance | null)[];            // độ dài `bench_size` (từ catalog `economy_rules`, mẫu 9)
  shop: (ShopSlot | null)[];                 // độ dài `shop_size` (từ catalog `economy_rules`, mẫu 5)
  items: ItemInstance[];                     // item đang giữ (khay đồ + đang gắn)
  offered_augments: AugmentOffer[];          // ≤ simulator.augment_offer_count (mặc định 3), rỗng nếu không ở vòng augment
  chosen_augments: string[];                 // augment_id
  carousel_options: CarouselOption[];        // vòng carousel (rỗng nếu không ở carousel)         – R-xx use case carousel
  item_choices: ItemChoice[];                // màn chọn đồ (rỗng nếu không có)                    – use case item-select
  spectating: boolean;                       // đang xem bàn người khác ⇒ hint bị ẩn (R-06)
  started_mid_match: boolean;                // bắt đầu quan sát giữa trận ⇒ bỏ dữ liệu cũ tới `confirm_frames` (R-06)
  readings: Record<string, FieldReading<unknown>>;  // theo trường: "gold","hp","stage","shop.2","augment.0","tray.3","board.C4"... Với source = simulator: rỗng, coi như confidence = 1, weak = false
  derived_fields: string[];                  // trường được suy luận dự phòng, vd ["stage"]
  frame_ref: string | null;                  // R/L: tham chiếu frame (không chứa pixel)
  state_hash: string;                        // hash nội dung quyết định (dùng cho tính hết hạn của intent)
}
type BoardPos = { zone: "board"; row: "A"|"B"|"C"|"D"; col: 1|2|3|4|5|6|7 };
type BenchSlot = { zone: "bench"; index: number };
interface UnitInstance { unit_id: string; champion_id: string; star: 1|2|3; position: BoardPos | BenchSlot; item_ids: string[] }
interface ShopSlot { slot: number; champion_id: string; cost: number }
interface ItemInstance { item_instance_id: string; item_id: string; holder_unit_id: string | null }
interface AugmentOffer { index: number; augment_id: string | null; name_raw: string | null; tier: string | null }
interface CarouselOption { index: number; champion_id: string | null; item_ids: string[] }
interface ItemChoice { index: number; item_id: string | null }
```
Quy tắc **"không đoán" (R-05)**:
- Giá trị top-level (`gold`, `shop[i]`, `offered_augments[i].augment_id`…) là giá trị **đã chấp nhận**: chỉ đổi khi cùng một ứng viên đạt `recognition.confirm_frames` frame liên tiếp (hoặc qua kiểm tra nhất quán với `prev` – HP không tăng, stage không lùi…) và `weak=false`.
- `weak=true` ⇒ giá trị top-level là `null`, UI hiển thị nhãn `recognition.weak` ("chưa nhận chắc"), **không** gán hạng, **không** sinh intent dựa trên trường đó (module quyết định trả `NOOP` lý do `FIELD_WEAK`).
- Lớp ngoài catalog của set hiện tại (danh sách `old_season_classes`, R-09) ⇒ `weak=true` + event `UNKNOWN_CATALOG_KEY` nếu là tên chưa biết.
- `derived=true` (vd stage suy từ cấp, R-06) chỉ được dùng cho gating phase/hiển thị, **không** đủ làm căn cứ cho intent có chi phí.
Bất biến (`StateValidator`): `gold ≥ 0`, `0 ≤ hp ≤ hp_max`, `len(board) ≤ level`, mọi `unit_id` duy nhất, `len(offered_augments) ≤ simulator.augment_offer_count`, trường `null` ⇒ (source = simulator: không xảy ra) hoặc `readings[k].weak = true` hoặc chưa từng thấy. Tên trường GameState tham chiếu schema công khai của các nguồn dữ liệu trận hiện có để đặt tên (R-08), nhưng **không** phụ thuộc chúng.

### 2.2 ActionIntent / ActionResult / Suggestion
```ts
type ActionType = "BUY_CHAMPION"|"SELL_CHAMPION"|"PLACE_UNIT"|"REROLL_SHOP"|"BUY_XP"
                | "EQUIP_ITEM"|"SELECT_AUGMENT"|"PICK_CAROUSEL"|"PICK_ITEM_CHOICE"|"SURRENDER"|"NOOP";

type IntentParams =
  | { type: "BUY_CHAMPION"; shop_slot: number }
  | { type: "SELL_CHAMPION"; unit_id: string }
  | { type: "PLACE_UNIT"; unit_id: string; to: BoardPos | BenchSlot }
  | { type: "REROLL_SHOP" } | { type: "BUY_XP" }
  | { type: "EQUIP_ITEM"; item_instance_id: string; unit_id: string }
  | { type: "SELECT_AUGMENT"; index: number }
  | { type: "PICK_CAROUSEL"; option_index: number }
  | { type: "PICK_ITEM_CHOICE"; option_index: number }
  | { type: "SURRENDER"; reason: "scenario_milestone" }
  | { type: "NOOP"; reason_code: string };   // vd FIELD_WEAK, AUGMENT_UNREADABLE, POOL_EXHAUSTED

interface ActionIntent {
  intent_id: string;
  params: IntentParams;                      // params.type = ActionType
  source_module: "item_management"|"resource_management"|"augment_selection"|"gameplay_scenario";
  priority: number;                          // SURRENDER 100 > SELECT_AUGMENT 90 > PICK_CAROUSEL/PICK_ITEM_CHOICE 60 > EQUIP_ITEM 50 > BUY_CHAMPION/PLACE_UNIT 40 > BUY_XP/REROLL_SHOP 30 > SELL_CHAMPION 20 (mặc định; cấu hình trong scenario)
  created_tick: number; expires_tick: number;
  based_on_state_hash: string;
  reason_code: string; reason_text: string;  // giải thích cho log (không hiển thị trực tiếp; UI dùng message_key)
  scores?: Record<string, number>;           // vd điểm augment
}
interface ActionResult {
  intent_id: string;
  status: "EXECUTED" | "SUGGESTED" | "REJECTED" | "FAILED" | "CANCELLED";
  error_code?: ErrorCode; detail?: string;   // CANCELLED + detail "FEATURE_DISABLED_BY_POLICY" khi cờ tính năng tắt
  executed_tick?: number;
  effect?: { gold_delta?: number; state_hash_after?: string };
}
// Stale mid-batch (giữ nguyên 17/12/2026): snapshot state_hash cho cả batch; sau EXECUTED đầu,
// SimulatorAdapter reject intent sau với detail "intent is stale". Không cắt batch.
// Intent bị loại được lên kế hoạch lại sau 2–4 tick. MatchResult.rejected_intents đếm reject
// phía adapter (stale mid-batch + precondition adapter); rate-limit controller là INTENT_REJECTED
// riêng — probe "69 stale" thực tế gồm cả hai nguồn event, không chỉ field MatchResult.
type AdvisorFeature =                        // R-01: nhóm tính năng Live
  | "static_reference" | "post_game_report"                       // nhóm A (tĩnh/trước trận) và B (hậu trận)
  | "augment_hint" | "shop_marks" | "item_craft" | "board_hint"   // nhóm C – schema; trên live không xây (D-5); dùng simulator
  | "economy_hint" | "carousel" | "item_select" | "milestone_notice";
interface Suggestion {
  suggestion_id: string; intent_id: string;
  feature: AdvisorFeature;                   // phải được bật; nếu không ⇒ Action Controller không publish
  kind: "ACTION" | "NOTICE" | "WARNING";
  message_key: string; params: Record<string, string | number>;   // vd "suggest.buy_champion" {champion, slot:3}; "suggest.place_unit" {champion, cell:"C4"}; "suggest.pick_augment" {index:2}
  target: ("dashboard"|"overlay"|"log")[];
  ttl_ms: number; based_on_state_hash: string;
  weak_inputs: string[];                     // trường weak liên quan (nếu có) để UI hiện cảnh báo
}
```
**Bảng intent → feature (nguồn duy nhất cho cổng tính năng):**

| `ActionType` | `AdvisorFeature` | Nhóm |
|---|---|---|
| `SELECT_AUGMENT` | `augment_hint` | C |
| `BUY_CHAMPION` | `shop_marks` | C |
| `EQUIP_ITEM` | `item_craft` | C |
| `PLACE_UNIT` | `board_hint` | C – **chỉ simulator** (OQ-15 / D-5); không live |
| `BUY_XP`, `REROLL_SHOP`, `SELL_CHAMPION` | `economy_hint` | C – chỉ simulator / không live (D-5) |
| `PICK_CAROUSEL` | `carousel` | C – chỉ simulator (OQ-15 / D-5) |
| `PICK_ITEM_CHOICE` | `item_select` | C – chỉ simulator (OQ-15 / D-5) |
| `SURRENDER` | — (EXECUTE sim only) | Live **không** `milestone_notice` (OQ-09 / D-5) |
| (tham chiếu tĩnh từ catalog: bảng recipe, danh sách comp) | `static_reference` | A |
| (timeline/báo cáo sau trận) | `post_game_report` | B |

Quy tắc: `ActionResult.status = SUGGESTED` **chỉ** tồn tại khi `mode = SUGGEST_ONLY` và feature tương ứng đang bật; `EXECUTED` **chỉ** khi `adapterType = simulator` (khi đó mọi feature "advisor" không áp dụng – simulator luôn thực thi).

### 2.3 MatchResult
```ts
type MatchEndReason = "ELIMINATED" | "VICTORY" | "SURRENDERED" | "STOPPED" | "ERROR" | "CLIP_END";   // RV-03: lý do kết thúc TRẬN
interface MatchResult {
  schema_version: 2;
  match_id: string; session_id: string; index: number;          // index trận trong phiên, bắt đầu 1
  mode: Mode; seed: number | null; clip_id: string | null;
  started_at: string; ended_at: string; duration_s: number;
  status: "COMPLETE" | "INCOMPLETE";
  match_end_reason: MatchEndReason;
  placement: number | null;                                     // 1..8; null nếu INCOMPLETE
  hp_final: number | null; final_stage: StageLabel | null;
  actions: Record<ActionType, number>;                          // executed (S) hoặc suggested (R/L)
  rejected_intents: number; errors_count: number; recoveries_count: number;
  augments_chosen: string[]; gold_spent: number | null;
  timeline: RoundMilestone[];                                   // R-13: mốc theo round, dựng từ state quan sát
  recognition: RecognitionStats | null;                         // R/L
}
interface RoundMilestone {
  stage: StageLabel; kind: "ROUND_RESULT" | "LEVEL_UP" | "AUGMENT_CHOSEN" | "SURRENDER" | "MATCH_END";
  detail: Record<string, unknown>;        // vd {won:true}, {level:6}, {augment_id}
  tick: number; ts: string; derived: boolean;     // derived = suy ra từ state, không phải sự kiện trực tiếp
}
interface RecognitionStats {
  frames: number; low_conf_frames: number; weak_field_rate: Record<string, number>;   // tỉ lệ weak theo loại trường
  field_accuracy: Record<string, number> | null;                                      // chỉ R có nhãn
  latency_ms_p50: number; latency_ms_p95: number; perf_profile_switches: number; inference_restarts: number;
}
```

### 2.4 SessionRecord
```ts
type SessionEndReason = "COMPLETED" | "LIMIT_REACHED" | "ADVISE_LIMIT" | "STOPPED" | "ERROR";   // RV-03 + v2.1: lý do kết thúc PHIÊN
// LIMIT_REACHED: S/R đủ max_matches_per_session.
// ADVISE_LIMIT: L đủ live.max_matches_advised (sau khi ghi MatchResult trận thứ N → SESSION_END ngay; không còn trạng thái "tắt gợi ý nhưng vẫn quan sát" – v2.1 / quyết định 2026-12-15).
// COMPLETED: replay hết clip (guard dataset_exhausted sau RESULT_RECORDED, hoặc MATCH_ENDED từ QUEUEING/LOADING), hoặc người dùng kết thúc phiên live (khi không có advise_limit / chưa đạt).
// CLIP_END (MatchEndReason): ReplayAdapter đánh dấu dataset_exhausted và đẩy MATCH_ENDED khi hết frame đọc được.
// STOPPED: STOP khẩn cấp. ERROR: FATAL hoặc recovery cạn.
// Video replay decode: ngoài phạm vi P5 (stub skip video_stub) — ĐỀ XUẤT – CHỜ XÁC NHẬN.
interface SessionRecord {
  schema_version: 2;
  session_id: string; environment: "dev"|"test"|"sim"|"live-advisor"; adapter_type: Mode;
  policy_profile: "study_only" | "personal_local" | "riot_approved";       // R-01
  enabled_features: AdvisorFeature[];                                       // cờ hiệu lực sau khi nạp config (bất biến)
  config_hash: string; scenario_id: string; tft_set: string;
  max_matches: number | null;                 // S, R: session.max_matches_per_session; L: luôn null (RV-04)
  advise_limit: number | null;                // chỉ L: live.max_matches_advised (null = không giới hạn); S, R: null
  advised_matches: number;                    // chỉ L: số trận đã ghi nhận trong phiên (đếm tới advise_limit)
  surrender_at_stage: StageLabel | null;
  started_at: string; ended_at: string | null;
  state: SessionState;                        // trạng thái hiện tại của state machine
  session_end_reason: SessionEndReason | null;
  matches_done: number; match_ids: string[];
  stop_info: { source: string; reason: string; at: string } | null;
  error_info: { code: ErrorCode; message: string } | null;
}
```
Ở Live: khi trận thứ N (`advise_limit = live.max_matches_advised`) đã được ghi nhận (`RESULT_RECORDED`), Session Manager phát `ADVISE_LIMIT_REACHED` rồi chuyển **`SESSION_END`** với `session_end_reason=ADVISE_LIMIT` (cùng pattern với `LIMIT_REACHED` ở simulator – ARCH §5.1). **Không** giữ phiên ở trạng thái "tắt gợi ý nhưng vẫn quan sát". `max_matches` không bao giờ đặt ở Live (RV-04; hành vi ADVISE_LIMIT chốt v2.1).

### 2.5 Event
```ts
interface Event {
  schema_version: 2;
  event_id: string; ts: string;
  session_id: string | null; match_id: string | null; tick: number | null;
  module: string;                             // ID module (MODULE_SPECIFICATION §1)
  level: "DEBUG"|"INFO"|"WARN"|"ERROR";
  type: EventType;
  session_state: SessionState | null;
  correlation_id: string | null;              // thường = intent_id
  payload: Record<string, unknown>;           // đã lọc theo logging.redact_keys và logging.payload_sample_allow (R-12)
}
```

## 3. Danh mục `EventType` (chuẩn) và module phát sinh

**Nguyên tắc sở hữu (RV-02):** module thuần (Gameplay Scenario, Item/Resource/Augment, Data Catalog lookup) **không phát event** — chúng trả dữ liệu (intent, `Diagnostic`, `milestonesReached`). `Session Manager` là **chủ sở hữu duy nhất** của mọi **transition** của state machine và của mọi **event chuyển trạng thái/vòng đời** (`STATE_TRANSITION`, `SURRENDER_TRIGGERED`, `SCENARIO_MILESTONE_REACHED`, `AUGMENT_*`, `MATCH_*`…). `Action Controller` chỉ phát event của **intent** (`INTENT_*`, `SUGGESTION_PUBLISHED`, `FEATURE_DISABLED_BY_POLICY`).

| Nhóm | EventType | Module phát |
|---|---|---|
| Phiên | `CONFIG_LOADED`, `SAFETY_CHECK_PASSED`, `SAFETY_VIOLATION` | `config` / `safety_guard` (gọi từ `bootstrap`) |
| Phiên | `SESSION_STARTED`, `SESSION_REJECTED`, `SESSION_ENDED`, `STATE_TRANSITION`, `OBSERVE_RESYNC` | `session_manager` |
| Trận | `MATCH_STARTED`, `MATCH_ENDED`, `RESULT_RECORDED` (sau khi `reporting` lưu xong), `ROUND_MILESTONE` | `session_manager` |
| Trận | `SCENARIO_MILESTONE_REACHED` (từ `ScenarioDirective.milestonesReached`), `SURRENDER_TRIGGERED` (sau khi nhận `ActionResult(SURRENDER, EXECUTED)` hoặc tín hiệu `MATCH_ENDED(SURRENDERED)` từ adapter) | `session_manager` |
| Nhận diện | `RECOGNITION_RESULT` (DEBUG), `RECOGNITION_LOW_CONFIDENCE`, `RECOGNITION_STALE` (trường không cập nhật quá `monitoring.stale_state_seconds`), `UNKNOWN_CATALOG_KEY` (tên/ID chưa có trong catalog), `INFERENCE_WORKER_RESTARTED`, `PERF_PROFILE_CHANGED` | `game_state_recognition` |
| Capture | `CAPTURE_REOPENED` (backoff, log thưa: lần 1 rồi mỗi `capture.reopen_log_every` lần) | `adapters_live_advisor` |
| Nguồn GEP (tuỳ chọn) | `GEP_SOURCE_CONNECTED`, `GEP_SOURCE_LOST` | `adapters_gep` |
| Tiện ích game.cfg (tiến trình riêng) | `GAME_CONFIG_CHANGED`, `GAME_CONFIG_RESTORED`, `GAME_CONFIG_REFUSED` | `game_config_tool` (ghi log vào `logs/gamecfg/`, không nằm trong phiên) |
| Quyết định/hành động | `INTENT_CREATED` | `session_manager` (DecisionPipeline) |
| Quyết định/hành động | `INTENT_REJECTED` (kể cả log `CANCELLED` kèm `intent_id`+`reason`), `INTENT_EXECUTED`, `INTENT_FAILED`, `SUGGESTION_PUBLISHED`, `FEATURE_DISABLED_BY_POLICY` (mẫu thưa) | `action_controller` |
| Quyết định/hành động | `AUGMENT_OFFERED`, `AUGMENT_SELECTED`, `AUGMENT_TIMEOUT`, `POOL_EXHAUSTED` (từ `Diagnostic`) | `session_manager` |
| Simulator (domain log, không phải lifecycle RV-02) | `POOL_EXHAUSTED` khi shop rút hết pool (`simulator/rules/shop.py`) | `simulator` — khác với `POOL_EXHAUSTED` lifecycle/Diagnostic do Session Manager phát |
| Giám sát | `NO_VALID_STATE` (không có state hợp lệ quá `recognition.no_valid_state_seconds`), `ADVISE_LIMIT_REACHED` | `session_manager` |
| Sức khoẻ | `HEALTH_SUMMARY` (định kỳ `logging.health_summary_seconds`: mỗi trường cập nhật lần cuối khi nào/bao nhiêu lần, số frame, weak rate, latency, restarts) | `app_logging` (HealthReporter, các module đăng ký probe) |
| Lỗi/phục hồi | `ERROR_RAISED`, `RECOVERY_STARTED`, `RECOVERY_SUCCEEDED`, `RECOVERY_EXHAUSTED` | `session_manager` |
| Điều khiển | `STOP_REQUESTED` | `safety_guard` |
| Điều khiển | `STOP_COMPLETED` | `session_manager` |
| Ghi hình | `CLIP_RECORDING_STARTED`, `CLIP_RECORDING_STOPPED` | `clip_recorder` |
| Báo cáo | `REPORT_GENERATED` | `reporting` |

**Lược đồ `Event.payload` có lọc (R-12):** chỉ khoá trong `logging.payload_sample_allow` (allowlist, mặc định các trường số/enum an toàn) được ghi nguyên văn; giá trị khác thay bằng `"…"`; tối đa `logging.max_payload_samples_per_match` dòng mẫu DEBUG mỗi trận; lần đầu thấy mỗi `(feature, key)` chỉ ghi độ dài.

## 4. Lưu trữ (đường dẫn cấu hình được, tương đối `code/`)

| Dữ liệu | Đường dẫn mặc định | Định dạng | Ghi chú |
|---|---|---|---|
| Event log | `logs/<session_id>/events.jsonl` | JSONL, mỗi dòng một `Event` | Xoay vòng theo `logging.rotation_mb`; cắt nửa đầu khi vượt `logging.main_log_cap_mb` (log tổng hợp) |
| Crash log | `logs/crash/<ts>.json` | JSON | uncaught exception, worker nhận diện chết (kèm RAM trống) |
| Kết quả trận | `results/<session_id>/match_<nn>.json` | JSON (kèm `timeline`) | Ghi nguyên tử |
| Phiên | `results/<session_id>/session.json` | JSON | Cập nhật sau mỗi trận |
| Pending (lỗi ghi) | `results/pending/` | JSON | Retry khi khởi động |
| Báo cáo | `reports/<session_id>/report.{json,md,html}` | | Có mục timeline (R-13) |
| Dataset replay | `datasets/replay/<clip_id>/…` + `labels.jsonl` | ảnh/video + nhãn | Chỉ local; SAFETY §8 |
| Sao lưu game.cfg | `data/game_cfg_backups/game.cfg.<ts>.bak` (+ băm) | bản sao | Chỉ do `game_config_tool` tạo (R-15); cục bộ |
| Clip tự ghi (opt-in) | `datasets/recordings/<clip_id>/` | chuỗi PNG hoặc MP4 + `meta.json` | Chỉ khi `privacy.store_frames=true`; xoá theo `privacy.retention_days` |
| Catalog cache | `data/catalog_cache/<tft_set>/` | JSON (aliases, recipes, round_schedule…) | R-09 |
| Catalog versioned (D-6) | `data/catalog_cache/<tft_set>/<patch>/` | JSON + manifest | `meta_sync` static (sau P1); giữ bản cũ cho replay |
| Meta stats snapshot (D-6) | `data/meta_snapshots/<patch>/` | JSON ẩn danh (avg placement / top4 / pick rate) | **Không** Legend WR; Live **khoá** snapshot khi bắt đầu trận; aggregator trước P6 |
| Thư viện mẫu | `data/templates/<tft_set>/` (+ `manifest.json`) | PNG/NPY | Sinh bằng script từ icon catalog; prune theo set |
| Model ONNX | `data/models/<tft_set>/` (+ `model_contract.json`: kênh output, danh sách lớp) | ONNX | Tự huấn luyện; kiểm tra hợp đồng lúc nạp (R-05, R-10) |
| Anchor học được | `data/anchors/<layout>_<WxH>.json` | JSON | R-03; có thể xoá, fallback về mặc định |

Chi tiết đường dẫn / vòng đời catalog–meta: [DATA_STORAGE.md](DATA_STORAGE.md).

## 5. Pipeline mỗi tick/frame

```mermaid
flowchart LR
  SS[ScanScheduler.plan - theo phase] --> O[adapter.observe]
  O --> K{kind}
  K -->|state| V[StateValidator]
  K -->|frame| FS{frame_signature giống?}
  FS -->|có| CACHE[dùng lại readings]
  FS -->|không| R[recognize: hybrid theo loại đối tượng]
  R --> N[N-frame confirm + weak/margin]
  CACHE --> V
  N --> V
  V --> SM[update + detect transition - SessionManager]
  SM --> D[ScenarioEngine.directive]
  D --> SI[scenarioIntents]
  D --> DP[DecisionPipeline: chỉ module của feature đang bật ở live]
  SI --> AC[ActionController.submit]
  DP --> AC
  AC --> FG{FeaturePolicy.allows?}
  FG -->|EXECUTE sim| EX[SimulatorAdapter.execute]
  FG -->|SUGGEST_ONLY + bật| AO[AdvisorOutput.publish]
  FG -->|tắt| DROP[CANCELLED: FEATURE_DISABLED_BY_POLICY]
  EX --> RES[ActionResult]
  RES --> SM
  EX --> EV[events]
  AO --> EV
  EV --> UI[Dashboard / Overlay via WS]
  EV --> LG[(events.jsonl)]
```

- `ScanPlan` (từ `ScanScheduler`): danh sách `RegionId` cần chụp + detector cần chạy + hạn chạy kế tiếp, suy từ `phase` hiện tại và `round_schedule` của catalog (R-04, R-06). Adapter chỉ chụp **vùng cần** (`mss` region), không chụp full-frame mặc định.
- `frame_signature`: băm khung/vùng; trùng ⇒ bỏ qua suy luận (R-04). **P5 H1 (chọn adjacent-only):** `ThumbnailCache.seen` chỉ khi chữ ký trùng frame *liền trước*. Thumbnail 16×16 có thể trùng giữa frame khác nhau nên không cache raw theo mọi chữ ký đã gặp (sẽ trả raw frame khác). Giữ `thumbnail_cache` bật.
- **F-22 `NO_VALID_STATE`:** watchdog chỉ tích luỹ thời gian ở session in-game (PLANNING / AUGMENT_SELECT / COMBAT / CAROUSEL / IN_GAME). **Không** đếm ở QUEUEING/LOADING (dùng `timeouts.queue_seconds` / `timeouts.load_seconds`). Sau mỗi lần bắn phải `reset()` để chu kỳ kế tiếp bắt đầu từ 0.
- **N-frame confirm:** frame đầu mỗi nhóm `confirm_frames` thường `UNKNOWN`/weak — đúng thiết kế StateSmoother; chỉ frame ổn định (cuối nhóm) mới được gate phase accuracy.
- Chọn module theo phase (ở S, R: mọi module; ở L: chỉ module của feature đang bật — bootstrap truyền `enabledFeatures`): `AUGMENT_SELECT → AugmentSelection`; `PLANNING, CAROUSEL → ItemManagement, ResourceManagement` (kể cả `PICK_CAROUSEL`, `PICK_ITEM_CHOICE` trong ItemManagement); `COMBAT → không có quyết định` (trừ `SURRENDER` nếu có hiệu lực ở simulator).
- **Chuyển trạng thái do `SessionManager` sở hữu duy nhất (RV-02):** `ActionResult(SURRENDER)` quay về `SessionManager`, nơi dispatch `SURRENDER_TRIGGERED` → `GAME_OVER` và phát `STATE_TRANSITION`.

## 6. Sequence – Simulator (tự động 20 trận)

```mermaid
sequenceDiagram
  participant UI as Dashboard
  participant API as api
  participant SM as SessionManager
  participant SG as SafetyGuard
  participant SC as GameplayScenario
  participant SIM as SimulatorAdapter
  participant DEC as Item/Resource/Augment
  participant AC as ActionController
  participant REP as Reporting
  UI->>API: POST /api/session/start
  API->>SM: start(req)
  SM->>SG: assertStartup(cfg, wiring)
  SM->>SC: load(scenario)
  SM->>SM: INITIALIZING -> QUEUEING
  loop matches_done < max_matches_per_session
    SM->>SIM: startMatch(seed)
    SIM-->>SM: MATCH_FOUND / MATCH_LOADED
    loop mỗi tick (IN_GAME)
      SM->>SIM: observe()
      SIM-->>SM: GameState
      SM->>SC: directive(state) + scenarioIntents (chỉ trả intent SURRENDER khi tới mốc)
      SM->>DEC: decide(state, ctx)
      DEC-->>SM: ActionIntent[]
      SM->>AC: submit(intents, state)
      AC->>SG: gate.permit
      AC->>SIM: execute(intent)
      SIM-->>AC: ActionResult
      AC-->>SM: ActionResult[]
      Note over SM: SM là chủ duy nhất của transition: nếu SURRENDER EXECUTED -> dispatch SURRENDER_TRIGGERED, phát STATE_TRANSITION
      SM-->>UI: state, events (WS)
    end
    SM->>REP: saveMatchResult
  end
  SM->>REP: generate(session_id)
  SM-->>UI: SESSION_ENDED + report
  Note over UI,SG: STOP: UI/hotkey -> SG.requestStop -> mọi vòng lặp thoát -> STOPPED -> finalize
```

## 7. Sequence – Replay (đo nhận diện)

```mermaid
sequenceDiagram
  participant CLI as benchmark CLI / API
  participant SM as SessionManager (observe)
  participant RPL as ReplayAdapter
  participant GSR as GameStateRecognition
  participant DEC as Decision modules
  participant AC as ActionController (SUGGEST_ONLY)
  participant AO as AdvisorOutput (target=log)
  participant EV as AccuracyEvaluator
  CLI->>SM: start(adapter=replay)
  loop mỗi clip
    SM->>RPL: observe()
    RPL-->>SM: Frame + LabeledState
    SM->>GSR: recognize(frame, prev)
    GSR-->>SM: GameState + FrameStats
    SM->>EV: compare(GameState, truth)
    SM->>DEC: decide(state, ctx)
    SM->>AC: submit(intents)
    AC->>AO: publish(Suggestion -> log)
  end
  SM->>EV: aggregate -> AccuracyReport (NFR-05)
```
Không có `ExecutableAdapter` trong sơ đồ này (`executor = null`).

## 8. Sequence – Live Advisor (chỉ đọc; chỉ nhóm A/B – D-5)

```mermaid
sequenceDiagram
  actor P as Người chơi
  participant G as Game client TFT (không bị chạm)
  participant WL as window_locator (chỉ đọc)
  participant LIV as LiveAdvisorAdapter (capture chỉ đọc)
  participant GSR as GameStateRecognition (worker process)
  participant SM as SessionManager (observe)
  participant DEC as Decision modules (feature bật)
  participant AC as ActionController (SUGGEST_ONLY)
  participant FP as FeaturePolicy (safety_guard)
  participant AO as AdvisorOutput
  participant OV as Overlay (backend window hoặc Overwolf chính thức; click-through, loại khỏi capture)
  SM->>WL: locate() mỗi `window_locator.poll_ms`
  WL-->>SM: ClientRect + DPI + monitor
  SM->>LIV: observe(ScanPlan theo phase)
  G-->>LIV: pixel vùng cần đọc
  LIV-->>SM: Frame(s)
  SM->>GSR: recognize(frame, prev)
  GSR-->>SM: GameState (readings: value/confidence/margin/weak)
  SM->>DEC: decide(state, ctx) – chỉ module của feature bật
  DEC-->>SM: ActionIntent[]
  SM->>AC: submit(intents, state)
  AC->>FP: allows(feature của intent)?
  FP-->>AC: yes / no (no: CANCELLED, FEATURE_DISABLED_BY_POLICY)
  AC->>AO: publish(Suggestion{feature, message_key, params})
  AO-->>OV: render qua i18n vi.json (ví dụ "Mua <tướng> ở ô shop 3")
  OV-->>P: hiển thị
  P->>G: Người chơi tự thao tác (ngoài hệ thống)
  Note over LIV,G: Không có mũi tên nào đi từ hệ thống tới G
  Note over OV,LIV: Overlay bị loại khỏi frame capture (exclude_from_capture) để không đọc lại chính mình
```

Với `policy_profile=personal_local` (P6): mọi feature nhóm C tắt / không xây trên live — luồng dừng ở quan sát + ghi `timeline`/`HEALTH_SUMMARY` + tham chiếu tĩnh (A) và báo cáo hậu trận (B); không tạo Suggestion realtime.

## 9. Giao thức WebSocket

Envelope: `{ "type": string, "seq": number, "ts": string, "payload": object }` (`seq` tăng dần để client phát hiện mất gói).

| `type` | Kênh | Payload | Ghi chú |
|---|---|---|---|
| `state` | `/ws/state` | `GameState` (rút gọn, kèm `readings` weak) | Tối đa mỗi `dashboard.push_interval_ms`; ở live chỉ gửi khi `policy_profile` cho phép hiển thị state (xem SAFETY §2.3) |
| `transition` | `/ws/state` | `{from, to, event}` | |
| `event` | `/ws/state` | `Event` (≥ `dashboard.min_event_level`) | |
| `session` | `/ws/state` | `SessionRecord` | |
| `health` | `/ws/state` | `HEALTH_SUMMARY` payload | R-12 |
| `suggestion` | `/ws/advisor` | `Suggestion` (`feature` đang bật) | Chỉ khi `SUGGEST_ONLY` |
| `suggestion_clear` | `/ws/advisor` | `{suggestion_id}` | Khi hết TTL/state đổi/đang xem bàn người khác |
| `warning` | cả hai | `{code, params}` (render qua i18n) | `code` ∈ `recognition_weak`, `no_valid_state`, `capture_lost`, `advice_limit_reached`, `feature_disabled`, `not_borderless`, `gep_lost` |
| `report_ready` | `/ws/state` | `{session_id, urls}` | |
| `gep_event` | `/ws/ingest/gep` (client→server, loopback, **chỉ khi** `live.state_source∈{gep,hybrid}` và V-25 thoả) | sự kiện GEP đã chuẩn hoá (chỉ dữ liệu state) | Từ `code/apps/overlay_overwolf`; chỉ đi vào `StateIngest`, không điều khiển được gì |

Kênh WS `/ws/state` và `/ws/advisor` **một chiều từ backend tới client**, ngoại trừ `ping`/`ack`; kênh `/ws/ingest/gep` là kênh **duy nhất** nhận dữ liệu từ ngoài (chỉ state GEP, loopback, tắt mặc định); lệnh điều khiển phiên đi qua REST (`start`, `stop`). Không có lệnh nào từ client có thể làm backend gửi input tới game (không tồn tại chức năng đó).

## 10. Vòng đời và bảo vệ dữ liệu
- `Frame` chỉ sống trong bộ nhớ, trừ khi `privacy.store_frames=true` (**opt-in**, mặc định `false`, R-13): `clip_recorder` ghi clip **chỉ cục bộ** để tạo dataset replay; che tên người chơi (`privacy.mask_player_names`), xoá sau `privacy.retention_days`. Overlay của chính app được loại khỏi frame lưu (cùng cơ chế loại khỏi capture).
- `Event.payload` không chứa pixel, tên người chơi, token/credential; chỉ khoá trong allowlist (R-12).
- **Không telemetry** theo mặc định (R-16): không ping, không ID cài đặt, không quảng cáo; nếu sau này có, bắt buộc opt-in, không định danh.
- Dữ liệu không rời máy.
