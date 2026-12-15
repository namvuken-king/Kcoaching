# ROADMAP – Lộ trình triển khai

Thứ tự phase **theo phụ thuộc** (khớp thứ tự topo ở MODULE_SPECIFICATION §12). Kích thước ước lượng là **tương đối** (S ≈ vài giờ–1 ngày, M ≈ 2–4 ngày, L ≈ 1 tuần+) và là **ĐỀ XUẤT – CHỜ XÁC NHẬN**; không có mốc ngày vì chưa biết quỹ thời gian (OQ-08).

```mermaid
flowchart LR
  P0[P0 Skeleton: shared, config, logging, safety, policy_profile + FeaturePolicy] --> P1[P1 Data catalog giàu + Simulator]
  P1 --> P2[P2 Session Manager + state machine + API tối thiểu]
  P2 --> P3[P3 Scenario + Decision modules]
  P3 --> P4[P4 Action Controller + tự động hoá 20 trận trên simulator + dashboard i18n vi]
  P4 --> P5[P5 Replay + Recognition lai + clip_recorder + training]
  P5 --> P6[P6 Live Advisor + Overlay - cổng OQ-11 là blocker]
  P6 --> P7[P7 Reporting đầy đủ + hardening]
```

P5 phụ thuộc P4 ở chỗ dùng chung state machine (observe), Decision và ActionController (SUGGEST_ONLY); phần recognition thuần có thể bắt đầu song song sau P2 nếu có người làm (không bắt buộc).

## Bảng tổng quan

| Phase | Tên | Module chính | Milestone | Size |
|---|---|---|---|---|
| P0 | Skeleton, config, logging, safety nền, **policy_profile + FeaturePolicy** | `shared`, `config`, `app_logging`, `safety_guard` (lõi + FeaturePolicy), CI | M0 – Repo xanh, import-linter + safety scaffold + bảng profile×cờ chạy (backend, `fixture_mini`) | M |
| P1 | Data Catalog giàu (R-09) + Simulator | `data_catalog` (recipes, alias, round_schedule, lớp mùa cũ), `simulator` (carousel/item-select) | M1 – Simulator chạy 1 trận bằng script (hành động tay) | L |
| P2 | State machine + Session | `session_manager`, `reporting` (Repository), `api` (tối thiểu) | M2 – Phiên N trận với "quyết định rỗng", STOP chạy | M |
| P3 | Scenario + Decision | `gameplay_scenario`, `item_management`, `resource_management`, `augment_selection` | M3 – Decision đạt coverage; bảng test xanh | L |
| P4 | Action Controller + tự động hoá simulator | `action_controller` (feature gate), `bootstrap` (sim), dashboard cơ bản + i18n `vi.json` | **M4 – 20 trận tự động trên simulator (E-01)** | M |
| P5 | Replay + Recognition lai | `adapters_replay`, `game_state_recognition` (hybrid, ScanScheduler, InferenceWorker), `clip_recorder`, tool nhãn, `benchmark`, training 2 bước | M5 – Báo cáo accuracy theo `quality.accuracy.*` + weak rate | L |
| P6 | Live Advisor + Overlay (**blocker: cổng OQ-11**) | `adapters_live_advisor`, `window_locator`, `advisor_output`, overlay `window` (+ tuỳ chọn Overwolf/GEP `adapters_gep`), `game_config_tool` (tuỳ chọn), guard G-01…G-16 | **M6 – Live read-only chạy ở `personal_local` (quan sát + hậu trận); gợi ý realtime chỉ với `riot_approved`; S-01…S-14, S-16…S-22 xanh** | L |
| P7 | Reporting + hardening | `reporting` (Generator + timeline), health/crash log, failure-injection, perf, privacy | M7 – Nghiệm thu AT-1…AT-7 | M |

