# GAMEPLAY_WORKFLOW – Quy trình 9 bước theo từng chế độ

Ký hiệu: **S** = Simulator (tự động, thực thi), **R** = Replay (offline, đo nhận diện), **L** = Live Advisor (chỉ đọc, gợi ý, người chơi tự thao tác). Tên state/event/error theo SYSTEM_ARCHITECTURE §5 và §8.

## 0. Tổng quan vòng lặp

```mermaid
flowchart TD
  A[1 Khởi tạo phiên] --> B[2 Tham gia trận]
  B --> C[3 Nhận diện trạng thái]
  C --> D{phase}
  D -->|PLANNING| E[4 Trang bị + 5 Vàng/đặt tướng]
  D -->|AUGMENT_SELECT| F[6 Chọn augment]
  D -->|COMBAT/CAROUSEL| G[7 Theo dõi]
  E --> G
  F --> G
  G -->|chưa kết thúc| C
  G -->|MATCH_ENDED / SURRENDER_TRIGGERED| H[9a Ghi nhận MatchResult]
  H -->|còn lượt| B
  H -->|đủ số trận / STOP| I[8 Kết thúc phiên]
  I --> J[9b Xuất báo cáo]
```

Trong trận, mỗi **tick** (S) hoặc mỗi **frame/ScanPlan** (R, L) chạy pipeline: `ScanScheduler.plan → observe → (recognize + N-frame confirm) → update state → detect transition → scenario directive → decision modules (chỉ feature bật ở L) → Action Controller (feature gate) → events` (DATA_FLOW §5). Ở L với `policy_profile=personal_local`, pipeline dừng sau bước cập nhật state: hệ thống chỉ **quan sát và ghi** (SAFETY §2.2).

---

## 1. Khởi tạo phiên (INITIALIZING)

| | S | R | L |
|---|---|---|---|
| **Input** | config `sim`, scenario YAML, seed list | config `test/dev`, đường dẫn dataset replay | config `live-advisor`, scenario, `policy.profile`, hiệu chỉnh vùng capture (layout nền chuẩn 1080p) |
| **Hành động** | Load+validate config → Safety startup guard → load Data Catalog (đúng `tft_set`) → load+validate scenario → khởi tạo logging → tạo `SessionRecord` → tạo composition root (có `SimulatorAdapter`) | như S nhưng adapter = `ReplayAdapter`; **không** tạo ExecutableAdapter | như R với `LiveAdvisorAdapter`; chạy **kiểm tra read-only đầy đủ** (SAFETY §4, G-01…G-16); `window_locator` tìm cửa sổ client, kiểm tra **borderless** (nếu không: cảnh báo `not_borderless` kèm hướng dẫn: tự đổi trong game hoặc chạy tiện ích riêng `tft-gamecfg` khi game đang tắt – đường live không sửa file game); nếu `live.state_source∈{gep,hybrid}`: chờ `GepStateSource` kết nối (`GEP_SOURCE_CONNECTED`), độ phân giải/ngôn ngữ khớp `capture.*`; nạp model + kiểm tra hợp đồng (`MODEL_CONTRACT_MISMATCH` nếu lệch) và khởi động `InferenceWorker` |
| **Output** | `SESSION_STARTED`, state → QUEUEING | như S | như S + trạng thái "Đang chờ bạn vào trận" |
| **Thành công** | Mọi kiểm tra OK | Dataset tồn tại, có nhãn khi `replay.require_labels=true` | Guard OK, capture đọc được 1 frame thử |
| **Thất bại** | `CFG_INVALID`, `SCENARIO_INVALID`, `CATALOG_MISSING` → ERROR | + `DATASET_NOT_FOUND` → ERROR | + `SAFETY_VIOLATION` (FATAL, từ chối chạy – gồm vi phạm policy G-13), `MODEL_CONTRACT_MISMATCH` (FATAL), `FRAME_CAPTURE_FAILED` lặp → ERROR |

## 2. Tham gia trận (QUEUEING → LOADING → IN_GAME)

