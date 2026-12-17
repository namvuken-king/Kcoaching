# MODULE_SPECIFICATION – Đặc tả module

Chữ ký dùng **ký hiệu kiểu kiểu-TypeScript, trung lập ngôn ngữ**; ở Python tương ứng pydantic model / `Protocol`. Đây là hợp đồng giao tiếp, không phải mã triển khai. Mô hình dữ liệu đầy đủ ở [DATA_FLOW.md](DATA_FLOW.md) §2; key cấu hình ở [CONFIGURATION.md](CONFIGURATION.md).

## 1. Bảng ánh xạ tên module ↔ package ↔ tầng

Đường dẫn package tính từ `code/apps/backend/src/` (RV-01). Package Python: `tft_automation`.

| Module (tên nghiệp vụ) | ID (`source_module` / log) | Package (`tft_automation/…`) | Loại |
|---|---|---|---|
| Game State Recognition | `game_state_recognition` | `game_state_recognition` | Đã chốt (1/9) |
| Gameplay Scenario | `gameplay_scenario` | `gameplay_scenario` | Đã chốt (2/9) |
| Action Controller | `action_controller` | `action_controller` | Đã chốt (3/9) |
| Item Management | `item_management` | `item_management` | Đã chốt (4/9) |
| Resource Management | `resource_management` | `resource_management` | Đã chốt (5/9) |
| Augment Selection | `augment_selection` | `augment_selection` | Đã chốt (6/9) |
| Session Manager | `session_manager` | `session_manager` | Đã chốt (7/9) |
| Logging | `app_logging` (tránh trùng stdlib `logging`) | `app_logging` | Đã chốt (8/9) |
| Reporting | `reporting` | `reporting` | Đã chốt (9/9) |
| Safety Guard (+ `FeaturePolicy`) | `safety_guard` | `safety_guard` | **Đã xác nhận (RV-05)** |
| Config | `config` | `config` | **Đã xác nhận** |
| Data Catalog | `data_catalog` | `data_catalog` | **Đã xác nhận** |
| Meta Sync | `meta_sync` | `meta_sync` | **Đã chốt (D-6)** — code sau P1 (static) / trước P6 (aggregator) |
| Adapters: Simulator (+ `SimulatorAdapter`) | `simulator` | `simulator` | **Đã xác nhận** |
| Adapters: ReplayAdapter | `adapters_replay` | `adapters/replay` | **Đã xác nhận** |
| Adapters: LiveAdvisorAdapter | `adapters_live_advisor` | `adapters/live_advisor` | **Đã xác nhận** |
| AdvisorOutput (thuộc nhóm Adapters/Overlay) | `advisor_output` | `advisor_output` | **Đã xác nhận** |
| API gateway | `api` | `api` | **Đã xác nhận** |
| Dashboard/Overlay (frontend) | `dashboard` | `code/apps/dashboard` | **Đã xác nhận** |
| Shared contracts | `shared` | `shared` | Nội bộ kiến trúc (kiểu, interface, hằng) |
| Composition root | `bootstrap` | `bootstrap` | Nội bộ kiến trúc |
| Window locator (chỉ đọc) | `window_locator` | `window_locator` | ĐỀ XUẤT – CHỜ XÁC NHẬN (R-15, OQ-18) |
| Game config tool (tiện ích tách riêng, người dùng kích hoạt) | `game_config_tool` | `game_config_tool` (entry point `tft-gamecfg`) | ĐỀ XUẤT – CHỜ XÁC NHẬN (R-15, OQ-19; quyết định 15/12/2026) |
| GEP state source (tuỳ chọn, chỉ đọc) | `adapters_gep` | `adapters/gep` | ĐỀ XUẤT – CHỜ XÁC NHẬN (R-08, OQ-02b) |
| Overlay Overwolf (frontend, tuỳ chọn) | `overlay_overwolf` | `code/apps/overlay_overwolf` | ĐỀ XUẤT – CHỜ XÁC NHẬN (R-07, OQ-12; cần phê duyệt Overwolf) |
| Clip recorder (opt-in) | `clip_recorder` | `clip_recorder` | ĐỀ XUẤT – CHỜ XÁC NHẬN (R-13, OQ-17) |

Mỗi module dưới đây dùng mẫu: **Trách nhiệm → Interface → Vào/Ra → Phụ thuộc → Config → Lỗi → Yêu cầu test**. `Config` liệt kê key trong app config (CONFIGURATION §6) hoặc scenario file (CONFIGURATION §7).

## 2. `shared` – hợp đồng dùng chung

```ts
type Mode = "simulator" | "replay" | "live_advisor";
type StageLabel = string;                    // "3-5" – so sánh theo (stage, round) số học, không so chuỗi
type Phase = "LOBBY"|"LOADING"|"PLANNING"|"AUGMENT_SELECT"|"COMBAT"|"CAROUSEL"|"GAME_OVER"|"UNKNOWN";
type PolicyProfile = "study_only" | "personal_local" | "riot_approved";   // R-01 (SAFETY §2.2)

type ErrorClass = "TRANSIENT" | "RECOVERABLE" | "FATAL";
type ErrorCode =
  | "CFG_INVALID" | "SAFETY_VIOLATION" | "SCENARIO_INVALID" | "CATALOG_MISSING" | "DATASET_NOT_FOUND"
  | "CLIP_UNREADABLE" | "ADAPTER_TIMEOUT" | "ADAPTER_UNAVAILABLE" | "FRAME_CAPTURE_FAILED"
  | "RECOGNITION_LOW_CONFIDENCE" | "STATE_INCONSISTENT" | "STATE_STALE" | "ILLEGAL_TRANSITION"
  | "QUEUE_TIMEOUT" | "MATCH_LOAD_TIMEOUT" | "INTENT_REJECTED_STALE" | "INTENT_REJECTED_PRECONDITION"
  | "INTENT_REJECTED_RATE_LIMIT" | "RECOVERY_EXHAUSTED" | "STORAGE_WRITE_FAILED"
  | "SIM_INVARIANT_BROKEN" | "STOP_REQUESTED"
  | "MODEL_CONTRACT_MISMATCH"      // FATAL: model ONNX lệch hợp đồng (số kênh output ≠ 4 + số lớp, class list ≠ catalog) – R-05
  | "INFERENCE_TIMEOUT"            // TRANSIENT: một lần suy luận quá `recognition.inference.timeout_ms` – R-11
  | "INFERENCE_WORKER_CRASHED"     // RECOVERABLE: worker nhận diện chết/treo ⇒ khởi động lại, fallback CPU – R-11
  | "NO_VALID_STATE";              // RECOVERABLE (S, R) / cảnh báo (L): không có state hợp lệ quá `recognition.no_valid_state_seconds` – R-11
class TftError extends Error { code: ErrorCode; cls: ErrorClass; context: Record<string, unknown> }

// Interface adapter: định nghĩa đầy đủ ở SYSTEM_ARCHITECTURE §4
// GameSource, ExecutableAdapter, ReadOnlyAdapter, AdvisorOutput, Observation, Frame, ScanPlan

interface CatalogReader {                    // để decision modules dùng mà không import data_catalog
  champion(id: string): Champion; item(id: string): ItemDef; augment(id: string): AugmentDef;
  traits(): TraitDef[]; roundSchedule(): RoundDef[]; economyRules(): EconomyRules; augmentTiers(): string[];
  recipes(): RecipeDef[]; effectGroups(): EffectGroup[];       // R-09 (công thức component→completed; nhóm hiệu ứng trùng)
}
interface DecisionContext {
  catalog: CatalogReader;
  directive: ScenarioDirective;              // luật của stage/phase hiện tại
  params: DecisionParams;                    // tham số từ scenario (không hardcode)
  capabilities: { canSurrender: boolean };   // KHÔNG chứa adapter; chỉ cờ khả năng
}
interface Diagnostic { code: string; level: "INFO" | "WARN"; detail?: Record<string, unknown> }   // vd POOL_EXHAUSTED, FIELD_WEAK; Session Manager chuyển thành Event
interface DecisionResult { intents: ActionIntent[]; diagnostics: Diagnostic[] }
interface DecisionModule { readonly id: "item_management"|"resource_management"|"augment_selection";
  decide(state: GameState, ctx: DecisionContext): DecisionResult }   // PURE
```