## P0 – Skeleton, config, logging, safety nền
**Mục tiêu**: nền để mọi phase sau không phải sửa cấu trúc.
| Module | Task |
|---|---|
| repo | Monorepo (CURSOR_IMPLEMENTATION_GUIDE §3), `pyproject`, `ruff`, `mypy --strict`, `import-linter` (layers + forbidden từ MODULE_SPEC §12), CI, pre-commit |
| `shared` | Model `GameState` (`FieldReading`), `ActionIntent`, `ActionResult`, `Suggestion` (`feature`, `message_key`), `MatchResult` (`timeline`), `SessionRecord`, `Event` (+ EventType mới); `ErrorCode`/`TftError`; interface adapter; `StageLabel` so sánh; hash state; hằng an toàn |
| `config` | Loader (base + env + env var + CLI), schema, V-01…V-26, `config_hash`; `policy.profile`, `advisor.features.*`, `quality.*`; các file `config/*.yaml` |
| `app_logging` | `EventLogger`, `JsonlFileSink`, `ConsoleSink`, `InMemorySink`, rotate, redact |
| `safety_guard` | `StopSignal`, `requestStop`, `checkRunLimit`, `SafetyGate`, **`FeaturePolicy`**, khung `assertStartup` (G-01, G-02, G-09, G-10, G-11, G-13) |
| test | Scaffold safety tests: S-02 (denylist), S-07; kiểm tra kiến trúc |
**Acceptance**: CI xanh; `config` load 4 môi trường; V-xx có test; schema JSON sinh được cho FE; coverage ≥ 90% cho 4 module; không file > 400 dòng.
**Phụ thuộc**: không.

## P1 – Data Catalog + Simulator
| Module | Task |
|---|---|
| `data_catalog` | Schema + loader `local` (fixture `fixture_mini`); loader ĐỀ XUẤT cho Community Dragon/Data Dragon (tuỳ chọn, sau); `CatalogReader`; **round_schedule, economy_rules, recipes + effect groups, alias ID/tên VI-EN, lớp mùa cũ, script sinh template từ icon + prune theo set (R-09)** |
| `simulator` | Luật theo SYSTEM_ARCHITECTURE §7: pool/shop/reroll, bench/board, XP/level, interest, hợp nhất sao, item/ghép, augment offer/timeout, carousel, combat đơn giản hoá, 8 người chơi, loại/placement, surrender; clock realtime/accelerated; RNG seed; hook fault injection |
| `SimulatorAdapter` | `startMatch`, `observe` (`GameState`), `execute` (`ActionResult`) |
**Acceptance**: script (không quyết định) chạy 1 trận hoàn chỉnh bằng hành động tay; invariant test; determinism theo seed; `GameState` hợp lệ schema ở mọi tick; unit coverage ≥ 85% simulator.
**Phụ thuộc**: P0.

## P2 – State machine + Session
| Module | Task |
|---|---|
| `session_manager` | `SessionStateMachine` (drive + observe), bảng transition, tick loop, `DecisionPipeline` (stub trả rỗng), recovery, đếm trận, `finalize_session` |
| `reporting` | `ResultRepository` (atomic, idempotent, pending) |
| `api` | `start`, `stop`, `status`, `/ws/state` tối thiểu; `hotkey_listener` |
| `bootstrap` | Nối nhánh `simulator` (chưa có ActionController: dùng stub) |
**Acceptance**: phiên N trận chạy với "quyết định rỗng" (trận kết thúc do bot đối thủ/đầu hàng tay); bảng transition 100%; STOP ở mọi state (E-04 phiên bản rút gọn); giới hạn trận (E-06); recovery F-01…F-04 qua fake adapter; `MatchResult` lưu nguyên tử.
**Phụ thuộc**: P1.

## P3 – Scenario + Decision modules
| Module | Task |
|---|---|
| `gameplay_scenario` | Loader YAML + schema + validate catalog; `directive`; `scenarioIntents` (SURRENDER); milestone |
| `item_management` | Luật §MODULE_SPEC 5 |
| `resource_management` | Luật §MODULE_SPEC 6 (vàng + lấp board) |
| `augment_selection` | Chấm điểm §MODULE_SPEC 7 |
| `DecisionPipeline` | Gắn module theo phase, gộp/dedupe, ưu tiên |
**Acceptance**: unit/property test xanh; coverage ≥ 90%; test import-linter: 3 module quyết định chỉ import `shared`; B-02 đạt; ví dụ scenario `scenarios/default.yaml` hợp lệ.
**Phụ thuộc**: P2 (cho pipeline) và P0/P1 (catalog).
**Lưu ý**: các luật cụ thể là ĐỀ XUẤT (OQ-03, OQ-04) – triển khai qua scenario, không hardcode, để đổi chiến lược không cần sửa code.

