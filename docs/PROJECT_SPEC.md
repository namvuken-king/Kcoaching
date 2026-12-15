# PROJECT_SPEC – Đặc tả yêu cầu

Mỗi yêu cầu có ID, chế độ áp dụng (S = Simulator, R = Replay, L = Live Advisor) và tiêu chí nghiệm thu (AC). Ánh xạ test: xem [TESTING_PLAN.md](TESTING_PLAN.md) §12 (bảng truy vết).

## 1. Yêu cầu chức năng (FR)

### 1.1 Vòng đời phiên (bước 1, 2, 8)

| ID | Yêu cầu | Chế độ | Tiêu chí nghiệm thu |
|---|---|---|---|
| FR-01 | **Khởi tạo phiên**: nạp config theo môi trường, validate, chạy startup guard, load scenario, tạo `SessionRecord` (`session_id`) | S R L | Config sai → phiên không khởi động, mã lỗi `CFG_INVALID`, event `SESSION_REJECTED` được log. Config đúng → state `IDLE → INITIALIZING → QUEUEING`, có event `SESSION_STARTED` chứa hash config |
| FR-02 | **Giới hạn số trận**: `session.max_matches_per_session` (mặc định 20, min 1, max 100 – trần cần xác nhận, OQ-08). **Không áp dụng cho Live** (RV-04) | S R | Sau trận thứ N = giới hạn, state sang `SESSION_END`, không bắt đầu trận N+1; test với giá trị 3 và 20 |
| FR-03 | **Tham gia trận**: S – tạo match mới từ seed; R – nạp clip/đoạn ghi tiếp theo; L – phát hiện (quan sát) trận bắt đầu do người chơi tự vào | S R L | S: `QUEUEING → LOADING → IN_GAME` trong ≤ `timeouts.queue_seconds`; L: không có lời gọi nào tạo input; quá timeout → `RECOVERING` |
| FR-14 | **Kết thúc phiên**: đóng adapter, flush log, ghi `SessionRecord.ended_at`, phát event `SESSION_ENDED` với `session_end_reason` ∈ {COMPLETED, STOPPED, ERROR, LIMIT_REACHED, ADVISE_LIMIT} | S R L | Mọi đường kết thúc đều có `SESSION_ENDED` và báo cáo (kể cả khi lỗi) |

### 1.2 Nhận diện và state machine (bước 3, 7)

| ID | Yêu cầu | Chế độ | AC |
|---|---|---|---|
| FR-04 | **Game State Recognition** tạo `GameState` chuẩn từ `Frame` (R, L). Với S, adapter cung cấp `GameState` có cấu trúc trực tiếp (không qua CV) | R L (S bỏ qua) | Schema `GameState` hợp lệ 100% đầu ra; mỗi trường là `FieldReading{value, confidence, second_best, margin, weak}`; trường `weak` ⇒ `null` + nhãn "chưa nhận chắc", không đoán; chỉ đổi giá trị sau N frame liên tiếp (R-05) |
| FR-05 | **State machine** của phiên đúng sơ đồ trong SYSTEM_ARCHITECTURE §5; chuyển trạng thái không hợp lệ bị từ chối và log | S R L | Bảng transition test 100% cặp (trạng thái, event); chuyển trái phép → `IllegalTransitionError` |
| FR-11 | **Theo dõi trạng thái trận**: mỗi tick/frame cập nhật `GameState`, phát hiện state "stale" (không đổi quá `monitoring.stale_state_seconds`), HP=0 / kết thúc trận | S R L | Stale state → `RECOVERING` (S) hoặc cảnh báo trên dashboard (L); phát hiện game over trong ≤ 2 tick |
| FR-28 | **Khác biệt state machine theo mode**: S "drive" (chủ động điều khiển chuyển trạng thái); R/L "observe" (suy ra trạng thái từ GameState, chỉ ghi nhận) | S R L | Ở L không có transition nào do Session Manager "yêu cầu" game; test xác nhận `drive_enabled=false` |

### 1.3 Kịch bản và quyết định (bước 4, 5, 6)