Kiểu phụ (định nghĩa trong `shared`):
```ts
interface StartSessionRequest { environment?: string; overrides?: Record<string, unknown>; seeds?: number[] }  // overrides = --set section.key=value, vẫn qua validate
interface Wiring {                          // kết quả của bootstrap, đưa cho SafetyGuard.assertStartup
  adapterType: Mode; executor: ExecutableAdapter | null; readOnly: ReadOnlyAdapter | null;
  actionMode: ExecutionMode; stateMachineMode: "drive" | "observe"; capabilities: { canSurrender: boolean };
  policyProfile: PolicyProfile; enabledFeatures: AdvisorFeature[];     // R-14: bootstrap chỉ dựng những gì feature cho phép
  overlay: { enabled: boolean; clickThrough: boolean; excludeFromCapture: boolean } | null;
}
type StopSource = "dashboard" | "hotkey" | "api" | "signal" | "internal";
```

Quy tắc `shared`: chỉ chứa kiểu, interface, hằng số, hàm tiện ích thuần (so sánh stage, hash state). **Không I/O, không import module khác.**

## 3. Game State Recognition (`game_state_recognition`)

**Trách nhiệm**: biến `Frame` thành `GameState` chuẩn, **mỗi trường là `FieldReading`** (`value, confidence, second_best, margin, weak`); đo accuracy so với nhãn ở replay. Không ra quyết định, không biết adapter. Không dùng cho S (simulator đưa `GameState` trực tiếp). **Không giả định có model lớn**: nhận diện **lai theo loại đối tượng** (R-02 – chốt OQ-02).

**Chiến lược lai (R-02)**

| Đối tượng | Kỹ thuật | Khi nào nâng cấp |
|---|---|---|
| Icon cố định (khay đồ, ô trang bị, nút reroll, icon trait) | **Template matching + NCC** trên mẫu dựng từ icon catalog (+ augmentation) | accuracy < ngưỡng NFR-05 → classifier nhỏ |
| Thẻ lõi/augment (nhiều lớp, art phức tạp) | **Anchor cố định** (vị trí thẻ theo LayoutProfile) + **classifier nhỏ** (ONNX); detector nhỏ **chỉ khi** không dùng được anchor | Bước 2 của TESTING_PLAN §7 (chiến lược huấn luyện) |
| Số (vàng/máu/cấp/stage/XP) | **Template chữ số** hoặc **OCR chuyên dụng cho vùng nhỏ** (`recognition.ocr_engine`) | Chọn theo benchmark |
| Tên tướng trong shop | Template icon/tên + khớp gần đúng với catalog (ngưỡng `name_match_threshold`) | |

Không dùng một detector lớn cho toàn màn hình. **Không dùng lại model/dữ liệu/mã của bên thứ ba** (R-10; SAFETY §8).

**Cấu trúc nội bộ (mỗi phần một file riêng)**: `LayoutProfile`, `ScanScheduler`, `FrameSignature` + `ThumbnailCache`, `NumberReader`, `ShopReader`, `BoardReader`, `BenchReader`, `ItemReader`, `AugmentReader` (`CarouselReader`, `ItemChoiceReader`), `PhaseClassifier`, `StateSmoother` (GAMEPLAY_WORKFLOW §3), `StageInference` (fallback từ cấp), `ModelContractChecker`, `InferenceWorker` (tiến trình riêng), `AccuracyEvaluator`.

- **LayoutProfile (R-03)**: rect lưu ở **nền chuẩn 1080p**, nhân `height/1080`, neo tâm ngang (thẻ lõi ±0.37·H quanh tâm); DPI-aware; hỗ trợ windowed/borderless/multi-monitor (client rect lấy từ `window_locator`, không tự gọi API cửa sổ); **anchor học được** từ lần detect đầu (lưu `data/anchors/`) với fallback về mặc định; file YAML, không hardcode.
- **ScanScheduler (R-04)**: nhận `phase` + `round_schedule` ⇒ `ScanPlan` (vùng, detector, cadence). Mặc định *ĐỀ XUẤT*: thẻ lõi ~250–300 ms **chỉ trong round chọn lõi**; khay đồ ~500 ms; xác nhận 75–150 ms; giãn 1 s khi xong. Hồ sơ `low` tự bật khi trung vị suy luận > ngưỡng (`recognition.perf.auto_low_*`) → event `PERF_PROFILE_CHANGED`. Mọi số là config, không phải hằng.
- **FrameSignature/ThumbnailCache (R-04)**: bỏ qua frame/vùng trùng; cache phân loại theo thumbnail. **P5 H1:** skip chỉ khi chữ ký trùng frame liền trước (adjacent-only); không tái sử dụng raw của frame không liền kề.
- **InferenceWorker (R-11)**: model chạy ở **tiến trình tách riêng** (ONNX Runtime, CPU mặc định, GPU tuỳ chọn có fallback) với timeout + watchdog; treo/văng ⇒ `INFERENCE_WORKER_RESTARTED`, fallback CPU, tối đa `recognition.inference.max_restarts`; giải phóng tài nguyên khi rảnh.
- **ModelContractChecker (R-05)**: lúc nạp model kiểm `model_contract.json`: số kênh output = 4 + số lớp, danh sách lớp ⊆ catalog của `tft_set` hiện tại; lệch ⇒ `MODEL_CONTRACT_MISMATCH` (FATAL, không chạy). Lớp ngoài catalog ("old-season") ⇒ trường weak.

```ts
interface GameStateRecognizer {
  recognize(frame: Frame, prev: GameState | null, plan: ScanPlan): RecognitionOutput;
}
interface RecognitionOutput { state: GameState; stats: FrameStats; warnings: Warning[] }
interface FieldReading<T> { value: T | null; confidence: number; second_best: T | null; margin: number; weak: boolean }
interface AccuracyEvaluator {
  compare(pred: GameState, truth: LabeledState): FieldScores;       // exact match theo trường
  aggregate(scores: FieldScores[]): AccuracyReport;                 // top-1, margin, tỉ lệ weak, latency p50/p95 theo độ phân giải (R-10)
}
```

**Quy tắc "không đoán" (R-05)**:
1. `weak = (confidence < min_field_confidence) OR (margin < min_margin) OR (lớp ngoài catalog)` ⇒ `value=null`, UI hiện nhãn "chưa nhận chắc"; **không** gán hạng, **không** sinh gợi ý từ trường weak (Decision module ra `NOOP FIELD_WEAK`).
2. Chỉ đổi giá trị `GameState` sau **`recognition.confirm_frames` frame liên tiếp** cùng giá trị (thẻ lõi/augment dùng `confirm_frames_core`).
3. **Stage fallback (R-06)**: không đọc được stage ⇒ suy từ **cấp** (5→stage 2, 6→3, 8→4; bảng trong catalog) và ghi `derived_fields: ["stage"]` – mọi tính năng phụ thuộc stage tắt khi stage chỉ là *derived* nếu `recognition.allow_derived_stage=false`.
4. **Xem bàn người khác** ⇒ `spectating=true` ⇒ Session Manager ẩn gợi ý (`suggestion_clear`). **Bắt đầu giữa trận** ⇒ `started_mid_match=true`, bỏ dữ liệu cũ; round 1-1 dữ liệu giả bị bỏ qua.
5. Tên/ID chưa có trong catalog ⇒ weak + event `UNKNOWN_CATALOG_KEY` (sample có lọc).

- **Vào/Ra**: `Frame` (+ `prev`, `ScanPlan`) → `GameState`. Trường không đọc được: `FieldReading.value=null, weak=true`.
- **Phụ thuộc**: `shared`, `config`, `app_logging`, `data_catalog`. **Không** import `window_locator` (nhận client rect qua `Frame.meta`).
- **Config**: `recognition.layout_profile`, `recognition.layout_normalized_size`, `recognition.min_field_confidence`, `recognition.min_margin`, `recognition.confirm_frames`, `recognition.confirm_frames_core`, `recognition.max_low_conf_frames`, `recognition.ocr_engine`, `recognition.templates_dir`, `recognition.models_dir`, `recognition.name_match_threshold`, `recognition.allow_derived_stage`, `recognition.no_valid_state_seconds`, `recognition.scan.*`, `recognition.perf.*`, `recognition.inference.{engine, device, timeout_ms, watchdog_ms, max_restarts, cpu_fallback}`, `recognition.anchor.{learn, store_dir}`.
- **Lỗi**: `RECOGNITION_LOW_CONFIDENCE` (cảnh báo, không throw), `STATE_INCONSISTENT`, `CATALOG_MISSING`, `MODEL_CONTRACT_MISMATCH` (FATAL), `INFERENCE_TIMEOUT` (TRANSIENT), `INFERENCE_WORKER_CRASHED` (RECOVERABLE).
- **Test**: unit từng Reader trên ảnh mẫu nhỏ trong `tests/fixtures/frames`; golden-file; property (`GameState` luôn hợp lệ schema với frame nhiễu); benchmark NFR-05; **"không đoán"** (frame trống → mọi trường weak/null; lớp old-season → weak; margin thấp → weak; chưa đủ N frame → state không đổi); model-contract (lệch số kênh → FATAL); worker chết giữa chừng → restart + CPU fallback; frame trùng → bỏ qua suy luận; ScanPlan theo phase (ngoài round chọn lõi không chạy detector lõi); **overlay không xuất hiện trong frame** (R-07, S-15).

