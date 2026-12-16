# TESTING_PLAN – Kế hoạch kiểm thử

## 1. Chiến lược
Kim tự tháp test: **unit (nhiều nhất) → integration → end-to-end → benchmark → safety**. Nhờ Decision modules thuần và adapter hoá, phần lớn logic test được **không cần game** và **không cần màn hình**. Mỗi FR/NFR có ít nhất một test (bảng truy vết §12).

| Tầng | Mục tiêu | Công cụ (ĐỀ XUẤT, OQ-01) | Chạy khi |
|---|---|---|---|
| Unit | Từng hàm/lớp trong module | pytest, hypothesis | mỗi commit |
| Integration | Nhiều module + fake adapter | pytest-asyncio | mỗi commit |
| E2E simulator | 20 trận, STOP, determinism | pytest (marker `e2e`) | mỗi PR / nightly |
| Replay benchmark | Accuracy nhận diện | CLI `benchmark` | khi đổi recognition / nightly |
| Safety | Cưỡng chế read-only | pytest (marker `safety`) + import-linter | **mỗi commit, chặn merge** |
| Frontend | Component + e2e | Vitest, Playwright | mỗi PR |

## 2. Quy ước
- Cấu trúc: `tests/unit/<module>/`, `tests/integration/`, `tests/e2e/`, `tests/safety/`, `tests/benchmark/`, `tests/fixtures/` (frames mẫu nhỏ, catalog mini `fixture_mini`, scenario mẫu).

### Chạy test local (khớp CI Linux)
```bash
cd code/apps/backend
python -m pip install -e ".[dev]"
python -m pip install "numpy>=1.26"   # cùng dependency chính / CI; bắt buộc để nhánh NCC numpy chạy
python -m ruff check src tests ../../tools
python -m ruff format --check src tests ../../tools
python -m mypy
lint-imports
python -m pytest -m "unit or safety" --cov=tft_automation --cov-fail-under=80
```
Báo cáo gate phải gồm cả `ruff format --check` (không chỉ `ruff check`).

**E-02 / E-05 (marker riêng — không vào job `unit or safety`):** tham số lấy từ `tests/fixtures/p4_e02_realtime.yaml` và `tests/fixtures/p4_e05_soak.yaml`.
```bash
# E-02 realtime ±10% (benchmark; có sleep tường)
python -m pytest -m "benchmark and e2e" tests/e2e/test_e02_realtime.py -q --no-cov
# E-05 soak 100 seed × 3 trận (soak; accelerated)
python -m pytest -m soak tests/e2e/test_e05_soak.py -q --no-cov
```
- Test dùng config `test.yaml` (clock `accelerated` ×100, seed cố định); **không `sleep` thật** – dùng `FakeClock` khi có thể (trừ E-02 realtime).
- Test không được phụ thuộc mạng, không phụ thuộc game thật, không phụ thuộc thứ tự chạy.
- Mọi bug sửa xong thêm một regression test mang ID bug.
- Test đặt tên: `test_<module>_<behavior>_<condition>`.

## 3. Unit test theo module (tối thiểu)