| ID | Yêu cầu | Chế độ | AC |
|---|---|---|---|
| FR-06 | **Gameplay Scenario**: nạp YAML (ĐỀ XUẤT, OQ-03), validate schema + tham chiếu Data Catalog, trả `ScenarioDirective` theo (stage, phase) | S R L | Scenario sai schema → `SCENARIO_INVALID` liệt kê mọi lỗi (không dừng ở lỗi đầu); directive là hàm thuần của (state, scenario) |
| FR-07 | **Item Management**: quyết định `EQUIP_ITEM` theo luật cấu hình (bước 4) | S R L | Không tạo intent khi không có item/unit hợp lệ; ưu tiên theo `items.priority`; thuần, deterministic |
| FR-08 | **Resource Management – vàng** (bước 5): `BUY_XP`, `REROLL_SHOP`, `BUY_CHAMPION`, `SELL_CHAMPION` theo quy tắc kịch bản (mốc lãi, ngưỡng lên cấp/roll theo stage) | S R L | Không bao giờ tạo intent làm vàng âm; tôn trọng `economy.min_gold_reserve`; test bảng stage×gold |
| FR-09 | **Mua tướng khi sàn thiếu & đặt tướng lên sàn**: nếu `len(board) < level` và có tướng phù hợp trên bench/shop → `PLACE_UNIT` / `BUY_CHAMPION` (quyết định thiết kế: MODULE_SPECIFICATION §6) | S R L | Sau tối đa `board.fill_max_actions_per_round` hành động, board đầy tới giới hạn level nếu đủ tướng/vàng |
| FR-10 | **Augment Selection** (bước 6): chọn 1 trong ≤ 3 augment theo priority list + tier list + comp-fit (ĐỀ XUẤT, OQ-04), cấu hình được | S R L | Luôn trả đúng 1 `SELECT_AUGMENT(index)` hoặc `NOOP` có lý do (khi bất kỳ lựa chọn `weak`: confidence/margin dưới ngưỡng hoặc ngoài catalog); tie-break deterministic |
| FR-12 | **Tự đầu hàng tại `scenario.surrender_at_stage`** (mặc định `"3-5"`, `null` = tắt). **Chỉ thực thi ở Simulator** | S | Ở S, khi stage hiện tại ≥ mốc, intent `SURRENDER` được thực thi đúng 1 lần, match kết thúc với `match_end_reason=SURRENDERED` (`SURRENDER_TRIGGERED` do Session Manager phát – RV-02, RV-03). Ở L: chỉ có thể là thông báo mốc trung tính qua feature `milestone_notice` (mặc định tắt – FR-22, FR-29), không có hành động đầu hàng |

### 1.4 Thực thi và an toàn

| ID | Yêu cầu | Chế độ | AC |
|---|---|---|---|
| FR-13 | **Action Controller**: validate (precondition, an toàn, rate limit), route: S → `SimulatorAdapter.execute`; R/L → `AdvisorOutput.publish` **nếu feature tương ứng đang bật** (ngược lại `CANCELLED/FEATURE_DISABLED_BY_POLICY`); xung đột intent giải theo `priority` (RV-07) | S R L | Không có đường code nào đưa intent tới adapter R/L ngoài `AdvisorOutput`; intent hết hạn (state đã đổi) bị `INTENT_REJECTED_STALE`; feature tắt ⇒ không publish |
| FR-18 | **Emergency STOP**: nút dashboard, hotkey (`safety.emergency_stop_hotkey`), API `POST /api/session/stop`, tín hiệu `SIGINT`; từ **mọi** trạng thái → `STOPPED` | S R L | Sau STOP không còn intent nào được thực thi; độ trễ theo NFR-07; STOP idempotent |
| FR-19 | **Xử lý lỗi và phục hồi**: phân loại lỗi (TRANSIENT, RECOVERABLE, FATAL), RECOVERING có giới hạn `recovery.max_attempts`, backoff | S R L | Failure-injection (TESTING_PLAN §8, bảng phủ §8.1) đạt: lỗi transient được retry; vượt giới hạn → `ERROR` và phiên kết thúc có báo cáo |
| FR-27 | **Startup guard**: kiểm tra cấu hình/module trước khi chạy (đặc biệt live read-only) | S R L | Ở `live_advisor`, nếu bất kỳ điều kiện nào trong SAFETY §4 sai → từ chối khởi động, mã `SAFETY_VIOLATION` |
| FR-22 | **Live Advisor read-only**: capture màn hình (hoặc GEP chỉ đọc – FR-40) → recognition → (feature được bật) decision → `AdvisorOutput`. Mốc `surrender_at_stage` chỉ hiện dạng **thông báo mốc kịch bản** (`milestone_notice`, mặc định tắt), không phải khuyến nghị đầu hàng (ĐỀ XUẤT, OQ-09) | L | `LiveAdvisorAdapter` không có `execute`; test tĩnh: package live không import thư viện input-injection (SAFETY §5); không có tiến trình con gọi công cụ input |