## 4. Gameplay Scenario (`gameplay_scenario`)

**Trách nhiệm**: nạp/validate kịch bản; với `GameState` hiện tại trả `ScenarioDirective` (luật hiệu lực cho stage/phase); phát hiện milestone; **trả** (không phát event) `SURRENDER` intent khi tới `scenario.surrender_at_stage` nếu `capabilities.canSurrender` (chỉ simulator). Module **thuần**: `SCENARIO_MILESTONE_REACHED` và `SURRENDER_TRIGGERED` do **Session Manager** phát từ `milestonesReached` và `ActionResult` (RV-02). Lịch round (round chọn lõi/carousel) lấy từ `catalog.roundSchedule()` – **không hardcode** (R-06).

```ts
interface ScenarioEngine {
  load(path: string, catalog: CatalogReader): Scenario;               // throw SCENARIO_INVALID (gom mọi lỗi)
  directive(state: GameState, sc: Scenario): ScenarioDirective;       // thuần
  scenarioIntents(state: GameState, sc: Scenario, caps: { canSurrender: boolean }, surrenderAt: StageLabel | null): ActionIntent[]; // thuần; chỉ SURRENDER
}
interface ScenarioDirective {
  stage: StageLabel; phase: Phase;
  economy: EconomyRules; items: ItemRules; augments: AugmentRules; board: BoardRules;
  targetUnits: string[];                                               // champion_id ưu tiên
  milestonesReached: string[];                                         // vd "3-5"
}
```

- **Phụ thuộc**: `shared`, `config`, `app_logging`, `data_catalog` (validate tham chiếu id).
- **Config**: `scenario.path`, `scenario.surrender_at_stage` (mặc định `"3-5"`, `null` tắt), `scenario.strict_catalog_refs`.
- **Lỗi**: `SCENARIO_INVALID` (FATAL tại bước 1), `CATALOG_MISSING`.
- **Test**: scenario hợp lệ/không hợp lệ (mỗi loại lỗi một case); directive theo bảng stage; round chọn lõi/carousel đọc từ catalog (đổi set không sửa code); SURRENDER đúng 1 lần, đúng mốc, không phát khi `canSurrender=false` (L/R) hoặc khi mốc `null`; so sánh stage "3-10" > "3-5" (số học).

## 5. Item Management (`item_management`) – PURE

**Trách nhiệm**: quyết định `EQUIP_ITEM`, `PICK_CAROUSEL` (chọn item/tướng ở carousel), `PICK_ITEM_CHOICE` (chọn 1 trong nhiều item ở vòng item-select). Không thực thi. *(Carousel/item-select gắn module này trên **simulator**; **Live không** có gợi ý carousel/item realtime – OQ-15 / D-5.)*

```ts
class ItemManagement implements DecisionModule { id = "item_management";
  decide(state: GameState, ctx: DecisionContext): DecisionResult }
```

- **Luật (ĐỀ XUẤT – CHỜ XÁC NHẬN, OQ-03)**:
  - `EQUIP_ITEM`: với mỗi item chưa gắn: chọn unit trên board theo `items.priority`; không gắn quá `items.max_per_unit` (3); ưu tiên item hoàn chỉnh theo `items.recipes_wanted`; **công thức component→completed lấy từ `catalog.recipes()`** (R-09), tránh item thuộc cùng `effectGroup` trùng hiệu ứng trên một unit; component giữ lại nếu `items.hold_components=true` và chưa có công thức phù hợp.
  - `PICK_CAROUSEL`: từ `state.carousel_options` chọn theo `items.carousel_priority` (item thành phần ưu tiên cho `recipes_wanted`, hoặc tướng trong `targetUnits`); option có trường weak ⇒ `NOOP FIELD_WEAK`.
  - `PICK_ITEM_CHOICE`: từ `state.item_choices` theo `items.choice_priority`; tương tự.
- **Vào/Ra**: `GameState` + `ctx` → `EQUIP_ITEM` / `PICK_CAROUSEL` / `PICK_ITEM_CHOICE` []. Chỉ đọc giá trị không weak.
- **Phụ thuộc**: chỉ `shared`.
- **Config (scenario file)**: `items.priority`, `items.max_per_unit`, `items.recipes_wanted`, `items.hold_components`, `items.carousel_priority`, `items.choice_priority`.
- **Lỗi**: không throw; dữ liệu thiếu/weak → `DecisionResult.intents=[]` + `Diagnostic`.
- **Test**: unit table-driven; property test: không intent nào tham chiếu unit/item không tồn tại, không vượt `max_per_unit`, deterministic; option weak → NOOP; công thức từ catalog (đổi catalog đổi kết quả); không import ngoài `shared`.

## 6. Resource Management (`resource_management`) – PURE

**Trách nhiệm**: quyết định dùng **vàng** theo kịch bản **và quản lý slot đội hình (board capacity = level)**. Quyết định thiết kế (ADR-5, OQ-10): `PLACE_UNIT` nằm ở module này vì số tướng tối đa trên board là tài nguyên gắn với level; nếu bị phản đối sẽ tách `BoardManagement` mà không đổi hợp đồng `ActionIntent`.

```ts
class ResourceManagement implements DecisionModule { id = "resource_management";
  decide(state: GameState, ctx: DecisionContext): DecisionResult }
```

Thứ tự ưu tiên (trong một lần `decide`, ĐỀ XUẤT – OQ-03):
1. **Lấp board**: nếu `len(board) < level`: `PLACE_UNIT` từ bench (theo `board.placement_priority`, vị trí theo `board.formation`, vd hàng trước/sau theo vai trò); nếu bench không có → `BUY_CHAMPION` từ shop (ưu tiên `targetUnits`, sau đó `economy.fill_board_fallback`).
2. **Level up**: `BUY_XP` khi stage ≥ `economy.level_up_rules` và vàng sau mua ≥ `min_gold_reserve`.
3. **Roll**: `REROLL_SHOP` theo `economy.roll_rules` (vd roll-down khi vàng > ngưỡng, hoặc "slow roll" giữ mốc lãi).
4. **Giữ lãi**: không chi xuống dưới mốc lãi `economy.interest_breakpoints` trừ khi rule cho phép.
5. **Bán**: `SELL_CHAMPION` nếu bench đầy và `economy.sell_when_bench_full=true`.

Ràng buộc cứng: tổng chi phí intent trong một lần `decide` ≤ `state.gold`; không vượt `board.fill_max_actions_per_round`; không `BUY_CHAMPION` nếu bench đầy mà không có intent `SELL_CHAMPION`/`PLACE_UNIT` giải phóng.

- **Phụ thuộc**: `shared`. **Lỗi**: như Item Management; thiếu dữ liệu hoặc trường `weak` (vàng/level/shop chưa chắc) → `NOOP FIELD_WEAK` + Diagnostic, **không** ước lượng. Khi `spectating=true` không sinh intent. `PLACE_UNIT` vẫn thuộc module này (OQ-10). Gợi ý `PLACE_UNIT` / `board_hint` **chỉ simulator** — **không** trên live (OQ-15 / D-5).
- **Config (scenario file)**: `economy.min_gold_reserve`, `economy.interest_breakpoints`, `economy.level_up_rules`, `economy.roll_rules`, `economy.sell_when_bench_full`, `economy.fill_board_fallback`, `board.placement_priority`, `board.formation`, `board.fill_max_actions_per_round`.
- **Test**: bảng (stage × gold × level × board) → intents mong đợi; property: `Σcost ≤ gold`, không âm; không roll khi dưới `min_gold_reserve`; fuzz `GameState` (hypothesis) không crash.

## 7. Augment Selection (`augment_selection`) – PURE

**Trách nhiệm**: chọn đúng một augment trong ≤ 3 lựa chọn.

```ts
class AugmentSelection implements DecisionModule { id = "augment_selection";
  decide(state: GameState, ctx: DecisionContext): DecisionResult }   // SELECT_AUGMENT{index} | NOOP{reason}
```