| | S | R | L |
|---|---|---|---|
| **Input** | `matches_done`, seed kế tiếp | clip kế tiếp trong dataset | frame màn hình |
| **Hành động** | Kiểm tra `matches_done < max_matches_per_session` → `adapter.startMatch(seed)` → mô phỏng thời gian queue/loading (`simulator.queue_ticks`, `load_ticks`) | Mở clip, đọc metadata | **Chỉ quan sát**: recognition phát hiện màn hình lobby/loading/in-game; người chơi tự vào trận; **không** có hành động nào lên client |
| **Output** | `MATCH_STARTED` (match_id, seed) | `MATCH_STARTED` (clip_id) | `MATCH_STARTED` khi phát hiện vào trận |
| **Thành công** | → IN_GAME(PLANNING) trong ≤ `timeouts.queue_seconds + load_seconds` | clip mở được | phát hiện in-game |
| **Thất bại** | `QUEUE_TIMEOUT`/`MATCH_LOAD_TIMEOUT` → RECOVERING (thử `startMatch` lại) | `CLIP_UNREADABLE` → bỏ qua clip + log, tiếp clip sau | timeout chỉ là **cảnh báo trên dashboard**; không retry vì không có gì để retry |

Giới hạn: ở S/R nếu `matches_done ≥ max_matches_per_session` → không vào QUEUEING mà → SESSION_END (FR-02). **Ở L không có `max_matches`** (RV-04): vào trận do người chơi quyết định; giới hạn phiên tuỳ chọn là `live.max_matches_advised` (null = không giới hạn) — đạt N trận đã ghi nhận → `SESSION_END` với `ADVISE_LIMIT` (v2.1).

## 3. Nhận diện trạng thái trận

| | S | R | L |
|---|---|---|---|
| **Input** | `Observation{kind:"state"}` | `Observation{kind:"frame"}` + nhãn | `Observation{kind:"frame"}` |
| **Hành động** | Validate schema `GameState` (bỏ qua CV); mọi `FieldReading` có `confidence=1.0`, `weak=false` | `ScanScheduler` lập `ScanPlan`; `recognize` (lai theo loại đối tượng) → `GameState` với `FieldReading{value, confidence, second_best, margin, weak}`; so với nhãn → `RecognitionStats` | như R, không có nhãn, capture theo vùng của `ScanPlan` |
| **Output** | `GameState` | `GameState`, `RecognitionStats` | `GameState` |
| **Thành công** | Hợp lệ | Hợp lệ; accuracy cập nhật | Hợp lệ; trường cần dùng không `weak` (confidence ≥ `min_field_confidence` **và** margin ≥ `min_margin`) |
| **Thất bại** | `STATE_INCONSISTENT` (vd gold âm) → RECOVERABLE | như L | Trường `weak` → `null` + nhãn "chưa nhận chắc"; module quyết định trả `NOOP FIELD_WEAK` (không đoán); nhiều frame liên tiếp weak (`recognition.max_low_conf_frames`) → cảnh báo "không đọc được màn hình"; không có state hợp lệ quá `no_valid_state_seconds` → `NO_VALID_STATE` (cảnh báo + ẩn gợi ý); tên/ID ngoài catalog → weak + `UNKNOWN_CATALOG_KEY`; worker nhận diện chết → restart + CPU fallback |

Quy tắc **làm mượt**: GameState mới được chấp nhận nếu qua kiểm tra nhất quán (HP không tăng, gold không vượt trần hợp lý, stage không lùi) **và** đạt `recognition.confirm_frames` (thẻ lõi: `confirm_frames_core`) frame liên tiếp giống nhau (R-05).

Quy tắc **pha và stage (R-06)**:
- **Stage fallback**: không đọc được stage ⇒ suy từ cấp (bảng trong catalog, ví dụ cấp 5→stage 2, 6→3, 8→4) và gắn `derived_fields=["stage"]`; tính năng phụ thuộc stage chỉ dùng khi `recognition.allow_derived_stage=true`.
- **Round đặc biệt (chọn lõi, carousel) lấy từ `catalog.round_schedule`** theo set, không hardcode `2-1/3-2/4-2`; `ScanScheduler` chỉ bật detector lõi trong round chọn lõi.
- **Xem bàn người khác** (`spectating=true`) ⇒ ẩn mọi gợi ý.
- **Bắt đầu giữa trận** (`started_mid_match=true`) ⇒ bỏ dữ liệu cũ, chờ đủ N frame; round 1-1 dữ liệu giả bị bỏ qua.

## 4. Thao tác trang bị (Item Management)