### 1.5 Dữ liệu, báo cáo, giao diện

| ID | Yêu cầu | Chế độ | AC |
|---|---|---|---|
| FR-15 | **Ghi nhận kết quả**: mỗi trận → `MatchResult` (placement, duration, hp_final, actions_count, errors_count, `match_end_reason`, `timeline` theo round, recognition stats nếu R/L); mỗi phiên → `SessionRecord` | S R L | `MatchResult` được lưu **trước** khi chuyển sang trận kế; mất điện giữa phiên vẫn giữ kết quả các trận đã xong |
| FR-16 | **Reporting**: xuất JSON + Markdown/HTML (ĐỀ XUẤT, OQ-05): placement, duration, actions, errors, recognition accuracy | S R L | Báo cáo 20 trận sinh ra trong ≤ 5 giây; số liệu khớp tổng hợp từ log (test đối chiếu) |
| FR-17 | **Logging**: JSONL, mọi `Event` có `event_id, ts, session_id, match_id, module, level, type`; không ghi dữ liệu nhạy cảm | S R L | Lược đồ `Event` validate 100%; log xoay vòng theo `logging.rotation_mb` |
| FR-20 | **Simulator**: đủ luật cho 9 bước (shop, bench, board, XP/level, interest, round schedule, augment rounds, carousel đơn giản, combat đơn giản hoá, 8 người chơi) | S | Seed cố định → kết quả lặp lại 100%; chạy 20 trận không lỗi |
| FR-21 | **Replay + đo độ chính xác**: `ReplayAdapter` đọc dataset có nhãn; CLI `benchmark` xuất accuracy theo từng trường | R | Báo cáo accuracy theo NFR-05; so sánh với baseline được lưu |
| FR-23 | **Dashboard**: start/stop phiên, STOP khẩn cấp, trạng thái trực tiếp, log, báo cáo (phạm vi: OQ-08) | S R L | Cập nhật state ≤ `dashboard.push_interval_ms`; nút STOP luôn khả dụng ở mọi state |
| FR-24 | **Overlay**: hiển thị gợi ý (chỉ feature đang bật; `message_key` render tiếng Việt) dưới dạng cửa sổ top-level riêng, **click-through**, **loại khỏi capture**; backend `window` (mặc định) hoặc `overwolf` chính thức (FR-40) | L | Không có DLL injection/hook **tự viết**; overlay không xuất hiện trong frame (S-18); checklist SAFETY §7 |
| FR-25 | **Data Catalog**: champions, items (+ công thức, nhóm hiệu ứng), augments (+ alias ID, tên VI/EN), traits, `round_schedule`, `economy_rules`, lớp mùa cũ theo set; nguồn đề xuất Community Dragon / Riot Data Dragon (ĐỀ XUẤT); **không** dùng dữ liệu meta/model của CoachingTFT | S R L | Đổi `data_catalog.tft_set` không cần sửa code; thiếu dữ liệu → lỗi rõ ràng; key lạ → `UNKNOWN_CATALOG_KEY` |
| FR-26 | **Config theo môi trường** dev/test/sim/live-advisor, validate, override qua env var | S R L | Mỗi môi trường load được; key lạ bị từ chối (xem CONFIGURATION) |

### 1.6 Yêu cầu bổ sung v2 (từ nghiên cứu CoachingTFT và quyết định 15/12/2026)