**Chấm điểm (ĐỀ XUẤT – CHỜ XÁC NHẬN, OQ-04)**: `score = w_priority·priority_score + w_tier·tier_score + w_comp·comp_fit`
- `priority_score`: vị trí trong `augments.priority_list` (cao hơn → điểm cao).
- `tier_score`: từ `augments.tier_scores` (tên tier lấy từ catalog).
- `comp_fit`: tỉ lệ trait/unit của augment khớp `targetUnits` + đội hình hiện tại (0..1).
- Trọng số `augments.weights` trong scenario. Hoà điểm → `augments.tie_break` (vd `lowest_index`) – deterministic.
- Nếu bất kỳ phần tử `offered_augments` có `augment_id=null` hoặc `weak=true` (confidence < `recognition.min_field_confidence`, margin < `recognition.min_margin`, hoặc lớp ngoài catalog) → `NOOP` (lý do `AUGMENT_UNREADABLE`), **không đoán, không xếp hạng phần tử weak** (R-05). Alias ID nhiều biến thể được chuẩn hoá qua `catalog` trước khi chấm điểm (R-09).
- Diagnostic chứa điểm thành phần để hiển thị lý do ở overlay.

- **Phụ thuộc**: chỉ `shared` (catalog qua `ctx`). **Config**: `augments.*` (scenario file).
- **Test**: `priority` thắng; hoà điểm; augment không có trong catalog → NOOP; <3 lựa chọn; kết quả deterministic; mọi `index` ∈ [0, len-1].

## 8. Action Controller (`action_controller`)

**Trách nhiệm**: **nơi duy nhất** nhận `ActionIntent` và (a) thực thi qua `ExecutableAdapter` (chỉ S) hoặc (b) chuyển thành `Suggestion` qua `AdvisorOutput` (R/L) **nếu feature tương ứng đang bật**. Validate, ưu tiên, giới hạn tốc độ, ghi kết quả. Là chủ sở hữu các event của intent (`INTENT_*`, `SUGGESTION_PUBLISHED`, `FEATURE_DISABLED_BY_POLICY`); **không** phát event transition (RV-02).

```ts
type ExecutionMode = "EXECUTE" | "SUGGEST_ONLY";
class ActionController {
  constructor(opts: {
    mode: ExecutionMode;
    executor: ExecutableAdapter | null;      // null bắt buộc khi SUGGEST_ONLY
    output: AdvisorOutput;
    gate: SafetyGate;                         // từ safety_guard
    features: FeaturePolicy;                  // từ safety_guard (bất biến sau khi nạp)
    cfg: ActionConfig; log: EventLogger;
  });                                          // throw SAFETY_VIOLATION nếu mode/executor mâu thuẫn
  submit(intents: ActionIntent[], state: GameState): Promise<ActionResult[]>;
  cancelAll(reason: string): void;             // dùng bởi STOP/RECOVERING
}
```

Pipeline `submit`: (1) `gate.isStopped()` → CANCELLED toàn bộ; (2) **loại xung đột/trùng** (cùng ô, cùng item; khi hai intent đụng nhau giữ intent có `priority` cao hơn – bảng ở DATA_FLOW §2.2 – hoà thì giữ intent tạo trước) – RV-07; (3) hết hạn: `expires_tick < state.tick` hoặc `based_on_state_hash` không còn hợp lệ → `INTENT_REJECTED_STALE`; (4) precondition theo **vàng/slot dự phóng** → `INTENT_REJECTED_PRECONDITION`; (5) rate limit → `INTENT_REJECTED_RATE_LIMIT`; (6) sắp theo `priority` giảm dần; (7) **feature gate (R-01, R-14)**: ở `SUGGEST_ONLY`, `features.allows(featureOf(intent))` sai ⇒ `ActionResult CANCELLED, detail=FEATURE_DISABLED_BY_POLICY` + event (mẫu thưa); (8) `gate.permit(intent, mode)`; (9) route: trước **mỗi** dispatch re-check STOP/`gate.permit` (STOP giữa chừng → phần còn lại `CANCELLED`, reason `stopped`); `EXECUTE` → `executor.execute` (chỉ `SimulatorAdapter`); `SUGGEST_ONLY` → `output.publish(toSuggestion(intent))` với `message_key/params` (không chuỗi tiếng Việt cứng; UI render qua `vi.json` – RV-08). Mọi `CANCELLED` được log kèm `intent_id` + `reason`.

Quy tắc đặc biệt:
- `SURRENDER` **chỉ** có trong luồng simulator (EXECUTE). Live **không** có `milestone_notice` và **không** chuyển SURRENDER thành NOTICE (OQ-09 / D-5). Replay: không execute SURRENDER (`canSurrender=false`).
- Ở `SUGGEST_ONLY` `ActionResult.status = SUGGESTED` (không bao giờ `EXECUTED`).
- `spectating=true` ⇒ không publish; phát `suggestion_clear`.
- Gợi ý có `weak_inputs` ≠ ∅ ⇒ ghi cảnh báo, hạ `priority`, UI hiện nhãn "chưa chắc".
- Số rejection liên tiếp ≥ `action.max_consecutive_rejections` → ném `TftError(STATE_INCONSISTENT, RECOVERABLE)` lên Session Manager.
- **Stale mid-batch (giữ nguyên, quyết định 17/12/2026):** controller stale-check dùng một snapshot `GameState` cho cả batch; sau intent đầu `EXECUTED`, `SimulatorAdapter` so `based_on_state_hash` với state đã đổi → intent sau `REJECTED` / `"intent is stale"`. Session Manager **không** cộng streak recovery khi batch đã có `EXECUTED`/`SUGGESTED`. Intent bị loại được lên kế hoạch lại sau khoảng 2–4 tick (snapshot mới).

- **Phụ thuộc**: `shared`, `config`, `app_logging`, `safety_guard`. **Không import** `simulator`, `adapters_*` (nhận qua DI bằng interface của `shared`).
- **Config**: `action.max_intents_per_tick`, `action.min_interval_ms`, `action.max_consecutive_rejections`, `action.intent_ttl_ticks`, `action.conflict_resolution` (`priority`|`first_wins`).
- **Lỗi**: `SAFETY_VIOLATION` (khởi tạo sai), `INTENT_REJECTED_*`, `ADAPTER_TIMEOUT` (từ executor, TRANSIENT).
- **Test**: unit từng bước pipeline; contract: với `SUGGEST_ONLY` `executor` không bao giờ được gọi (mock fail-on-call); constructor từ chối tổ hợp sai; STOP giữa chừng → hết CANCELLED; **feature tắt ⇒ không publish, trả CANCELLED** (bảng mọi tổ hợp cờ – R-14); xung đột ưu tiên (RV-07); test kiến trúc (không import adapter).

## 9. Session Manager (`session_manager`)

**Trách nhiệm**: vòng đời phiên/trận; sở hữu `SessionStateMachine` và `DecisionPipeline`; điều phối tick loop; phục hồi lỗi; đếm trận; gọi Reporting. **Chủ sở hữu duy nhất của mọi transition và event chuyển trạng thái/vòng đời** (RV-02): `STATE_TRANSITION`, `SURRENDER_TRIGGERED`, `SCENARIO_MILESTONE_REACHED`, `MATCH_*`, `ROUND_MILESTONE`, `AUGMENT_*`, `INTENT_CREATED`, `POOL_EXHAUSTED`, `NO_VALID_STATE`, `ADVISE_LIMIT_REACHED` (bảng đầy đủ ở DATA_FLOW §3).

```ts
interface SessionManager {
  start(req: StartSessionRequest): Promise<SessionRecord>;   // bước 1
  stop(source: StopSource, reason: string): Promise<void>;   // chuyển sang STOPPED, gọi finalize
  status(): SessionStatus;
  subscribe(cb: (ev: Event) => void): Unsubscribe;
}
class SessionStateMachine {
  readonly mode: "drive" | "observe";
  state: SessionState; sub: InGameSubState | null;
  dispatch(ev: SmEvent): Transition;          // throw ILLEGAL_TRANSITION (drive) | `resync` (observe)
}
class DecisionPipeline {
  constructor(enabledFeatures: AdvisorFeature[] | "ALL");   // ở L chỉ dựng module của feature bật (R-14)
  run(state: GameState, directive: ScenarioDirective): DecisionResult;   // gọi Item/Resource/Augment, gộp, dedupe; diagnostics → events
}
```