| | S | R | L |
|---|---|---|---|
| **Input** | `GameState.items`, `board`, `bench`, `ScenarioDirective.items` | như S | như S |
| **Hành động** | `ItemManagement.decide()` → `EQUIP_ITEM`(item_id, unit_id) theo `items.priority` và công thức/nhóm hiệu ứng từ catalog, chỉ khi phase cho phép (PLANNING/CAROUSEL); ở carousel/vòng item-select → `PICK_CAROUSEL`/`PICK_ITEM_CHOICE` theo `items.carousel_priority`/`choice_priority` → Action Controller → `SimulatorAdapter.execute` | intent → `AdvisorOutput(log)`; so với hành động nhãn nếu dataset có | *(chỉ khi `item_craft`/`carousel`/`item_select` bật – nhóm C, cần `riot_approved`)* intent → `Suggestion` (`message_key` + `params`, render `vi.json`: "Gắn <item> cho <unit>") lên overlay; **người chơi tự kéo-thả**. Feature tắt ⇒ không có gợi ý (`FEATURE_DISABLED_BY_POLICY`) |
| **Output** | `INTENT_EXECUTED`; item được gắn trong sim; ghép item hoàn chỉnh nếu đúng công thức | `SUGGESTION_PUBLISHED` (target=log) | `SUGGESTION_PUBLISHED` (target=overlay) |
| **Thành công** | `ActionResult.status = EXECUTED` | PUBLISHED | PUBLISHED; (tuỳ chọn) khi quan sát thấy item đã được gắn → đánh dấu "đã làm" |
| **Thất bại** | `INTENT_REJECTED_PRECONDITION` (unit đã rời board, item không còn) → huỷ, quyết định lại tick sau; lặp quá `action.max_consecutive_rejections` → RECOVERABLE | – | Gợi ý hết hạn khi state đổi → tự ẩn (`INTENT_REJECTED_STALE`) |

## 5. Sử dụng vàng theo kịch bản (Resource Management)

| | S | R | L |
|---|---|---|---|
| **Input** | `gold, level, xp, shop, bench, board, stage`, `ScenarioDirective.economy` | như S | như S |
| **Hành động** | `ResourceManagement.decide()` theo thứ tự: (1) lấp board theo level (`BUY_CHAMPION` nếu board thiếu và có tướng phù hợp ở shop, `PLACE_UNIT` từ bench); (2) `BUY_XP` theo ngưỡng stage; (3) `REROLL_SHOP` theo ngưỡng; (4) giữ `min_gold_reserve` và mốc lãi; (5) `SELL_CHAMPION` nếu bench đầy (nếu bật) | intent → log, so với nhãn | *(chỉ khi `shop_marks`/`economy_hint`/`board_hint` bật)* gợi ý "Mua <champion> ở ô shop 3", "Đặt <champion> vào C4" (`board_hint`, ĐỀ XUẤT – OQ-15), "Mua XP", "Reroll"; trường weak → không gợi ý |
| **Output** | Chuỗi `ActionResult`; gold giảm đúng chi phí | log | Suggestion |
| **Thành công** | Vàng không âm; board đầy theo level khi đủ tài nguyên | – | Gợi ý đúng ô/vị trí |
| **Thất bại** | Thiếu vàng/ô trống (`INTENT_REJECTED_PRECONDITION`); đối thủ hết tướng trong pool → `NOOP` + log `POOL_EXHAUSTED` | – | Shop nhận diện sai → NOOP, không gợi ý |

**Mua tướng khi sàn thiếu**: điều kiện kích hoạt `len(board) < level` **và** không có tướng nào trên bench đặt được; chọn tướng theo `target_units (scenario file)` (danh sách ưu tiên) rồi theo trait hiện có; nếu không tướng nào trong shop khớp danh sách → mua tướng rẻ nhất có ích cho trait (`economy.fill_board_fallback = cheapest`) – hành vi fallback này là **ĐỀ XUẤT – CHỜ XÁC NHẬN (OQ-03)**.

## 6. Nhận diện và chọn lõi nâng cấp (augment)

| | S | R | L |
|---|---|---|---|
| **Input** | `GameState.offered_augments` (≤ 3), `chosen_augments`, `ScenarioDirective.augments` | `offered_augments` nhận diện từ ảnh (tên + tier) + nhãn | như R, realtime |
| **Hành động** | State → AUGMENT_SELECT; `AugmentSelection.decide()` chấm điểm = `w_priority·priority + w_tier·tier + w_comp·comp_fit` (ĐỀ XUẤT, OQ-04) → `SELECT_AUGMENT(index)` → execute | chọn index, so với nhãn (nếu có) | *(chỉ khi `augment_hint` bật)* Gợi ý "Chọn augment 2" + lý do (điểm thành phần); không hiển thị win rate/tier-list thống kê của augment (SAFETY §2.1) |
| **Output** | `AUGMENT_SELECTED` (index, scores) | log + so sánh | Suggestion |
| **Thành công** | Chọn trước khi hết `simulator.augment_select_seconds` | – | Hiển thị trong ≤ NFR-04 |
| **Thất bại** | Hết giờ → simulator tự chọn ngẫu nhiên theo seed + event `AUGMENT_TIMEOUT`; `offered_augments` trống → chờ tick sau | Tên augment không có trong catalog → `RECOGNITION_LOW_CONFIDENCE` | Tên không chắc → NOOP + cảnh báo "không đọc rõ augment" (không đoán) |