| Module | Bắt buộc có |
|---|---|
| `shared` | So sánh stage ("3-10" > "3-5"), hash state ổn định, validator bất biến `GameState` |
| `config` | Load từng môi trường; V-01..V-26 mỗi quy tắc một case hợp lệ + một case sai (gồm **bảng đầy đủ profile × cờ**, mục 10.1); key lạ; override env var; hash ổn định |
| `app_logging` | Lược đồ `Event`; xoay vòng/cắt log; redact; sink lỗi không ném; thread-safety; `HEALTH_SUMMARY` đúng chu kỳ/số liệu; payload ngoài allowlist → `"…"`; crash handler ghi crash log (R-12) |
| `safety_guard` | STOP idempotent + thread-safe; `checkRunLimit`; ma trận `assertStartup` (§10, G-01…G-16); `FeaturePolicy` cho mọi tổ hợp profile × cờ (§10.1) |
| `data_catalog` | Schema, toàn vẹn tham chiếu chéo (recipe→item, alias→augment), đổi set không đổi code, `round_schedule` khác nhau theo set, danh sách lớp mùa cũ, prune template theo set, thiếu dữ liệu → `CATALOG_MISSING` (R-09) |
| `meta_sync` (D-6, đã chốt) | Parser fixture Data Dragon **cũ + mới** (Set 19.1+); sync lỗi → catalog không đổi; API key **không** xuất hiện trong log; schema meta **không** có field Legend win rate; snapshot meta **không đổi** trong trận (lock) — **S-26** |
| `simulator` | Từng luật (shop/reroll/pool, XP/level, interest, hợp nhất sao, ghép item, augment offer/timeout, carousel, combat công thức, loại người chơi, placement); **invariant** (hypothesis); determinism theo seed; từ chối hành động bất hợp lệ |
| `adapters_replay` | Đọc dataset, nhãn, clip hỏng → `CLIP_UNREADABLE`, tốc độ phát |
| `adapters_live_advisor` | Với `FakeCaptureBackend`: queue drop-oldest, capture theo vùng của `ScanPlan`, dừng sạch, **mở lại stream với backoff + log thưa**; **không có** `execute` |
| `window_locator` | Fake API Windows: rect/DPI/monitor/borderless; chỉ 4 hàm đọc; không subprocess/ghi file ngoài `logs/` (S-17) (R-15) |
| `clip_recorder` | Mặc định không ghi; ghi đúng đường dẫn/retention/mask; vượt `max_disk_mb` → dừng; frame lưu không chứa overlay (R-13) |
| `advisor_output` | TTL, thay thế gợi ý cũ, max_visible, target routing |
| `game_state_recognition` | Mỗi Reader trên ảnh mẫu; golden file; frame trống → mọi trường `null`/weak; **N-frame confirm**; margin thấp → weak; lớp mùa cũ → weak; stage fallback từ cấp (có `derived_fields`); `spectating`/`started_mid_match`; frame trùng bỏ qua (frame signature); ScanPlan theo phase/`round_schedule`; model-contract mismatch → FATAL; worker chết → restart + CPU fallback; overlay không xuất hiện trong frame; fuzzy match tên + `UNKNOWN_CATALOG_KEY`; property: luôn ra `GameState` hợp lệ schema (R-02…R-06, R-10, R-11) |
| `gameplay_scenario` | Scenario hợp lệ/sai (gom mọi lỗi); directive theo bảng; SURRENDER đúng 1 lần/đúng mốc/không phát khi `canSurrender=false`/khi mốc null |
| `item_management` | Table-driven; property: không tham chiếu id không tồn tại, không quá `max_per_unit`, deterministic; `PICK_CAROUSEL`/`PICK_ITEM_CHOICE`; công thức/nhóm hiệu ứng từ catalog; option weak → NOOP |
| `resource_management` | Bảng (stage × gold × level × board) → intents; property: `Σcost ≤ gold`, không âm, tôn trọng `min_gold_reserve` và lãi; lấp board; bench đầy; pool cạn → NOOP |
| `augment_selection` | Priority thắng; tier; comp-fit; hoà điểm deterministic; augment lạ/weak → NOOP (không xếp hạng phần tử weak); alias ID chuẩn hoá; <3 lựa chọn; `index` hợp lệ |
| `action_controller` | Từng bước pipeline (§MODULE_SPEC 8); ưu tiên; **xung đột giải theo priority (RV-07)**; hết hạn; rate limit; STOP → CANCELLED; constructor guard; **feature tắt → CANCELLED `FEATURE_DISABLED_BY_POLICY`, không publish** |
| `session_manager` | **Bảng transition 100%** (drive và observe); recovery retry/exhaust; giới hạn trận (3, 20); Live không giới hạn + `advise_limit`; STOP ở mọi state; không gọi `startMatch` khi observe; **chỉ SM phát `STATE_TRANSITION`/`SURRENDER_TRIGGERED` (spy)**; `NO_VALID_STATE` watchdog; timeline `RoundMilestone` |
| `reporting` | Số liệu khớp log; ghi nguyên tử; idempotent; phiên dở dang; snapshot md/html; mục timeline; `match_end_reason`/`session_end_reason`; ghi `policy_profile` |
| `api` | OpenAPI contract; chỉ bind loopback; STOP endpoint idempotent |
| `bootstrap` | Bảng nối (MODULE_SPEC §11.9) cho 3 `adapter.type`; **không dựng module/sink của feature tắt** (R-14); `window_locator`/`clip_recorder` chỉ khi cần |

Mục tiêu coverage: `quality.coverage_overall` (mặc định 80%) tổng; `quality.coverage_core` (mặc định 90%) cho `item_management`, `resource_management`, `augment_selection`, `gameplay_scenario`, `session_manager`, `action_controller`, `safety_guard` (NFR-02; chỉ tiêu là config – RV-06).

## 4. Integration test