- **Tick loop** (mỗi tick/frame): `stopSignal` → `ScanScheduler.plan` → `observe(plan)` → (`recognize` nếu frame; N-frame confirm) → cập nhật & kiểm tra nhất quán (`NO_VALID_STATE` watchdog, `spectating`, `started_mid_match`) → phát hiện transition → `directive` → `scenarioIntents` + `DecisionPipeline.run` (Augment ở AUGMENT_SELECT; Item/Resource ở PLANNING/CAROUSEL) → `ActionController.submit` → **nhận `ActionResult` ⇒ dispatch `SURRENDER_TRIGGERED` nếu cần** → ghi event → đẩy state; ghi mốc `RoundMilestone` vào `MatchResult.timeline` (R-13).
- **Live (L)**: không có `max_matches` cứng (RV-04); `live.max_matches_advised` (null = không giới hạn) → `SessionRecord.advise_limit`; khi trận thứ N đã `RESULT_RECORDED` ⇒ phát `ADVISE_LIMIT_REACHED` rồi **`SESSION_END` ngay** với `session_end_reason=ADVISE_LIMIT` (cùng pattern `LIMIT_REACHED` ở simulator – ARCH §5.1, v2.1).
- **Recovery**: theo SYSTEM_ARCHITECTURE §8 (thêm `INFERENCE_WORKER_CRASHED`, `NO_VALID_STATE`).
- **Phụ thuộc**: xem §12 (nhiều nhất trong hệ thống; chỉ phụ thuộc interface adapter trong `shared`).
- **Config**: `session.*`, `timeouts.*`, `monitoring.*`, `recovery.*`, `live.max_matches_advised`, `recognition.no_valid_state_seconds`.
- **Lỗi**: `ILLEGAL_TRANSITION`, `QUEUE_TIMEOUT`, `MATCH_LOAD_TIMEOUT`, `STATE_STALE`, `NO_VALID_STATE`, `RECOVERY_EXHAUSTED`.
- **Test**: bảng transition 100% (SYSTEM_ARCHITECTURE §5.1) cho cả `drive` và `observe`; recovery (retry/exhaust); giới hạn trận (3, 20 ở S/R; ở L không giới hạn, `advise_limit` hoạt động); STOP ở mọi state (parametrize toàn bộ state); fake adapter + fake decision modules; không bao giờ gọi `startMatch` khi `observe`; **chỉ Session Manager phát `STATE_TRANSITION`/`SURRENDER_TRIGGERED`** (spy: module khác không phát); timeline ghi đúng mốc.

## 10. Logging (`app_logging`) và Reporting (`reporting`)

### 10.1 Logging
**Trách nhiệm**: ghi `Event` có cấu trúc; sink pluggable; không quyết định gì.
```ts
interface EventLogger {
  emit(type: EventType, payload: object, opts?: { level?: Level; tick?: number }): void;
  child(ctx: { module: string; session_id?: string; match_id?: string }): EventLogger;
  flush(): Promise<void>;
}
interface EventSink { write(e: Event): void | Promise<void> }   // JsonlFileSink, ConsoleSink, InMemorySink (test); api đăng ký WsBroadcastSink
```
- **HealthReporter (R-12)**: module đăng ký *probe* (trường nhận diện, capture, worker, sink) → `app_logging` phát `HEALTH_SUMMARY` định kỳ: mỗi trường cập nhật lần cuối khi nào/bao nhiêu lần, số frame, weak rate, latency p50/p95, số restart worker. `app_logging` **không** import các module đó – probe truyền qua callback.
- **Crash handler (R-12)**: bắt uncaught exception và worker/child-process thoát bất thường → ghi `logs/crash/` (kèm RAM trống), vẫn đi qua redact.
- **Sample payload có lọc (R-12)**: chỉ khoá trong `logging.payload_sample_allow` ghi nguyên văn; giá trị khác ⇒ `"…"`; tối đa `logging.max_payload_samples_per_match` dòng DEBUG/trận.
- **Xoay vòng/cắt**: file xoay vòng theo `rotation_mb`; log tổng hợp cắt nửa đầu khi vượt `main_log_cap_mb`.
- **Config**: `logging.level`, `logging.dir`, `logging.rotation_mb`, `logging.max_files`, `logging.main_log_cap_mb`, `logging.console`, `logging.redact_keys`, `logging.health_summary_seconds`, `logging.payload_sample_allow`, `logging.max_payload_samples_per_match`.
- **Lỗi**: lỗi ghi log **không được** làm sập phiên: chuyển sang `ConsoleSink` và đếm `log_failures`; lặp `logging.max_sink_failures` → cảnh báo trên dashboard.
- **Test**: lược đồ `Event`; xoay vòng/cắt file; redact; thread-safety; sink lỗi không ném; `HEALTH_SUMMARY` đúng chu kỳ và đúng số liệu probe; payload ngoài allowlist bị thay bằng `"…"`; crash handler ghi crash log.

### 10.2 Reporting
**Trách nhiệm**: lưu `MatchResult`/`SessionRecord` nguyên tử; sinh báo cáo.
```ts
interface ResultRepository {
  saveMatchResult(r: MatchResult): Promise<void>;      // atomic (tmp + rename), idempotent theo match_id
  saveSessionRecord(s: SessionRecord): Promise<void>;
  loadSession(id: string): Promise<{ record: SessionRecord; matches: MatchResult[] }>;
}
interface ReportGenerator {
  generate(sessionId: string, formats: ReportFormat[]): Promise<ReportArtifacts>;   // json | md | html
}
```
- **Chỉ số báo cáo (ĐỀ XUẤT – OQ-05)**: placement từng trận + trung bình; duration; số hành động theo loại; số lỗi/recovery; accuracy nhận diện (R/L); `match_end_reason` phân bố (RV-03); trận INCOMPLETE; `session_end_reason`.
- **Timeline theo round (R-13)**: từ `MatchResult.timeline` (`RoundMilestone`: kết quả round, lên cấp, augment đã chọn, vàng/máu) — mục "Timeline" trong báo cáo md/html; ưu tiên nhóm **hậu trận** (`post_game_report`, phù hợp chính sách hơn). Báo cáo ghi `policy_profile` và `enabled_features` của phiên.
- **Clip (R-13)**: `reporting` không ghi clip; clip do `clip_recorder` (§11.11) và chỉ khi opt-in.
- **Config**: `reporting.formats`, `reporting.output_dir`, `reporting.results_dir`, `storage.write_retries`.
- **Lỗi**: `STORAGE_WRITE_FAILED`.
- **Test**: số liệu tổng hợp khớp từ log; atomic write (kill giữa chừng không để file hỏng); idempotent; phiên chưa đủ trận vẫn sinh báo cáo; snapshot test cho md/html.

## 11. Module bổ sung

### 11.1 `config`
Nạp `config/base.yaml` + `config/<environment>.yaml` + override env var `TFTA_*`; validate bằng schema; bất biến sau khi nạp (frozen). **Lỗi**: `CFG_INVALID` (liệt kê mọi lỗi). **Test**: từng môi trường; key lạ; kiểu sai; ràng buộc chéo (CONFIGURATION §5).

### 11.2 `safety_guard`
```ts
interface SafetyGuard {
  assertStartup(cfg: Config, wiring: Wiring): void;           // throw SAFETY_VIOLATION
  readonly stop: StopSignal;                                    // isSet(), wait(timeout), thread-safe
  requestStop(source: "dashboard"|"hotkey"|"api"|"signal"|"internal", reason: string): void;  // idempotent
  checkRunLimit(matchesDone: number): "OK" | "LIMIT_REACHED";
  gate(): SafetyGate;                                           // isStopped(), permit(intent, mode)
}
```
**FeaturePolicy (R-01, R-14)**: kiểu bất biến sau khi nạp, tính từ `policy.profile` + `advisor.features.*`:
```ts
interface FeaturePolicy { readonly profile: PolicyProfile; allows(f: AdvisorFeature): boolean; enabled(): AdvisorFeature[] }
```
Quy tắc (D-5): `study_only` ⇒ adapter live bị từ chối; `personal_local` (mục tiêu P6) ⇒ chỉ `static_reference` và `post_game_report` có thể true trên live; **mọi cờ nhóm C trên live bắt buộc false bất kể profile** (G-13; cấu hình đặt true ⇒ `SAFETY_VIOLATION`). Enum `riot_approved` giữ trong schema/test nhưng **không** có tính năng sản phẩm live nhắm tới. Nhóm C (nếu có) chỉ cho **simulator** / nghiên cứu **replay**, không publish gợi ý live. Bảng: SAFETY §2.2.
**Config**: `safety.*`, `policy.*`, `advisor.features.*`. **Test**: toàn bộ ma trận SAFETY §4 (G-01…G-16) và §5; **liệt kê mọi tổ hợp (profile × cờ feature)** và kiểm kết quả hợp lệ/từ chối (R-14); G-13/G-14; STOP idempotent; thread-safety.