## P4 – Action Controller + tự động hoá simulator
| Module | Task |
|---|---|
| `action_controller` | Pipeline §MODULE_SPEC 8; mode EXECUTE/SUGGEST_ONLY; constructor guard; ưu tiên/xung đột/hết hạn/rate limit |
| `bootstrap` | Nối đầy đủ simulator; thay stub |
| `session_manager` | Tích hợp ActionController; SURRENDER_TRIGGERED |
| dashboard | Khung React: Start/STOP, state machine, GameState, log, báo cáo thô |
**Acceptance (M4)**: **E-01** (20 trận), E-02…E-08 xanh; I-01, I-02; S-04, S-05; dashboard Playwright E-09; thời gian một phiên 20 trận ở `sim.yaml` realtime được ghi nhận.
**Phụ thuộc**: P3.

## P5 – Replay + Game State Recognition
| Module | Task |
|---|---|
| tool | Công cụ ghi/ chọn frame + gán nhãn (CLI/đơn giản), định dạng `labels.jsonl`, che tên người chơi |
| `adapters_replay` | `ReplayAdapter` (ảnh/video + nhãn, `replay.speed`) |
| `game_state_recognition` | `LayoutProfile` (1080p + anchor), `ScanScheduler`, frame signature/thumbnail cache, Readers (number/shop/board/bench/item/augment/carousel/item-choice/phase), `StateSmoother` (N-frame), `StageInference`, `ModelContractChecker`, `InferenceWorker` (watchdog, CPU fallback), `AccuracyEvaluator`; chọn OCR bằng benchmark (R-02…R-06, R-11) |
| `clip_recorder` | Opt-in, cục bộ, mask tên, retention (R-13; OQ-17) |
| training | Bước 1 template+NCC không train; bước 2 classifier nhỏ ONNX chỉ khi cần, lớp "không rõ", `model_contract.json`; **tự gán nhãn, không dùng model/dữ liệu bên thứ ba** (R-10) |
| `session_manager` | Chế độ observe hoàn chỉnh (OBSERVE_RESYNC) |
| `bootstrap` | Nhánh `replay` (executor=null) |
| CLI | `benchmark` + so baseline |
**Acceptance (M5)**: dataset ≥ 500 frame có nhãn; NFR-05 đạt hoặc có báo cáo khoảng cách + kế hoạch; B-03, B-04; I-03, I-04; F-06, F-14; test "không đoán".
**Phụ thuộc**: P4 (SUGGEST_ONLY, Decision), P2 (observe).

## P6 – Live Advisor + Overlay (blocker: cổng OQ-11)

> **Cổng bắt buộc trước P6** (SAFETY §2.3): chủ dự án đọc chính sách Riot hiện hành và ghi `docs/policy_review.md`; nếu muốn nhóm tính năng realtime → cần xác nhận bằng văn bản (`riot_approved`); nếu dùng Overwolf/GEP → thêm `overwolf_approval_ref`. Chưa qua cổng ⇒ P6 chỉ làm trên **replay**.