| ID | Yêu cầu | Chế độ | Tiêu chí nghiệm thu |
|---|---|---|---|
| FR-29 | **Policy profile & cờ tính năng** (R-01, R-14): `policy.profile` ∈ {study_only, personal_local, riot_approved} + `advisor.features.*` bất biến sau khi nạp; mặc định `study_only`, mọi cờ realtime tắt; `bootstrap` không dựng feature tắt | S R L | Bảng test profile × cờ (TESTING §10.1); tổ hợp cấm → `SAFETY_VIOLATION` (V-18…V-20, G-13) |
| FR-30 | **Nhận diện lai theo loại đối tượng** + `FieldReading`, N-frame, `weak` (R-02, R-05) | R L | Test "không đoán"; benchmark theo `quality.accuracy.*` |
| FR-31 | **LayoutProfile chuẩn hoá 1080p + anchor học được; ScanScheduler theo phase/round_schedule; frame signature** (R-03, R-04) | R L | I-12, B-09 |
| FR-32 | **Stage fallback từ cấp, `spectating`, `started_mid_match`** (R-06) | R L | I-15 |
| FR-33 | **InferenceWorker tiến trình riêng + watchdog; capture mở lại có backoff; `NO_VALID_STATE`** (R-11) | R L | F-19…F-23, B-08 |
| FR-34 | **`window_locator` chỉ đọc** (R-15) | L | S-17, F-25 |
| FR-35 | **Health summary, crash log, payload sample có lọc** (R-12) | S R L | app_logging unit, I-09 |
| FR-36 | **Timeline theo round; `clip_recorder` opt-in cục bộ** (R-13) | S R L | I-14, clip_recorder unit |
| FR-37 | **Carousel và item-select** (`PICK_CAROUSEL`, `PICK_ITEM_CHOICE` – Item Management; ĐỀ XUẤT OQ-15) | S R L | I-13 |
| FR-38 | **Giao diện tiếng Việt**: backend phát `message_key` + `params`, UI render `vi.json` (RV-08) | S R L | E-10 |
| FR-39 | **Live không có `max_matches`**; giới hạn gợi ý tuỳ chọn `live.max_matches_advised` → `SessionRecord.advise_limit` / `ADVISE_LIMIT` (RV-04) | L | I-11, session_manager unit |
| FR-40 | **Overlay Overwolf chính thức + GEP tuỳ chọn** (`overlay.backend: overwolf`, `live.state_source: gep\|hybrid`): cần `policy.overwolf_approval_ref` + xác nhận Riot; vẫn chỉ đọc; SDK nằm ngoài backend Python (quyết định 15/12/2026) | L | V-24, V-25, G-15, S-22, I-16, F-27 |
| FR-41 | **`game_config_tool`**: tiện ích tách riêng do người dùng kích hoạt đặt `WindowMode` trong `game.cfg` — chỉ khi game tắt, sao lưu, xác nhận, log, khôi phục (R-15; quyết định 15/12/2026) | tiện ích | V-26, G-16, S-21, F-26, I-17 |

## 2. Yêu cầu phi chức năng (NFR)

Các chỉ tiêu số là **ĐỀ XUẤT – CHỜ XÁC NHẬN** (OQ-08) và là **mặc định config** trong `quality.*` (CONFIGURATION §3/§6, RV-06) — tài liệu và test tham chiếu tên key, không nhúng hằng số. Giá trị mặc định ghi trong ngoặc để đọc nhanh.

| ID | Yêu cầu | Chỉ tiêu | AC |
|---|---|---|---|
| NFR-01 | Modularity | Mỗi file ≤ 400 dòng; mỗi module một package; phụ thuộc chỉ đi từ tầng cao xuống tầng thấp (MODULE_SPECIFICATION §12) | Test kiến trúc (import-linter hoặc tương đương) pass |
| NFR-02 | Testability | Coverage ≥ `quality.coverage_overall` (80%) toàn bộ, ≥ `quality.coverage_core` (90%) cho `item_management`, `resource_management`, `augment_selection`, `gameplay_scenario`, `session_manager`, `action_controller`, `safety_guard` | CI fail dưới ngưỡng |
| NFR-03 | Determinism | Simulator + decision modules deterministic theo seed | Hai lần chạy cùng seed cho `MatchResult` giống nhau (trừ timestamp) |
| NFR-04 | Hiệu năng | Simulator: xử lý tick p95 ≤ `quality.sim_tick_p95_ms` (50 ms); decision cho một state p95 ≤ `quality.decision_p95_ms` (20 ms); Live: capture→gợi ý p95 ≤ `quality.live_latency_p95_ms` (500 ms) | Benchmark trong TESTING_PLAN §9 |
| NFR-05 | Độ chính xác nhận diện (replay) | Theo `quality.accuracy.*`: stage/round (99%), gold/HP/level (98%), shop champion (95%), augment name (95%), board position (95%), item (90%) — exact match theo trường; tỉ lệ weak ≤ `quality.accuracy.max_weak_rate` | CLI `benchmark` báo đạt/không đạt từng trường |
| NFR-06 | Độ tin cậy | Phiên 20 trận simulator chạy không can thiệp tay; tỷ lệ phiên hoàn tất ≥ `quality.soak_completion_rate` (99%) trên 100 seed | E2E soak test |
| NFR-07 | STOP | Từ lúc nhận STOP tới khi không còn intent thực thi ≤ 500 ms (S), ≤ 1 s (L, ngừng gợi ý) | Test đo thời gian (`safety.stop_latency_budget_ms`) |
| NFR-08 | Observability | Mỗi event truy vết được theo `session_id → match_id → tick → intent_id` | Test truy vết ngược từ báo cáo |
| NFR-09 | Không hardcode | Mọi tham số trong CONFIGURATION nằm trong YAML/Catalog; lint tìm "magic number" trong ba module quyết định (`item_management`, `resource_management`, `augment_selection`) | Review + lint rule |
| NFR-10 | Quyền riêng tư | Ảnh/video ghi hình chỉ lưu cục bộ, xoá theo `privacy.retention_days`, không gửi ra ngoài | SAFETY §8 checklist |
| NFR-11 | Bảo trì | Type-checking nghiêm ngặt (mypy strict / tsc strict), lint, format tự động | CI pass |
| NFR-12 | Nền tảng | Backend chạy Windows/Linux (sim, replay); Live Advisor chạy Windows (nơi chạy client TFT) – OQ-06 | Matrix CI |
| NFR-13 | Mở rộng | Thêm adapter/decision module mới qua registry, không sửa code lõi | Test đăng ký module giả |
| NFR-14 | Tài nguyên (live) | Live Advisor ≤ `quality.live_cpu_core_pct` (15%) một lõi CPU ở hồ sơ scan mặc định (`recognition.scan.*`) để không ảnh hưởng game | Đo thủ công + log |
| NFR-15 | Chính sách & an toàn mặc định | Mặc định `study_only`, mọi cờ realtime tắt; overlay click-through + loại khỏi capture; không telemetry; backend Overwolf/GEP và `game_config_tool` tắt mặc định | S-16, S-18…S-22 |
| NFR-16 | Độ bền vận hành | Worker nhận diện khởi động lại ≤ `quality.worker_restart_seconds` (5 s); capture tự mở lại; không có state hợp lệ quá `no_valid_state_seconds` ⇒ cảnh báo | F-19, F-22, F-23, B-08 |