### 11.3 `data_catalog`
Loader + cache + validator **theo `data_catalog.tft_set`** (version theo set; đổi set không đổi code – R-09). Nội dung bắt buộc (OQ-06):
- champions (cost, trait, chỉ số chiến đấu cơ bản), traits;
- items: **công thức component→completed**, **nhóm hiệu ứng trùng** (`effectGroups`), emblem/radiant;
- augments: ID + **alias nhiều biến thể ID** + tên VI/EN + tier;
- `round_schedule` (round chọn lõi, carousel, PvE…), `economy_rules`;
- danh sách **"lớp mùa cũ"** (`old_season_classes`) để nhận diện đánh dấu weak;
- thư viện mẫu (template) **sinh bằng script** từ icon catalog, có bước **prune theo set**; `model_contract.json` theo set.
Nguồn đề xuất Community Dragon / Riot Data Dragon (OQ-06 – cần xác nhận set và điều khoản dữ liệu); **không** lấy dữ liệu từ ứng dụng bên thứ ba (SAFETY §8). Cung cấp `CatalogReader`. Khi nhận diện gặp key chưa biết: `lookup` trả `null` và ghi nhận để `game_state_recognition` phát `UNKNOWN_CATALOG_KEY` (catalog không phát event). **Config**: `data_catalog.*` (`tft_set`, `source`, `cache_dir`, `version`, `alias_file`). **Lỗi**: `CATALOG_MISSING`. **Test**: schema, toàn vẹn tham chiếu chéo (recipe→item, alias→augment), đổi set không đổi code, prune template theo set, `round_schedule` khác nhau giữa hai set fixture.

### 11.4 `simulator` (+ `SimulatorAdapter`)
Engine luật theo SYSTEM_ARCHITECTURE §7; `SimulatorAdapter implements ExecutableAdapter`: `startMatch(seed)`, `observe(plan?)` (trả `GameState` có `readings` confidence=1.0, `weak=false`), `execute(intent)` (validate theo luật sim, trả `ActionResult`; hỗ trợ `PICK_CAROUSEL`, `PICK_ITEM_CHOICE`), hook inject lỗi (chỉ `test`; gồm giả lập trường weak và state đứng yên – dùng để test "không đoán" và watchdog). **Board geometry cố định (luật TFT, không config):** hàng `A`–`D`, cột `1`–`7` — hardcode trong `simulator/rules/units.py` (không đưa vào catalog). **Config**: `simulator.*`. **Lỗi**: `SIM_INVARIANT_BROKEN`. **Test**: luật từng phần (shop, interest, level, hợp nhất sao, combat công thức, carousel, item-select), invariant sau mỗi tick (property test), deterministic theo seed, từ chối hành động bất hợp lệ.

### 11.5 `adapters_replay`
`ReplayAdapter implements ReadOnlyAdapter`: đọc dataset (thư mục ảnh/video + `labels.jsonl` — định dạng nhãn tham chiếu **schema công khai của GEP** để đặt tên trường, R-08), phát frame theo `replay.speed`, trả nhãn cho `AccuracyEvaluator`; dataset có thể sinh từ `clip_recorder` (R-13). **Config**: `replay.*`. **Lỗi**: `DATASET_NOT_FOUND`, `CLIP_UNREADABLE`.

### 11.6 `adapters_live_advisor`
`LiveAdvisorAdapter implements ReadOnlyAdapter`: chụp **vùng cần đọc** (`mss` region, theo `ScanPlan` – R-04) của cửa sổ game **chỉ đọc**, đẩy `Frame` vào queue; client rect nhận từ `ScanPlan.clientRect` (do Session Manager lấy qua `window_locator` – adapter **không** tự gọi API cửa sổ). Capture stream mất ⇒ tự mở lại với backoff (`capture.reopen_backoff_ms`, mặc định 3000) và log thưa (`CAPTURE_REOPENED` lần 1 rồi mỗi `capture.reopen_log_every` lần – R-11). **Cấm** import: danh sách ở SAFETY §5. **Không có**: `execute`, `startMatch`, hàm gửi phím/chuột, spawn shell. **Config**: `capture.*`. **Test**: test tĩnh import; test "không có thuộc tính execute/startMatch"; test fake capture backend; mất stream → backoff + log thưa.

### 11.7 `advisor_output`
`AdvisorOutput` với các đích `log`, `dashboard`, `overlay` (qua sink đăng ký); quản lý TTL, thay thế gợi ý cũ khi state đổi, gom nhóm; `suggestion_clear` khi `spectating`; **không** nhận `Suggestion` có `feature` tắt (phòng thủ lớp 2 – đã bị `ActionController` chặn). Văn bản hiển thị = `message_key` + `params` render bằng `apps/dashboard/src/i18n/vi.json` (RV-08).
**Overlay (R-07, R-16)**: cửa sổ **top-level riêng**, trong suốt, always-on-top, **click-through**, định vị theo `height/1080` neo tâm; người chơi dùng **borderless windowed** (hệ thống **không** tự sửa file game từ đường live; có thể dùng tiện ích riêng `game_config_tool` §11.12 hoặc người chơi tự đổi – R-15); **loại overlay khỏi frame capture** (`setContentProtection`/`WDA_EXCLUDEFROMCAPTURE`) hoặc chỉ vẽ ngoài vùng cần đọc; hạ/ẩn overlay khi che thẻ đang chọn; `contextIsolation:true`, `nodeIntegration:false`, preload tối thiểu.
**Backend overlay (quyết định 15/12/2026)**: `overlay.backend: window` (**mặc định**, cửa sổ Electron/Tauri riêng ở `code/apps/overlay`) hoặc `overlay.backend: overwolf` (ứng dụng ow-electron/Overwolf SDK chính thức ở `code/apps/overlay_overwolf`, **tuỳ chọn**; cần `policy.overwolf_approval_ref` + xác nhận Riot – V-24, G-15). Cả hai backend nhận cùng `Suggestion`/`message_key` qua `/ws/advisor`; `advisor_output` không biết backend. **DLL injection/hook tự viết vẫn bị cấm.**
**Config**: `advisor.targets`, `advisor.suggestion_ttl_ms`, `advisor.max_visible`, `overlay.*`. **Test**: TTL, thay thế, không gửi gì tới game (không import cấm); **overlay không xuất hiện trong frame capture** (S-15); click-through; cờ `contextIsolation`.

### 11.8 `api` và `dashboard`
REST: `POST /api/session/start`, `POST /api/session/stop` (STOP), `GET /api/session`, `GET /api/sessions/{id}/report`, `GET /api/health` (`policy_profile`, feature đang bật, `HEALTH_SUMMARY` gần nhất). WebSocket `/ws/state` (state, transition, event, health, warning) và `/ws/advisor` (suggestion, suggestion_clear) – DATA_FLOW §9. Chỉ bind `127.0.0.1` (`api.host`). Dashboard: React + i18n tiếng Việt (`vi.json`, RV-08); nút STOP luôn bật; hiển thị state machine, GameState (trường weak có nhãn "chưa nhận chắc"), log, health, gợi ý (chỉ feature đang bật), báo cáo + timeline. **Test**: contract test API (OpenAPI), Vitest cho component, Playwright e2e (STOP hoạt động ở mọi state).

### 11.9 `bootstrap` (composition root)
Nơi **duy nhất** tạo đối tượng cụ thể và nối DI. Quy tắc nối theo `adapter.type`:
| adapter.type | ExecutableAdapter | ReadOnlyAdapter | ActionController.mode | StateMachine.mode |
|---|---|---|---|---|
| simulator | `SimulatorAdapter` | – | EXECUTE | drive |
| replay | `null` | `ReplayAdapter` | SUGGEST_ONLY | observe |
| live_advisor | `null` | `LiveAdvisorAdapter` | SUGGEST_ONLY | observe |

**Nối theo feature và profile (R-14)**: `bootstrap` tính `FeaturePolicy` từ config rồi **chỉ dựng** những gì feature cho phép:
- `policy.profile=personal_local` ⇒ **không** dựng `DecisionPipeline` cho Item/Resource/Augment ở live, **không** dựng `AdvisorOutput` kênh `overlay` cho gợi ý (overlay có thể chỉ hiển thị tham chiếu tĩnh nếu `static_reference` bật);
- feature nào `false` ⇒ module quyết định tương ứng không được đưa vào `DecisionPipeline` (ví dụ `augment_hint=false` ⇒ không có `AugmentSelection` ở live);
- `window_locator`, `clip_recorder` chỉ được dựng khi `adapter.type=live_advisor` (locator) / `privacy.store_frames=true` (recorder); `overlay.enabled=false` ⇒ không dựng overlay.
`bootstrap` ở `live_advisor` **không import** `simulator` (lazy import theo nhánh; kiểm tra bằng test). Cuối `bootstrap` gọi `SafetyGuard.assertStartup` (G-01…G-16).