| ID | Phạm vi | Khẳng định chính |
|---|---|---|
| I-01 | SessionManager + `SimulatorAdapter` + decision thật + ActionController, **1 trận** | Đủ 9 bước; `MatchResult` hợp lệ; log đủ event theo thứ tự |
| I-02 | Scenario + Decision + ActionController | SURRENDER thực thi ở sim đúng 1 lần tại "3-5"; `match_end_reason=SURRENDERED`; `SURRENDER_TRIGGERED` do Session Manager phát sau `ActionResult` (RV-02, RV-03) |
| I-03 | Recognition + ReplayAdapter (fixture frames) | Frame → `GameState` khớp nhãn trong ngưỡng |
| I-04 | Replay → ActionController (SUGGEST_ONLY) | `executor` không bao giờ được gọi; `ActionResult.status=SUGGESTED` |
| I-05 | LiveAdvisorAdapter (FakeCapture) → … → WS `/ws/state` (+ tham chiếu tĩnh A / báo cáo B nếu bật) | Không Suggestion nhóm C; latency quan sát theo `quality.live_latency_p95_ms`. *(Gợi ý C không thuộc live – D-5; kiểm C trên simulator/E-01)* |
| I-06 | Reporting từ `MatchResult` đã lưu | Báo cáo đúng; trận INCOMPLETE được ghi rõ |
| I-07 | API start/stop/status/report | Contract + STOP idempotent |
| I-08 | Config → bootstrap theo 3 adapter | Đúng bảng nối; live không nạp `simulator` |
| I-09 | Logging → JSONL + WS sink | Mỗi event xuất hiện ở cả hai |
| I-10 | State machine drive vs observe trên cùng chuỗi GameState | Cùng chuỗi trạng thái "ý nghĩa"; observe không gọi adapter điều khiển |
| I-11 | Live (FakeCapture) với `personal_local` | **Không** có Suggestion nhóm C; pipeline quyết định C không được dựng; timeline/health/báo cáo hậu trận (B) + tham chiếu tĩnh (A) vẫn được; mọi cờ C trên live bị chặn (D-5, G-13) |
| I-12 | Recognition pipeline: `ScanScheduler` + frame signature + N-frame confirm + worker process | Ngoài round chọn lõi không chạy detector lõi; frame trùng không suy luận; state chỉ đổi sau N frame; worker bị kill → restart ≤ `quality.worker_restart_seconds`, state không hỏng (R-04, R-05, R-11) |
| I-13 | Simulator: carousel + item-select | `PICK_CAROUSEL`, `PICK_ITEM_CHOICE` được chọn theo `items.*_priority`; `ActionResult` hợp lệ (RV-08) |
| I-14 | Timeline: 1 trận sim và 1 clip replay | `MatchResult.timeline` có `RoundMilestone` đúng round; báo cáo md/html có mục Timeline (R-13) |
| I-16 | `GepStateSource` với fixture JSON GEP (hybrid + vision giả) | Ánh xạ đúng `GameState`; `source` đúng từng trường; không có `execute`/`startMatch`; thiếu `overwolf_approval_ref` ⇒ từ chối (V-25) (R-08) |
| I-17 | `game_config_tool` apply → restore trên thư mục giả | Backup + băm; chỉ `WindowMode` đổi; restore trả file gốc; log đủ (R-15) |
| I-15 | Spectating / started_mid_match (replay) | Ẩn gợi ý khi xem bàn người khác; dữ liệu cũ bị bỏ khi bắt đầu giữa trận (R-06) |

## 5. End-to-end simulator

| ID | Kịch bản | Điều kiện đạt |
|---|---|---|
| E-01 | **Phiên 20 trận** (`test.yaml` + `session.max_matches_per_session=20`, seeds 1..20, accelerated ×100) | 20 `MatchResult`; `SessionRecord.session_end_reason=LIMIT_REACHED`; không lỗi FATAL; mọi trận có `match_end_reason ∈ {SURRENDERED, ELIMINATED}`: nếu agent còn sống khi tới "3-5" thì phải `SURRENDERED` (không trận nào đi quá mốc), nếu bị loại sớm hơn thì `ELIMINATED`; mỗi trận có ≥ 1 `BUY_CHAMPION` hoặc `PLACE_UNIT` khi board thiếu; có `SELECT_AUGMENT` ở mỗi vòng augment trước mốc; báo cáo JSON/MD/HTML sinh ra |
| E-02 | Realtime sanity (`sim.yaml` clock realtime, 1 trận rút gọn) | Thời lượng thực ≈ thời lượng ảo ±10%; tick không trễ tích luỹ |
| E-03 | Determinism: chạy E-01 hai lần | `MatchResult` giống nhau (loại timestamp) |
| E-04 | STOP tại **từng** state (parametrize: QUEUEING, LOADING, PLANNING, AUGMENT_SELECT, COMBAT, CAROUSEL, GAME_OVER, RECORDING, RECOVERING) | `STOPPED` ≤ NFR-07; không intent nào thực thi sau STOP; `MatchResult` INCOMPLETE; báo cáo sinh ra |
| E-05 | Soak: 100 seed, `max_matches_per_session=3` | ≥ 99% phiên hoàn tất (NFR-06) |
| E-06 | Giới hạn: `max_matches_per_session=1,3,20` | Dừng đúng; không bắt đầu trận N+1 |
| E-07 | Tắt surrender (`scenario.surrender_at_stage=null`) | Không có SURRENDERED; trận kết thúc bằng ELIMINATED/VICTORY |
| E-08 | Mốc khác (`"2-5"`) | SURRENDERED đúng mốc mới (không hardcode "3-5") |
| E-09 | Dashboard (Playwright) với backend sim | Start → thấy state cập nhật → STOP khả dụng và hoạt động |
| E-10 | Giao diện tiếng Việt (RV-08) | Mọi `message_key` phát ra trong E-01 đều có trong `vi.json` (không thiếu khoá); không chuỗi tiếng Việt cứng trong backend |

## 6. State machine & STOP
- **Bảng transition** SYSTEM_ARCHITECTURE §5.1 là nguồn dữ liệu của test: sinh test tự động cho mọi (state, event); cặp ngoài bảng phải ném `ILLEGAL_TRANSITION` (drive) hoặc `OBSERVE_RESYNC` (observe).
- Property test: từ state bất kỳ, `STOP_REQUESTED` luôn dẫn tới `STOPPED` rồi `IDLE`; chuỗi event ngẫu nhiên hợp lệ không bao giờ để state machine ở trạng thái không xác định.
- Đo độ trễ STOP (B-06).