## 3. Ràng buộc
- C-01: Không có mã input-injection trong package live; không bao giờ cho phép cấu hình bật.
- C-02: Không thêm tính năng ngoài các FR ở trên nếu chưa được xác nhận.
- C-03: Cần kiểm chứng tuân thủ chính sách ứng dụng bên thứ ba của Riot hiện hành trước khi dùng Live Advisor (SAFETY §2); tính năng realtime theo state mặc định **tắt**.
- C-04: Không sao chép mã, model, dữ liệu meta của CoachingTFT hay bên thứ ba (bản quyền – quyết định 15/12/2026); model/dữ liệu tự tạo, nguồn công khai.
- C-05: Live không bao giờ gửi chuột/bàn phím, đọc/ghi bộ nhớ game, hoặc DLL injection/hook **tự viết**. Ngoại lệ có kiểm soát duy nhất: backend overlay/GEP **qua nền tảng Overwolf chính thức** (tuỳ chọn, cần phê duyệt) và tiện ích `game_config_tool` (SAFETY §7).
- C-06: Tự động hoá chỉ trong simulator.

## 4. Tiêu chí nghiệm thu tổng thể

1. **AT-1** – Simulator chạy trọn 20 trận (seed 1..20) qua đủ 9 bước; mỗi trận kết thúc bằng SURRENDERED ở "3-5" hoặc bị loại sớm hơn; báo cáo sinh ra; 0 lỗi FATAL.
2. **AT-2** – STOP khi đang chạy ở mọi state dừng phiên đúng NFR-07 và vẫn sinh báo cáo.
3. **AT-3** – Replay benchmark đạt NFR-05 trên dataset ≥ 500 frame có nhãn (kích thước ĐỀ XUẤT).
4. **AT-4** – Live Advisor hiển thị gợi ý realtime từ video phát lại (profile `riot_approved` giả lập trong test) và, **chỉ khi** chính sách cho phép, từ game thật; ở `personal_local` chỉ quan sát + báo cáo hậu trận; bộ test an toàn (SAFETY §5, TESTING_PLAN §10, S-01…S-22) xanh; không có input nào gửi tới game.
5. **AT-5** – Toàn bộ test unit + integration + e2e xanh, coverage đạt NFR-02.
6. **AT-6** – QA tài liệu: tên module/state/key/model nhất quán (QA_REPORT.md).
7. **AT-7** – Bảng profile × cờ (TESTING §10.1) xanh; mặc định repo = `study_only`; `game_config_tool` và backend Overwolf tắt mặc định và bị từ chối khi thiếu điều kiện (V-24…V-26).