**Nguồn state ở live (OQ-02b)**: `live.state_source=vision` (mặc định) dựng `LiveAdvisorAdapter`; `gep` dựng `GepStateSource` (§11.13); `hybrid` dựng cả hai và ghép theo từng trường (`FieldReading.source`). Backend overlay chọn theo `overlay.backend` (không import SDK Overwolf). `game_config_tool` **không bao giờ** được `bootstrap` dựng/import (G-16).

### 11.10 `window_locator` (ĐỀ XUẤT – CHỜ XÁC NHẬN, OQ-18; R-15)
**Trách nhiệm**: tìm cửa sổ client TFT và trả `ClientRect` + DPI + monitor + cờ `borderless` để `LayoutProfile` quy đổi toạ độ. **Chỉ đọc**: package nhỏ, **tách khỏi allowlist của `adapters_live_advisor`**, chỉ được gọi `GetForegroundWindow`, `GetClientRect`, `ClientToScreen`, `GetWindowThreadProcessId` (và truy vấn DPI/monitor chỉ đọc).
```ts
interface WindowLocator { locate(titlePattern: string): ClientInfo | null }   // ClientInfo { rect, dpi_scale, monitor, borderless, pid }
```
**Cấm** trong package: spawn shell/PowerShell/subprocess; ghi file trong thư mục cài đặt game (kể cả `game.cfg` – việc đó chỉ do `game_config_tool` §11.12 làm, ngoài đường live); gửi message/click tới cửa sổ; đọc bộ nhớ tiến trình. Không phải borderless ⇒ cảnh báo `not_borderless` kèm hướng dẫn: người chơi tự đổi trong game **hoặc** chạy `tft-gamecfg` (hệ thống live **không** tự đổi). `ClientInfo` đi vào `ScanPlan.clientRect` qua Session Manager (DI bằng interface `WindowLocator` ở `shared`).
**Phụ thuộc**: `shared`, `config`, `app_logging`. **Config**: `window_locator.poll_ms`, `window_locator.require_borderless` (dùng `capture.window_title_pattern` cho tiêu đề). **Lỗi**: `ADAPTER_UNAVAILABLE` (không thấy cửa sổ – TRANSIENT). **Test**: fake API Windows; test tĩnh denylist (không subprocess/shell/ghi file ngoài `logs/`); chỉ 4 hàm trong allowlist; đổi DPI/monitor.

### 11.11 `clip_recorder` (ĐỀ XUẤT – CHỜ XÁC NHẬN, OQ-17; R-13)
**Trách nhiệm**: **opt-in**, chỉ khi `privacy.store_frames=true` và `clip_recorder.enabled=true`: ghi frame đã được **cắt vùng cần thiết** (và đã loại overlay của chính app) vào `datasets/recordings/<clip_id>/` cùng `meta.json` (set, độ phân giải, ngôn ngữ, layout) **chỉ cục bộ**, phục vụ tạo dataset replay/huấn luyện **do chính bạn gán nhãn** (TESTING_PLAN §3). Che tên người chơi (`privacy.mask_player_names`), xoá sau `privacy.retention_days`. Không upload, không dùng dữ liệu bên thứ ba.
**Phụ thuộc**: `shared`, `config`, `app_logging`. **Cắm vào hệ thống bằng interface `FrameSink` (`shared`) do `bootstrap` đăng ký** (Session Manager không import). **Config**: `clip_recorder.enabled`, `clip_recorder.format` (`png_sequence`|`mp4`), `clip_recorder.max_clip_minutes`, `clip_recorder.max_disk_mb`. **Event**: `CLIP_RECORDING_STARTED`/`CLIP_RECORDING_STOPPED`. **Test**: mặc định không ghi gì; ghi đúng đường dẫn/retention; mask; vượt `max_disk_mb` ⇒ dừng + cảnh báo; frame lưu không chứa overlay.


### 11.12 `game_config_tool` (ĐỀ XUẤT – CHỜ XÁC NHẬN, OQ-19; R-15; quyết định 15/12/2026)
**Trách nhiệm**: tiện ích **do người dùng kích hoạt**, tách hẳn khỏi đường live, để đặt `WindowMode` (borderless) trong `game.cfg` và khôi phục. Entry point riêng `tft-gamecfg [apply|restore|status]` (CLI; có thể gọi từ dashboard qua API tách biệt nhưng chạy tiến trình riêng, không nạp vào tiến trình phiên – G-16).
```ts
interface GameConfigTool {
  status(): { gameRunning: boolean; current: Record<string,string>; backups: BackupInfo[] };
  apply(req: { key: "WindowMode"; value: "borderless"; confirmed: true }): ApplyResult;   // throw nếu game đang chạy / thiếu xác nhận / thiếu backup
  restore(backupId?: string): RestoreResult;                                                // mặc định bản gần nhất
}
```
**Quy tắc cứng**: (1) từ chối khi `process_names` đang chạy (`GAME_CONFIG_REFUSED`); (2) sao lưu có băm **trước** khi ghi; (3) cần `confirmed=true` từ thao tác người dùng (không có chế độ im lặng); (4) chỉ khoá `allowed_keys=[WindowMode]` (hằng); ghi nguyên tử; (5) log `GAME_CONFIG_CHANGED`/`GAME_CONFIG_RESTORED`/`GAME_CONFIG_REFUSED` (qua `app_logging`); (6) không import vào package live/session/bootstrap; (7) mặc định `enabled=false`.
**Phụ thuộc**: `shared`, `config`, `app_logging` (+ `psutil` đọc danh sách tiến trình). **Config**: `game_config_tool.*`. **Lỗi**: `SAFETY_VIOLATION` (cố ghi khoá ngoài allowlist), `STORAGE_WRITE_FAILED` (ghi/khôi phục thất bại → tự khôi phục từ backup). **Test**: S-21 (từ chối khi game chạy; không backup ⇒ không ghi; thiếu xác nhận ⇒ không ghi; chỉ `WindowMode`; restore trả đúng băm; không ghi file khác; không bị import từ package live), F-26.

### 11.13 `adapters_gep` (ĐỀ XUẤT – CHỜ XÁC NHẬN, OQ-02b; R-08; quyết định 15/12/2026)
**Trách nhiệm**: `GepStateSource implements ReadOnlyAdapter` (`adapterType="live_advisor"`, `Observation.kind="state"`): nhận sự kiện **Game Events Provider của Overwolf** do ứng dụng `overlay_overwolf` đẩy qua loopback (`/ws/ingest/gep`, chỉ nhận) và ánh xạ sang `GameState` (tên trường theo schema GEP công khai – R-08). Chỉ đọc; **không** có `execute`/`startMatch`; không có SDK Overwolf trong package (nhận dữ liệu qua interface `StateIngest` ở `shared` do `api`/`bootstrap` nối). GEP phủ một phần state (không khay đồ/thẻ lõi đang hiện) nên `hybrid` ghép với vision theo từng trường; mỗi `FieldReading` có `source ∈ {gep, vision, derived}` và vẫn tuân thủ "không đoán"; mâu thuẫn GEP↔vision ⇒ trường `weak` + cảnh báo. GEP im lặng quá `live.gep.stale_seconds` ⇒ `GEP_SOURCE_LOST`; `hybrid` quay về vision, `gep` thuần ⇒ cảnh báo `no_valid_state`.
**Phụ thuộc**: `shared`, `config`, `app_logging`. **Config**: `live.state_source`, `live.gep.*` (V-25). **Event**: `GEP_SOURCE_CONNECTED`, `GEP_SOURCE_LOST`. **Test**: ánh xạ GEP→`GameState` (fixture JSON); không có `execute`/`startMatch`; không import socket/subprocess (S-01/S-17 mở rộng); hybrid ghép đúng nguồn; GEP mất → fallback; từ chối khởi động khi thiếu phê duyệt (V-25, I-16).

### 11.14 `meta_sync` (D-6 – đã chốt; phase: static sau P1, aggregator trước P6)
**Trách nhiệm**: cập nhật catalog/meta từ nguồn Riot công khai — **không** dùng model/meta CoachingTFT. Hai luồng:

1. **Static catalog sync (Data Dragon)**  
   - Kiểm tra `versions.json` theo lịch + khi khởi động; có patch mới → tải champions/traits/items/augments/ảnh, chuẩn hoá vào Data Catalog, gắn `patch`/`set` version, **giữ bản cũ** cho replay.  
   - **Set 19.1 (1/12/2026)**: TFT Data Dragon theo lịch patch TFT, bỏ spritesheet, đổi tên file/định danh/schema — **đọc tài liệu Riot hiện hành** trước khi thiết kế parser. Parser có **version + schema validate**; lỗi sync → **giữ catalog cũ** + log (không crash phiên đang chạy).