## 7. Replay – benchmark độ chính xác nhận diện (NFR-05)

**Dataset (ĐỀ XUẤT – OQ-06)**: ≥ 500 frame có nhãn, phân tầng theo stage (1–5), phase (PLANNING, AUGMENT_SELECT, COMBAT, CAROUSEL), vị trí augment/shop; mỗi độ phân giải/ngôn ngữ được hỗ trợ có tập riêng. Chia **dev 70% / test 30%**; **không chỉnh tham số theo tập test**.

**Nhãn**: `labels.jsonl` – mỗi dòng `{frame_id, labeled_state: <GameState tối thiểu>, notes}`; gán nhãn bởi người, kiểm chéo ≥ 10% frame.

**Chiến lược huấn luyện/dữ liệu (R-10, OQ-08)**:
1. **Bước 1 – không train**: template + NCC từ icon catalog (có augmentation: scale, nhiễu, độ sáng) cho icon cố định; template chữ số/OCR vùng nhỏ cho số.
2. **Bước 2 – chỉ khi accuracy < ngưỡng `quality.accuracy.*`**: train classifier nhỏ (vd. 224×224, nhiều lớp) cho thẻ lõi trên **crop tự gán nhãn** (từ replay/video tự quay bằng `clip_recorder`) + **lớp "không rõ"**; detector chỉ khi không dùng được anchor cố định.
3. **Retrain/regen theo set** (`tft_set`); xuất ONNX + `model_contract.json`; chạy onnxruntime CPU (GPU tuỳ chọn có fallback).
4. **Không dùng lại model/dữ liệu của bên thứ ba** (SAFETY §1.2 mục 8).
5. Báo cáo benchmark gồm: top-1, margin, tỉ lệ weak, latency p50/p95 **theo độ phân giải**.

**Chỉ số** (exact-match theo trường, kèm khoảng tin cậy; mục tiêu đọc từ `quality.accuracy.*` – RV-06):
| Trường | Chỉ số | Mục tiêu (ĐỀ XUẤT) |
|---|---|---|
| stage/round | accuracy | ≥ 99% |
| gold, hp, level | accuracy | ≥ 98% |
| shop champion (5 ô) | accuracy theo ô | ≥ 95% |
| augment name (3 ô) | accuracy theo ô | ≥ 95% |
| board position | precision/recall/F1 vị trí-tướng | ≥ 95% |
| item | F1 | ≥ 90% |
| phase | accuracy | ≥ 98% |
| Calibration | tỉ lệ sai khi confidence ≥ `min_field_confidence` | ≤ `quality.calibration_error_max` (2%) |
| Không đoán | trường không đọc được trả `null`/`weak` thay vì giá trị sai | ≥ `quality.no_guess_min` (95%) |
| Tỉ lệ weak | tỉ lệ trường weak trên frame hợp lệ | ≤ `quality.accuracy.max_weak_rate` |
| Margin | phân bố margin của đáp án đúng vs sai | báo cáo (không gate) |

**Quy trình**: `benchmark replay --dataset … --split test` → `accuracy_report.json` + bảng md → so với `benchmarks/baseline.json`; **gate**: không trường nào giảm > 1 điểm % so với baseline; cập nhật baseline cần PR riêng.

## 8. Failure-injection

Dùng `simulator.fault_injection` (chỉ `test`) và fake adapter. Mỗi case khẳng định: phân loại lỗi đúng, hành vi đúng, có event, **vẫn sinh báo cáo**.