| Module | Task |
|---|---|
| `adapters_live_advisor` | Capture chỉ-đọc (`mss` theo vùng/`ScanPlan`), queue drop-oldest, mở lại có backoff + log thưa; **allowlist** imports |
| `window_locator` | 4 hàm đọc, DPI/monitor/borderless (R-15; OQ-18) |
| `advisor_output` | Targets, TTL, thay thế, max_visible; `message_key` + i18n; SURRENDER → NOTICE `milestone_notice` (qua feature gate) |
| overlay (`code/apps/overlay`) | Backend `window` (mặc định): top-level, click-through, **loại khỏi capture**, borderless, `contextIsolation` (R-07, R-16); banner "chỉ-đọc" + `policy_profile` |
| overlay Overwolf (`code/apps/overlay_overwolf`, **tuỳ chọn**) | Backend `overwolf` chỉ khi V-24 thoả (`overwolf_approval_ref`); chỉ API cửa sổ overlay + GEP đọc; S-22 |
| `adapters_gep` (**tuỳ chọn**, OQ-02b) | `GepStateSource` chỉ đọc qua `/ws/ingest/gep`; `hybrid` ghép vision (V-25) |
| `game_config_tool` (**tuỳ chọn**, OQ-19) | `tft-gamecfg apply/restore/status` — chỉ khi game tắt, sao lưu, xác nhận, log, khôi phục (S-21) |
| `safety_guard` | `assertStartup` đầy đủ G-01…G-16; `riot_policy_acknowledged`; `FeaturePolicy` đầy đủ |
| `api` | `/ws/advisor`, `/ws/state` (health/warning), `/ws/ingest/gep` (nếu bật) |
| `bootstrap` | Nhánh `live_advisor` (không nạp `simulator`, không dựng feature tắt) |
**Acceptance (M6)**: I-05 (profile giả lập), I-11, I-16, I-17; B-05, B-07; **S-01…S-14 và S-16…S-22 xanh**, S-15 hoàn tất; chạy demo bằng video phát lại; ở `personal_local` trên game thật chỉ quan sát/ghi; kiểm chứng chính sách Riot được ghi ngày (SAFETY §2) **trước** khi thử trên game thật.
**Phụ thuộc**: P5; **cổng OQ-11**.

## P7 – Reporting đầy đủ + hardening
| Module | Task |
|---|---|
| `reporting` | `ReportGenerator` json/md/html, chỉ số OQ-05, **mục Timeline theo round (R-13)**, `policy_profile`/`enabled_features`, so sánh giữa các phiên (nếu OQ-05 xác nhận) |
| `app_logging` | `HealthReporter` (`HEALTH_SUMMARY`), crash handler, payload sample allowlist, cắt log (R-12) |
| test | F-01…F-27 đầy đủ; E-05 soak; B-01…B-09; coverage gate (`quality.*`) |
| privacy | Retention job, mask, lệnh xoá |
| docs | Cập nhật docs theo thực tế; `QA_REPORT` lần 2; hướng dẫn vận hành |
| release | Checklist phát hành, đóng băng schema (`schema_version`) |
**Acceptance (M7)**: **AT-1…AT-7** (PROJECT_SPEC §4); bảng truy vết TESTING §12 không còn ô trống; tài liệu khớp mã.
**Phụ thuộc**: P6.

## Rủi ro lộ trình
| Rủi ro | Phase | Giảm thiểu |
|---|---|---|
| Thiếu dataset có nhãn / công sức gán nhãn lớn | P5 | Bắt đầu dataset nhỏ sớm; công cụ nhãn tối giản; ưu tiên trường quan trọng (gold, shop, augment) |
| Độ chính xác OCR không đạt mục tiêu | P5 | Template+NCC cho số/icon; classifier nhỏ ONNX theo R-10; đổi engine; hạ mục tiêu (`quality.accuracy.*`) có ghi nhận |
| Chính sách Riot không cho phép gợi ý | P6 | `policy_profile` mặc định `study_only`; nhóm C tắt; cổng OQ-11 là blocker; Live Advisor có thể chỉ quan sát/hậu trận, dự án vẫn có giá trị (simulator + replay) |
| Phê duyệt Overwolf / điều khoản chậm hoặc bị từ chối | P6 | Backend `window` là mặc định; Overwolf/GEP chỉ tuỳ chọn |
| Sửa `game.cfg` bị coi vi phạm điều khoản | P6 | `game_config_tool` tuỳ chọn, tắt mặc định; OQ-19; người chơi có thể tự đổi borderless |
| Simulator quá khác game thật khiến kết luận khả thi sai | P1 | Ghi rõ đơn giản hoá (SYSTEM_ARCH §7); không suy diễn kết quả sang game thật |
| Phạm vi frontend phình | P4–P6 | Giữ theo FR-23/24 (OQ-08) |