## 7. Theo dõi trạng thái trận

| | S | R | L |
|---|---|---|---|
| **Hành động** | Mỗi tick: cập nhật state, phát hiện chuyển phase (COMBAT_START/END, CAROUSEL, AUGMENT_OFFERED), kiểm tra HP, kiểm tra `surrender_at_stage`, kiểm tra stale, đẩy state lên dashboard | Mỗi frame như L, thêm đo accuracy | Mỗi frame/ScanPlan: suy ra phase, cập nhật dashboard (và overlay nếu bật), phát cảnh báo; ghi `RoundMilestone` vào timeline (R-13); **không** can thiệp |
| **Surrender** | Khi stage hiện tại ≥ `surrender_at_stage` (mặc định "3-5"): Gameplay Scenario **trả** `SURRENDER` intent (priority cao nhất) → Action Controller execute → **Session Manager** nhận `ActionResult` và dispatch `SURRENDER_TRIGGERED` → GAME_OVER (`match_end_reason=SURRENDERED`) (RV-02, RV-03) | Không áp dụng (chỉ ghi `SCENARIO_MILESTONE_REACHED` vào log, do Session Manager phát) | Mốc kịch bản chỉ là **thông báo trung tính** (`milestone_notice`, nhóm C – mặc định **tắt**, thuộc phạm vi mở rộng OQ-09); **không** tạo gợi ý đầu hàng. Nếu tắt: chỉ ghi log. Mọi hành động do người chơi tự quyết |
| **Thành công** | Phát hiện kết thúc trận ≤ 2 tick | – | – |
| **Thất bại** | `STATE_STALE` (không đổi sau `monitoring.stale_state_seconds`) → RECOVERING; `ILLEGAL_TRANSITION` → RECOVERING | Tương tự L | Frame lỗi → TRANSIENT retry (capture mở lại với backoff, log thưa); stale/`NO_VALID_STATE` → cảnh báo + ẩn gợi ý; transition lạ → `OBSERVE_RESYNC` |

## 8. Kết thúc phiên (SESSION_END / ERROR / STOPPED → IDLE)

Một quy trình `finalize_session(session_end_reason)` dùng chung cho mọi đường kết thúc:

1. Dừng tick loop, huỷ intent đang chờ (STOP: huỷ ngay).
2. Đóng adapter (`close()`); đảm bảo không có tiến trình capture/overlay còn chạy ngầm.
3. Nếu đang giữa trận: dựng `MatchResult` ở trạng thái `INCOMPLETE` (`match_end_reason=STOPPED|ERROR`).
4. Flush log (kèm `HEALTH_SUMMARY` cuối), ghi `SessionRecord.ended_at`, `session_end_reason` ∈ {COMPLETED, LIMIT_REACHED, ADVISE_LIMIT, STOPPED, ERROR}; dừng `InferenceWorker`, `clip_recorder`, `window_locator`.
5. Gọi Reporting (bước 9) – kể cả khi lỗi.
6. Phát `SESSION_ENDED`, state → IDLE.

| | S | R | L |
|---|---|---|---|
| Kết thúc bình thường | Đủ `max_matches_per_session` → `session_end_reason=LIMIT_REACHED` | Hết clip → `COMPLETED`; đủ giới hạn → `LIMIT_REACHED` | Người dùng bấm "Kết thúc phiên" → `COMPLETED`; hoặc khi trận thứ N (`live.max_matches_advised`, mặc định `null` = không giới hạn) đã được ghi nhận → `SESSION_END` ngay với `session_end_reason=ADVISE_LIMIT` (giống pattern `LIMIT_REACHED` ở simulator; `max_matches` không áp dụng – RV-04, v2.1) |
| STOP | Dừng ≤ NFR-07 | Dừng | Ngừng capture và gợi ý ≤ NFR-07 |

## 9. Ghi nhận kết quả và xuất báo cáo