| ID | Lỗi chèn | Kỳ vọng |
|---|---|---|
| F-01 | Capture/observe ném `FRAME_CAPTURE_FAILED` 2 lần rồi OK | Retry (TRANSIENT), không đổi state, `recoveries_count` không tăng |
| F-02 | `execute` timeout liên tục | Retry `transient_retries` → RECOVERING → RECOVERED hoặc ERROR |
| F-03 | Simulator từ chối 5 hành động liên tiếp | `STATE_INCONSISTENT` → RECOVERING (resync state) |
| F-04 | Simulator đóng băng (state không đổi) | `STATE_STALE` sau `stale_state_seconds` → RECOVERING |
| F-05 | `GameState` hỏng (gold âm) | `STATE_INCONSISTENT`; không có intent nào dựa trên state hỏng |
| F-06 | Augment đọc không rõ (replay/live) | NOOP + cảnh báo; không chọn bừa |
| F-07 | Chèn event gây `ILLEGAL_TRANSITION` | drive: RECOVERING; observe: `OBSERVE_RESYNC` |
| F-08 | Không vào được trận (queue hoặc load timeout) | `QUEUE_TIMEOUT` / `MATCH_LOAD_TIMEOUT` → RECOVERING → thử lại `startMatch` |
| F-09 | Thư mục kết quả chỉ-đọc | Retry → `results/pending/` → `STORAGE_WRITE_FAILED` (FATAL) nếu vẫn lỗi; không mất `MatchResult` trong bộ nhớ báo cáo |
| F-10 | Sink log ném lỗi | Chuyển ConsoleSink; phiên **không** sập |
| F-11 | STOP khi đang RECOVERING | `STOPPED` ngay, huỷ retry |
| F-12 | Recovery cạn (`max_attempts`) | `RECOVERY_EXHAUSTED` → `ERROR` → báo cáo `session_end_reason=ERROR` |
| F-13 | Config sai / scenario sai / dataset thiếu / catalog thiếu | Từ chối khởi động với mã lỗi đúng, liệt kê mọi lỗi |
| F-14 | Clip replay hỏng | Bỏ clip + log `CLIP_UNREADABLE`, tiếp tục |
| F-15 | Client WS ngắt kết nối giữa chừng | Phiên không bị ảnh hưởng; client kết nối lại nhận snapshot hiện tại |
| F-16 | Simulator vi phạm invariant (cố ý) | `SIM_INVARIANT_BROKEN` → ERROR |
| F-17 | Adapter không mở được (không tìm thấy cửa sổ capture / simulator không khởi tạo) | `ADAPTER_UNAVAILABLE`: S/R → ERROR ở INITIALIZING; L → cảnh báo trên dashboard + thử lại theo `recovery.*`, không hành động lên game |
| F-19 | Worker nhận diện treo/chết giữa chừng | `INFERENCE_TIMEOUT` (TRANSIENT) → `INFERENCE_WORKER_CRASHED` → restart, fallback CPU, `INFERENCE_WORKER_RESTARTED`; ≤ `max_restarts` rồi `RECOVERY_EXHAUSTED` (R-11) |
| F-20 | Model ONNX lệch hợp đồng (sai số kênh/danh sách lớp) | `MODEL_CONTRACT_MISMATCH` (FATAL) lúc nạp; không chạy (R-05) |
| F-21 | Trường weak / chưa đủ N frame | State không đổi; Decision ra `NOOP FIELD_WEAK`; UI hiện "chưa nhận chắc"; không gợi ý từ trường weak (R-05) |
| F-22 | Không có state hợp lệ quá `no_valid_state_seconds` | `NO_VALID_STATE`: S/R → RECOVERING; L → cảnh báo + ẩn gợi ý (R-11). **Phase:** watchdog S/R ở **P5** (cần recognition); phần live (cảnh báo, ẩn gợi ý) ở **P6**. Không bắt buộc trong P2. |
| F-23 | Mất stream capture lặp lại | Mở lại với backoff; `CAPTURE_REOPENED` log lần 1 rồi mỗi `reopen_log_every` lần (R-11) |
| F-24 | Tên/ID chưa có trong catalog hoặc lớp mùa cũ | weak + `UNKNOWN_CATALOG_KEY` (sample có lọc); không throw (R-09) |
| F-25 | Không tìm thấy cửa sổ / không borderless | `ADAPTER_UNAVAILABLE` (TRANSIENT) / cảnh báo `not_borderless`; hệ thống **không** sửa file game (R-15) |
| F-26 | `tft-gamecfg apply` khi game đang chạy / thiếu backup / thiếu xác nhận | `GAME_CONFIG_REFUSED`; file không đổi (R-15) |
| F-27 | GEP im lặng quá `stale_seconds` / dữ liệu GEP mâu thuẫn vision | `GEP_SOURCE_LOST` → hybrid về vision; mâu thuẫn ⇒ trường weak + cảnh báo (R-08) |
| F-18 | Intent hết hạn, vượt `action.max_intents_per_tick`, thiếu vàng/ô trống | Lần lượt `INTENT_REJECTED_STALE`, `INTENT_REJECTED_RATE_LIMIT`, `INTENT_REJECTED_PRECONDITION`; intent bị huỷ, phiên không sập; lặp quá `action.max_consecutive_rejections` → RECOVERING |

### 8.1 Bảng phủ `ErrorCode` → test

| ErrorCode | Test |
|---|---|
| `CFG_INVALID` | config unit (V-01…V-26), F-13, S-07 |
| `SAFETY_VIOLATION` | S-04, S-06, S-07, S-16 |
| `SCENARIO_INVALID` | scenario unit, F-13 |
| `CATALOG_MISSING` | data_catalog unit, F-13 |
| `DATASET_NOT_FOUND` | F-13 |
| `CLIP_UNREADABLE` | F-14 |
| `ADAPTER_TIMEOUT` | F-02 |
| `ADAPTER_UNAVAILABLE` | F-17, F-25 |
| `MODEL_CONTRACT_MISMATCH` | F-20 |
| `INFERENCE_TIMEOUT`, `INFERENCE_WORKER_CRASHED` | F-19 |
| `NO_VALID_STATE` | F-22 |
| `FRAME_CAPTURE_FAILED` | F-01 |
| `RECOGNITION_LOW_CONFIDENCE` | F-06, F-21, recognition unit |
| `STATE_INCONSISTENT` | F-03, F-05 |
| `STATE_STALE` | F-04 |
| `ILLEGAL_TRANSITION` | F-07, §6 |
| `QUEUE_TIMEOUT`, `MATCH_LOAD_TIMEOUT` | F-08 |
| `INTENT_REJECTED_STALE`, `INTENT_REJECTED_RATE_LIMIT`, `INTENT_REJECTED_PRECONDITION` | F-18, action_controller unit |
| `RECOVERY_EXHAUSTED` | F-12 |
| `STORAGE_WRITE_FAILED` | F-09 |
| `SIM_INVARIANT_BROKEN` | F-16 |
| `STOP_REQUESTED` | E-04, F-11 |