2. **Meta stats aggregator (Riot TFT API)**  
   - `tft-league-v1` → người chơi cao cấp theo vùng; `tft-match-v1` → trận gần đây.  
   - Tổng hợp **ẩn danh** theo patch: `avg_placement` / `top4_rate` / `pick_rate` cho augment, item, trait/đội hình. **Loại** Legend win rate / lõi Legend.  
   - API key **chỉ** biến môi trường (`TFTA__RIOT__API_KEY` hoặc tương đương); không commit; không ghi key vào log; HTTPS; tôn trọng rate limit (personal key) với backoff + cache; chạy nền.  
   - Config: `meta_sync.enabled`, `schedule`, `regions`, `tiers`, `sample_size`, `min_games_threshold` — **không hardcode**.

**Ràng buộc live:** Live Advisor dùng **snapshot meta khoá khi bắt đầu trận**; **không** cập nhật/tính lại meta trong lúc trận đang diễn ra (nhóm A = dữ liệu có trước trận).

**Phụ thuộc**: `shared`, `config`, `app_logging`, `data_catalog` (ghi catalog đã chuẩn hoá). **Không** import adapters/session. Bootstrap chỉ dựng khi `meta_sync.enabled=true` (ngoài đường hot tick). **Lỗi**: giữ catalog/snapshot cũ; `META_SYNC_FAILED` (log). **Test**: xem TESTING_PLAN (parser fixture cũ/mới; catalog không đổi khi lỗi; key không trong log; không field Legend WR; snapshot bất biến trong trận).  
**Ma trận §12**: khi triển khai code, thêm package #24 L3 (cạnh tới `shared`/`config`/`app_logging`/`data_catalog`); số module/cạnh cập nhật bằng script — **chưa đổi ma trận 23 package** cho tới khi có code.

## 12. Ma trận phụ thuộc (không có vòng)

● = hàng **import** cột. Quy tắc: chỉ được import module ở **tầng thấp hơn** (cột có số tầng nhỏ hơn). Ma trận dưới đây được **sinh bằng script** và đã kiểm tra: **0 chu trình (DFS)**, **0 vi phạm tầng**, 23 module, 92 cạnh. Kiểm tra tự động bằng `import-linter` trong CI (contract "layers" + "forbidden"). Thay đổi so với v1: thêm `window_locator`, `game_config_tool` (L3), `clip_recorder`, `adapters_gep` (L4); các module này chỉ phụ thuộc `shared/config/app_logging` và được cắm bằng DI/interface ở `shared` (nên `session_manager` không import chúng). `bootstrap` **không** import `game_config_tool` (G-16). SDK Overwolf nằm ngoài backend Python (`code/apps/overlay_overwolf`).

| # | Module (package) | Tầng | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 01 | `shared` | L0 | – |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 02 | `config` | L1 | ● | – |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 03 | `app_logging` | L2 | ● | ● | – |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 04 | `safety_guard` | L3 | ● | ● | ● | – |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 05 | `data_catalog` | L3 | ● | ● | ● |  | – |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 06 | `window_locator` | L3 | ● | ● | ● |  |  | – |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 07 | `game_config_tool` | L3 | ● | ● | ● |  |  |  | – |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 08 | `simulator` | L4 | ● | ● | ● |  | ● |  |  | – |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 09 | `adapters_replay` | L4 | ● | ● | ● |  |  |  |  |  | – |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 10 | `adapters_live_advisor` | L4 | ● | ● | ● |  |  |  |  |  |  | – |  |  |  |  |  |  |  |  |  |  |  |  |  |
| 11 | `adapters_gep` | L4 | ● | ● | ● |  |  |  |  |  |  |  | – |  |  |  |  |  |  |  |  |  |  |  |  |
| 12 | `advisor_output` | L4 | ● | ● | ● |  |  |  |  |  |  |  |  | – |  |  |  |  |  |  |  |  |  |  |  |
| 13 | `game_state_recognition` | L4 | ● | ● | ● |  | ● |  |  |  |  |  |  |  | – |  |  |  |  |  |  |  |  |  |  |
| 14 | `gameplay_scenario` | L4 | ● | ● | ● |  | ● |  |  |  |  |  |  |  |  | – |  |  |  |  |  |  |  |  |  |
| 15 | `item_management` | L4 | ● |  |  |  |  |  |  |  |  |  |  |  |  |  | – |  |  |  |  |  |  |  |  |
| 16 | `resource_management` | L4 | ● |  |  |  |  |  |  |  |  |  |  |  |  |  |  | – |  |  |  |  |  |  |  |
| 17 | `augment_selection` | L4 | ● |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | – |  |  |  |  |  |  |
| 18 | `reporting` | L4 | ● | ● | ● |  |  |  |  |  |  |  |  |  |  |  |  |  |  | – |  |  |  |  |  |
| 19 | `clip_recorder` | L4 | ● | ● | ● |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | – |  |  |  |  |
| 20 | `action_controller` | L5 | ● | ● | ● | ● |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | – |  |  |  |
| 21 | `session_manager` | L6 | ● | ● | ● | ● | ● |  |  |  |  |  |  |  | ● | ● | ● | ● | ● | ● |  | ● | – |  |  |
| 22 | `api` | L7 | ● | ● | ● | ● |  |  |  |  |  |  |  | ● |  |  |  |  |  | ● |  |  | ● | – |  |
| 23 | `bootstrap` | L8 | ● | ● | ● | ● | ● | ● |  | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | ● | – |

**Thứ tự topo (thứ tự triển khai hợp lệ):**
1. `shared` (L0)
2. `config` (L1)
3. `app_logging` (L2)
4. `safety_guard` (L3)
5. `data_catalog` (L3)
6. `window_locator` (L3)
7. `game_config_tool` (L3)
8. `simulator` (L4)
9. `adapters_replay` (L4)
10. `adapters_live_advisor` (L4)
11. `adapters_gep` (L4)
12. `advisor_output` (L4)
13. `game_state_recognition` (L4)
14. `gameplay_scenario` (L4)
15. `item_management` (L4)
16. `resource_management` (L4)
17. `augment_selection` (L4)
18. `reporting` (L4)
19. `clip_recorder` (L4)
20. `action_controller` (L5)
21. `session_manager` (L6)
22. `api` (L7)
23. `bootstrap` (L8)

**Hợp đồng cấm bổ sung (import-linter `forbidden`):**
- `action_controller` ⛔ `simulator`, `adapters_replay`, `adapters_live_advisor`, `adapters_gep`.
- `adapters_live_advisor`, `adapters_replay`, `adapters_gep` ⛔ `simulator`, `action_controller`, `session_manager`, `safety_guard`, `window_locator`, `game_config_tool` và mọi thư viện input-injection (SAFETY §5).
- `window_locator` ⛔ mọi thứ ngoài `shared`/`config`/`app_logging`; ⛔ `subprocess`, `os.system`, ghi file ngoài `logs/` (R-15).
- `game_config_tool` ⛔ bị import bởi **bất kỳ** module nào khác (chỉ là entry point độc lập); ⛔ mạng, input, ghi ngoài `game_dir/<config_file>` và `backup_dir`.
- `item_management`, `resource_management`, `augment_selection` ⛔ mọi thứ ngoài `shared` (kể cả `config`, `app_logging` – chúng thuần).
- `game_state_recognition` ⛔ `adapters_*`, `simulator`, `window_locator` (nhận `Frame` và `ScanPlan` qua tham số).
- `reporting` ⛔ `session_manager` (Session Manager gọi Reporting, không ngược lại).
- `clip_recorder` ⛔ `session_manager`, `adapters_*` (cắm qua `FrameSink`).
- `bootstrap` ở nhánh `live_advisor` ⛔ import `simulator`.

Giải thích các điểm dễ gây vòng: (1) Reporting không biết Session Manager – nhận dữ liệu qua `MatchResult`/`SessionRecord`; (2) Safety Guard không biết Action Controller – Action Controller gọi `SafetyGate`/`FeaturePolicy` do Safety Guard cấp; (3) Logging không biết api – WebSocket đăng ký như một `EventSink` từ `api`, probe của HealthReporter truyền qua callback; (4) Decision modules không biết Scenario – nhận `ScenarioDirective` (kiểu ở `shared`) qua `DecisionContext`; (5) `window_locator`, `clip_recorder`, `adapters_gep` gắn vào qua interface `WindowLocator`/`FrameSink`/`StateIngest` ở `shared` (`api` đẩy dữ liệu GEP vào `StateIngest`, không import `adapters_gep`).