| Bước nhỏ | Mô tả |
|---|---|
| 9a (sau mỗi trận, state RECORDING) | Dựng `MatchResult` (placement, duration, hp_final, actions_count, errors_count, `match_end_reason`, augments, recognition stats nếu R/L) (+ `timeline` theo round – R-13; `match_end_reason`) → lưu **nguyên tử** (ghi file tạm + rename) vào `results/<session_id>/match_<n>.json` → event `RESULT_RECORDED` → mới được sang QUEUEING |
| 9b (cuối phiên) | `Reporting.generate(session_id)`: tổng hợp từ `MatchResult` + log → `report.json`, `report.md`, `report.html` (OQ-05) → event `REPORT_GENERATED` |

Lỗi: ghi file thất bại → retry `storage.write_retries` lần, sau đó ghi vào `results/pending/` và đánh dấu FATAL nếu vẫn lỗi (`STORAGE_WRITE_FAILED`). Báo cáo luôn phải nêu rõ trận `INCOMPLETE` và lý do.

## 10. Bảng tình huống lỗi xuyên suốt

| Tình huống | Mode | Phát hiện | Xử lý | Kết quả |
|---|---|---|---|---|
| Config sai | S R L | Bước 1 | ERROR, không chạy | `CFG_INVALID` |
| Cố bật execute ở live | L | Startup guard | Từ chối khởi động | `SAFETY_VIOLATION` |
| Frame trống/đen | R L | Recognition | Retry, cảnh báo | TRANSIENT |
| Augment/trường đọc không rõ (weak) | R L | Confidence/margin thấp, lớp ngoài catalog | NOOP `FIELD_WEAK`; nhãn "chưa nhận chắc" | Không gợi ý sai |
| Worker nhận diện treo/chết | R L | Watchdog (`INFERENCE_TIMEOUT`/`INFERENCE_WORKER_CRASHED`) | Restart + fallback CPU; vượt `max_restarts` → RECOVERING/ERROR | State không hỏng |
| Model lệch hợp đồng | R L | Lúc nạp | Từ chối chạy | `MODEL_CONTRACT_MISMATCH` |
| Không có state hợp lệ quá lâu | S R L | Watchdog | S/R: RECOVERING; L: cảnh báo + ẩn gợi ý | `NO_VALID_STATE` |
| Mất stream capture / không thấy cửa sổ / không borderless | L | Capture, `window_locator` | Mở lại với backoff, log thưa; cảnh báo `not_borderless` (đường live không sửa file game; xem `game_config_tool`) | `CAPTURE_REOPENED`, `ADAPTER_UNAVAILABLE` |
| GEP im lặng / mất kết nối (nếu dùng) | L | `live.gep.stale_seconds` | `hybrid`: quay về vision; `gep`: cảnh báo + ẩn gợi ý | `GEP_SOURCE_LOST` |
| Chạy `tft-gamecfg` khi game đang chạy | (tiện ích) | `process_names` | Từ chối, không ghi | `GAME_CONFIG_REFUSED` |
| Tên/ID chưa có trong catalog | R L | Catalog lookup | Weak + log | `UNKNOWN_CATALOG_KEY` |
| Xem bàn người khác / bắt đầu giữa trận | R L | `spectating`, `started_mid_match` | Ẩn gợi ý / bỏ dữ liệu cũ | Không gợi ý sai |
| Intent của feature bị tắt | L | Feature gate | CANCELLED | `FEATURE_DISABLED_BY_POLICY` |
| Hành động bị simulator từ chối | S | `ActionResult.REJECTED` | Huỷ intent, quyết định lại; lặp → RECOVERING | RECOVERABLE |
| Simulator vi phạm invariant (vàng âm) | S | Kiểm tra sau mỗi tick | ERROR | `SIM_INVARIANT_BROKEN` |
| Treo không đổi state | S | stale timer | RECOVERING | |
| STOP giữa trận | S R L | Safety Guard | STOPPED, MatchResult INCOMPLETE | Có báo cáo |
| Hết giới hạn trận | S R | Session Manager | SESSION_END | `session_end_reason=LIMIT_REACHED` |
| Đạt `live.max_matches_advised` (tuỳ chọn) | L | Session Manager | Sau `RESULT_RECORDED` trận thứ N → `SESSION_END` ngay | `ADVISE_LIMIT_REACHED` + `session_end_reason=ADVISE_LIMIT` |
| Ghi kết quả lỗi | S R L | Reporting | Retry → pending → FATAL | Không mất kết quả |