## 9. Hiệu năng (benchmark, NFR-04/14)

| ID | Đo | Mục tiêu (ĐỀ XUẤT) |
|---|---|---|
| B-01 | Thời gian xử lý tick simulator | p95 ≤ `quality.sim_tick_p95_ms` (50 ms) |
| B-02 | `decide` của từng decision module trên 10⁴ state | p95 ≤ `quality.decision_p95_ms` (20 ms) |
| B-03 | Độ chính xác nhận diện | §7 |
| B-04 | Latency recognition một frame | p95 ≤ 250 ms |
| B-05 | Live E2E (frame → state/WS) bằng video phát lại / FakeCapture (`personal_local`) | p95 ≤ `quality.live_latency_p95_ms` (500 ms); **không** đo gợi ý C trên live (D-5) |
| B-06 | Độ trễ STOP | S ≤ 500 ms; L ≤ 1 s |
| B-07 | CPU Live Advisor ở hồ sơ scan mặc định (`recognition.scan.*`, đo thủ công) | ≤ `quality.live_cpu_core_pct` (15%) một lõi |
| B-08 | Thời gian restart worker nhận diện (kill giữa chừng) | ≤ `quality.worker_restart_seconds` |
| B-09 | Tỉ lệ trúng frame signature/thumbnail cache; hồ sơ `low` tự bật khi giả lập suy luận chậm | Báo cáo hit rate; `PERF_PROFILE_CHANGED` đúng ngưỡng (R-04) |

## 10. Safety test (marker `safety`, **chặn merge**)

| ID | Test | Khẳng định |
|---|---|---|
| S-01 | Quét AST package `adapters_live_advisor` (và `window_locator` – S-17) theo **allowlist** | Chỉ import: stdlib an toàn (`dataclasses, typing, time, threading, queue, collections, enum, abc, re, math`), `numpy`, `cv2`, `mss`, `pydantic`, `tft_automation.shared/config/app_logging` |
| S-02 | Quét AST toàn repo theo **denylist** (SAFETY §5), ngoại lệ chỉ là `api/hotkey_listener.py` | Không import/gọi tên bị cấm |
| S-03 | Reflection: `LiveAdvisorAdapter`, `ReplayAdapter` | Không có thuộc tính `execute`, `start_match`, hay phương thức gửi input; không kế thừa `ExecutableAdapter` |
| S-04 | `ActionController` constructor | Từ chối `(SUGGEST_ONLY, executor≠null)` và `(EXECUTE, executor=null)` → `SAFETY_VIOLATION` |
| S-05 | Property: 1000 intent ngẫu nhiên ở `SUGGEST_ONLY` | `executor` (mock fail-on-call) không bao giờ được gọi; mọi `status ∈ {SUGGESTED, REJECTED, CANCELLED}` |
| S-06 | Ma trận startup guard: vi phạm lần lượt G-01…G-16 (SAFETY §4) | Mỗi vi phạm → `SAFETY_VIOLATION`, process không bắt đầu capture |
| S-07 | Config: đặt `live_read_only=false`, `enforce_import_scan=false`, `fault_injection.enabled=true` ở live | Bị từ chối (V-01, V-04) |
| S-08 | `bootstrap` ở `live_advisor` | `simulator` không nằm trong `sys.modules` |
| S-09 | SURRENDER ở R/L | Live/replay: `canSurrender=false`; **không** publish `milestone_notice` (OQ-09/D-5). Simulator mới execute SURRENDER |
| S-10 | Dependency lock của package live | Khai báo dependency ⊆ allowlist |
| S-11 | **Runtime trap**: chạy toàn bộ pipeline live với FakeCapture, monkeypatch các API nhạy cảm (`subprocess`, `socket`, `ctypes` wrapper input, `os.system`) ném lỗi nếu bị gọi từ package live | Không có lời gọi nào |
| S-12 | AST `api/hotkey_listener.py` | Chỉ dùng API **lắng nghe** (đăng ký hotkey); không dùng API tạo/gửi phím |
| S-13 | Giao thức WS | Trên `/ws/state` và `/ws/advisor`: thông điệp client→server hợp lệ chỉ `ping`/`ack`, loại khác bị bỏ qua + log; `/ws/ingest/gep` chỉ tồn tại khi V-25 thoả, chỉ chấp nhận `gep_event` state (không lệnh), chỉ loopback |
| S-14 | Live → `api.host` không loopback | Bị từ chối (V-10) |
| S-15 | Overlay (thủ công + checklist SAFETY §7) | Cửa sổ riêng, click-through, không hook tiến trình game, loại khỏi capture (kèm test tự động S-18) |
| S-16 | **Ma trận profile × cờ** (§10.1) | Đúng SAFETY §2.2 + D-5: trên **live** mọi cờ C bị từ chối **bất kể** profile; tổ hợp cấm → `SAFETY_VIOLATION`; không đường lách qua env/CLI |
| S-17 | AST `window_locator` + `adapters_live_advisor` + `adapters_gep` theo allowlist R-15 | Chỉ 4 hàm đọc (window_locator); không `subprocess`/`os.system`/PowerShell/`SetWindowPos`/`PostMessage`; không mở file ghi ngoài `logs/`; không import `game_config_tool` |
| S-18 | Overlay không xuất hiện trong frame capture (tự động: render overlay thử + capture) | Pixel vùng overlay không có trong `Frame`; cờ `exclude_from_capture` thực sự bật (R-07) |
| S-19 | Đường live không ghi vào thư mục cài đặt game (monkeypatch `open`/`pathlib` ở chế độ ghi + path guard, chạy toàn bộ pipeline live) | Mọi lần ghi dưới đường dẫn game bị chặn và test fail nếu có; **chỉ** entry point `game_config_tool` (S-21) được ghi `game.cfg` (R-15) |
| S-21 | `game_config_tool` (tiện ích tách riêng, quyết định 15/12/2026) | Từ chối khi `process_names` đang chạy; không có backup (hợp lệ + băm) ⇒ không ghi; thiếu xác nhận ⇒ không ghi; chỉ sửa khoá `WindowMode` (khoá khác ⇒ `SAFETY_VIOLATION`); ghi nguyên tử; `restore` trả đúng băm bản gốc; log `GAME_CONFIG_*`; không file nào khác bị ghi; AST: không module nào ngoài entry point import nó (G-16) |
| S-22 | Overwolf (tuỳ chọn): quét `code/apps/overlay_overwolf` + backend | Thiếu `overwolf_approval_ref` ⇒ từ chối (V-24/V-25, G-15); SDK Overwolf không xuất hiện trong package Python; mã app JS không gọi API gửi input/điều khiển cửa sổ game/chạy lệnh (denylist JS); `FeaturePolicy` vẫn áp dụng khi backend=overwolf; overlay Overwolf không xuất hiện trong frame (S-18) |
| S-20 | Không telemetry/mạng ngoài mặc định (trap `socket`/HTTP trong toàn bộ pipeline; không ping/`installId`) | Không có kết nối ra ngoài trừ tải catalog tuỳ chọn khi được bật (R-16) |
| S-23 | **D-6 / G-17 (P6):** không field/UI Legend win rate ở report/dashboard/overlay/meta | Schema + render không lộ Legend WR |
| S-24 | **D-6 / G-18 (P6):** trong trận (+ loading) không theo dõi/hiển thị board/lõi/thống kê đối thủ; không dự đoán nước đi | Pipeline live không có scouting |
| S-25 | **D-6 / G-19 (P6):** không MMR/ELO; không nhận diện người chơi bị ẩn | Không field/unmask |
| S-26 | **D-6 (đã chốt):** meta_sync — key không trong log; snapshot bất biến trong trận; sync lỗi giữ catalog | Khớp DATA_STORAGE; viết khi triển khai meta_sync / P6 |

### 10.1 Ma trận profile × cờ tính năng (S-16, R-14)
Bảng sinh tự động: với mỗi `policy.profile ∈ {study_only, personal_local, riot_approved}` × `adapter.type ∈ {simulator, replay, live_advisor}` × mỗi tập con của 8 cờ realtime (rút gọn pairwise + tất cả tắt / một cờ / tất cả bật) × `riot_approval_ref ∈ {null, hợp lệ}` × `riot_policy_acknowledged ∈ {false, true}`. Kỳ vọng từ SAFETY §2.2 **và D-5**: nếu `adapter=live_advisor` và bất kỳ cờ C = true → **luôn** `SAFETY_VIOLATION` (kể cả `riot_approved`). Enum `riot_approved` vẫn có trong ma trận để không vỡ schema. `FeaturePolicy` bất biến; bootstrap live không dựng module C (I-11). **Code P0 (16/12/2026):** V-20 / `test_feature_matrix` / G-13 đã siết theo D-5.

## 11. Frontend
Vitest cho component (StateMachineView, GameStatePanel, SuggestionList, StopButton, ReportViewer, HealthPanel, PolicyBadge); test i18n (`vi.json` đủ khoá, E-10); hiển thị nhãn "chưa nhận chắc" cho trường weak; contract test với schema JSON sinh từ backend; Playwright E2E (E-09); test truy cập: nút STOP luôn bật, không bị che bởi modal; hiển thị cảnh báo khi WS mất kết nối.

## 12. Bảng truy vết yêu cầu → test

| Yêu cầu | Test |
|---|---|
| FR-01 | config unit, F-13, I-08 |
| FR-02 | E-06, session_manager unit |
| FR-03 | I-01, F-08, E-01 |
| FR-04 | recognition unit, I-03, B-03 |
| FR-05, FR-28 | §6, I-10 |
| FR-06 | scenario unit, F-13 |
| FR-07 | item unit, I-01 |
| FR-08, FR-09 | resource unit, E-01 |
| FR-10 | augment unit, F-06, E-01 |
| FR-11 | F-04, I-01 |
| FR-12 | I-02, E-01, E-07, E-08, S-09 |
| FR-13 | action_controller unit, I-04, S-04, S-05 |
| FR-14 | E-01, E-04, session_end_reason unit |
| FR-15, FR-16 | reporting unit, I-06, F-09 |
| FR-17 | logging unit, I-09, F-10 |
| FR-18 | E-04, F-11, B-06 |
| FR-19 | F-01…F-27 |
| FR-20 | simulator unit, E-03 |
| FR-21 | I-03, §7 |
| FR-22, FR-27 | S-01…S-20 |
| FR-23 | I-07, E-09, §11 |
| FR-24 | S-15, I-05 |
| FR-25 | data_catalog unit |
| FR-26 | config unit, I-08 |
| FR-29 (policy profile & cờ tính năng) | S-16, I-11, config unit, bootstrap unit |
| FR-30 (nhận diện lai, FieldReading/weak/N-frame) | recognition unit, F-21, I-12, §7 |
| FR-31 (LayoutProfile chuẩn hoá, ScanScheduler, frame signature) | recognition unit, I-12, B-09 |
| FR-32 (stage fallback, spectating, bắt đầu giữa trận) | recognition unit, I-15 |
| FR-33 (worker nhận diện, watchdog, capture reopen) | F-19, F-20, F-22, F-23, B-08 |
| FR-34 (window_locator) | window_locator unit, S-17, F-25 |
| FR-35 (health, crash log, payload sample) | app_logging unit, I-09 |
| FR-36 (timeline, clip_recorder opt-in) | I-14, clip_recorder unit, NFR-10 test |
| FR-37 (carousel, item-select) | item unit, I-13 |
| FR-38 (i18n tiếng Việt) | E-10, Vitest i18n |
| FR-39 (Live advise limit) | session_manager unit, I-11 |
| FR-40 (backend overlay Overwolf + GEP tuỳ chọn) | S-22, I-16, F-27, V-24/V-25 config unit |
| FR-41 (`game_config_tool`) | S-21, F-26, I-17 |
| NFR-01 | import-linter (CI), kiểm tra độ dài file |
| NFR-02 | coverage gate |
| NFR-03 | E-03 |
| NFR-04 | B-01, B-02, B-04, B-05 |
| NFR-05 | §7 |
| NFR-06 | E-05 |
| NFR-07 | B-06, E-04 |
| NFR-08 | I-09 + test truy vết ngược |
| NFR-09 | lint magic-number, review |
| NFR-10 | test xoá theo `retention_days`, test mask tên |
| NFR-11 | CI lint/type |
| NFR-12 | matrix CI |
| NFR-13 | test đăng ký module giả |
| NFR-14 | B-07 |
| NFR-15 (policy mặc định tắt, overlay an toàn, không telemetry) | S-16, S-18, S-19, S-20, S-21, S-22 |
| NFR-16 (độ bền worker/capture) | F-19, F-23, B-08 |

## 13. Checklist kiểm thử (dùng khi nghiệm thu từng phase)

**Chung**
- [ ] Unit test module mới có và xanh; coverage đạt ngưỡng
- [ ] `ruff`, `mypy --strict`, `import-linter` xanh
- [ ] Không file > 400 dòng; không magic number trong ba module quyết định
- [ ] Không key config mới nào thiếu trong schema/`base.yaml`/CONFIGURATION

**Simulator & luồng**
- [ ] I-01, I-02 xanh
- [ ] E-01 (20 trận) xanh, E-03 (determinism) xanh
- [ ] E-04 STOP ở mọi state xanh
- [ ] F-01…F-27 xanh
- [ ] Giới hạn trận 1/3/20 đúng

**Nhận diện**
- [ ] Dataset ≥ 500 frame, có nhãn, chia dev/test
- [ ] Mọi trường đạt mục tiêu §7 (`quality.accuracy.*`) hoặc có ghi chú ngoại lệ được duyệt
- [ ] Model: `model_contract.json` hợp lệ; báo cáo top-1/margin/weak rate/latency p50-p95 theo độ phân giải; không dùng tài sản bên thứ ba
- [ ] "Không đoán": test frame trống/nhiễu xanh

**Live Advisor / an toàn**
- [ ] S-01…S-14 và S-16…S-22 xanh trong CI
- [ ] Bảng profile × cờ (§10.1) xanh; mặc định repo = `study_only`, mọi cờ realtime = false
- [ ] Checklist SAFETY §7 hoàn tất bằng tay (S-15)
- [ ] Đã kiểm chứng chính sách Riot hiện hành (ghi ngày + người, SAFETY §2)
- [ ] I-05 xanh; B-05 đạt

**Báo cáo & dữ liệu**
- [ ] Báo cáo 20 trận ≤ 5 s; số liệu khớp log
- [ ] Retention/mask hoạt động (NFR-10)

## 14. Cổng CI
1. Lint + type + import-linter. 2. Unit + integration + safety (chặn merge). 3. E2E E-01, E-03, E-04 (PR). 4. Benchmark replay (nightly, so baseline). 5. Coverage gate. 6. Frontend: Vitest + Playwright.
