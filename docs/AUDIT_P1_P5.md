# AUDIT_P1_P5 – Rà soát triển khai P1→P5 (16–17/12/2026)

Audit sau khi đóng băng tính năng (D-5/D-6 docs + V-20). Mục tiêu: ghi lệch so với docs, stub, rủi ro an toàn, và việc cần làm trước P6 / meta_sync. **Không** mở tính năng mới ngoài phạm vi duyệt có điều kiện.

Commit tham chiếu: P1 `0094a9b`; P2 `134b2f62`; P3 duyệt tip `300ab35` / nội dung `2718484`; **P4 duyệt `7eb8c0e`**.

## 1. Tóm tắt

| Phase | Trạng thái code | Gate / duyệt | Rủi ro chính |
|---|---|---|---|
| P0 | Đủ skeleton + FeaturePolicy | **Đã duyệt** | V-20 (khôi phục 17/12/2026) |
| P1 | `data_catalog` + `simulator` | **Đã duyệt** (`0094a9b`) | Nợ nhẹ bên dưới |
| P2 | session + api + reporting repo | **Đã duyệt** (`134b2f62`) | Nợ P2 bên dưới (không sửa ngay) |
| P3 | scenario + 3 decision thuần | **Đã duyệt** (`300ab35` / `2718484`) | Nợ P3 bên dưới |
| P4 | action_controller + dashboard khung | **Đã duyệt** (`7eb8c0e`) | Nợ P4 §1e |
| P5 | recognition + replay + clip_recorder | Có code, **chờ duyệt** (sửa có điều kiện) | Nợ P5 §12.5; dataset ≥500; NFR-05 |

## 1b. Nợ P1 (không sửa ngay)

- I-01 (`tests/integration/test_simulator_actions.py:46-67`): kiểm riêng từng bước (readings; EQUIP_ITEM; phân biệt MATCH_ENDED / RESULT_RECORDED).
- Hypothesis (`tests/unit/simulator/test_match.py:193-253`): `derandomize=True`.

## 1c. Nợ P2 (KHÔNG sửa bây giờ)

Sau duyệt `134b2f62` (Linux: ruff/format/mypy PASS, lint-imports 8/8, unit+safety 508, full 522/1 skipped, cov 92.79%):

- `tests/unit/api/test_api.py:97-98` (OpenAPI): chưa kiểm schema **response/request thật**.
- `tests/unit/session_manager/test_rv02_events.py`: chưa assert đúng **số** `ROUND_MILESTONE` mỗi trận theo timeline.
- `tests/unit/session_manager/test_base_stale.py`: assert bound vẫn qua nếu payload thiếu `seconds`.
- `session_manager/steps.py:180-188`: nhánh FATAL ở `begin_match` chưa có test.
- **P5:** stale theo `GameState.tick` cho replay/live.
- Nợ cũ: **F-22** (P5/P6); **FR-18 SIGINT → STOP + CLI `serve`**.
- **POOL_EXHAUSTED (simulator domain log):** `simulator/rules/shop.py`.

## 1d. Nợ P3 (KHÔNG sửa bây giờ)

Sau duyệt tip `300ab35` (Linux: unit+safety 517, full 528/1 skipped ×3, cov 92.80%, Hypothesis 2000, V-20 11 probe):

- Literal priority/TTL hardcode trong test decision (`test_directive.py:40-41`, `test_items.py:32-33`, `test_resources.py:52`, `test_augments.py:49`).
- import-linter yếu hơn test AST "chỉ shared" (**đề xuất** thêm contract — **CHỜ XÁC NHẬN**).
- Property test chưa kiểm reserve/interest (`test_resources_props.py`).
- Comment cũ ở `simulator/scripted.py:3` (TODO OQ-03).
- `test_intent_keys_cover_every_action` chỉ kiểm key không trùng.
- **L1:** strategy `test_resources_props.py` không bao giờ sinh shop rỗng → nhánh NOOP có điều kiện không chạy (unit test shop rỗng đã cover).
- **L2:** chưa có test safety V-20 cho **replay** adapter (probe đã thấy luật đúng).
- **L3:** decision module chưa đọc `ctx.directive` để đổi intent (`run` chỉ lưu directive). Xem lại P4/P5.
- **L4:** `dev`/`sim`/`test` dùng `policy.profile=riot_approved` + ref `OFFLINE-*-INTERNAL`; log/CLI in `policy_profile=riot_approved` dễ đọc nhầm là đã duyệt Riot thật. **Đề xuất** in kèm ref hoặc cảnh báo `"internal"` — **ĐỀ XUẤT – CHỜ XÁC NHẬN**.
- **69 INTENT_REJECTED / 3 trận:** thực tế **63 stale** + **6 rate-limit** (event log); `MatchResult.rejected_intents` chỉ đếm reject phía adapter (chủ yếu stale mid-batch). Thiết kế — giữ (17/12/2026).

## 1e. Nợ P4 (KHÔNG sửa trừ khi tiện)

Sau duyệt `7eb8c0e` (HIGH/MED conditional `fdaa9dd` đã làm ở §11.6):

- `suggestion_ttl_ms=4000` mặc định hardcode ở `controller.py` (bootstrap đã truyền giá trị config).
- Thứ tự sort trước projection/rate limit lệch MODULE_SPEC §8 bước 5/6 (hành vi vẫn ổn).
- `cancel_all` không bao giờ reset.
- E-01/E-07/E-08 chỉ chạy SHORT; E-08 dùng stage `2-1` thay vì `2-5` → căn lại hoặc ghi rõ fixture.
- `ActionConfig` hardcode trong conftest AC; nên nạp từ `base.yaml`.
- Audit cũ trích `runtime.py` cho feature gate; gate thật nằm ở controller.
- **L-a:** `test_mid_batch_stale.py:64-70,103` chép logic streak của SM thay vì chạy SM thật — gỡ luật reset streak trong `steps.py` mà test vẫn xanh. Phần re-plan (`:108-127`) dựng intent tay, không chứng minh pipeline tự lên kế hoạch lại.
- **L-b:** `runtime.py:77-78` guard cho controller EXECUTE truyền từ ngoài chưa có test (gỡ ra thì suite vẫn xanh). Guard `_require_simulator_source` bị check constructor che mất.
- **L-c:** constructor `ActionController` từ chối EXECUTE + adapter không phải simulator (`controller.py:69-80`) nhưng không ghi log `SAFETY_VIOLATION` (chỉ emit `SAFETY_CHECK_PASSED` khi hợp lệ).
- **L-d:** I-04 submit intent bằng tay, không chạy vòng session replay thật (`test_safety.py` / barrier).
- **L-e:** E-02 đo một trận rút gọn ~6.3 s ảo (khớp chữ TESTING_PLAN “1 trận rút gọn”); **chưa** đo trận realtime đầy đủ (`sim.yaml` phase dài + surrender 3-5).
- **L-f:** test log CANCELLED mới phủ đường stop sớm; các reason khác (conflict, permit, feature off, surrender, spectating) chưa có test riêng.

## 1f. DEFER / Nợ P5 (sau sửa có điều kiện)

- Dataset ≥500; NFR-05 thật; OCR/templates (OQ-06); ONNX bước 2; clip_recorder OQ-17; video replay decode; `build_live_runtime` + G-17…G-19 (P6); P3 L3 directive.
- **P6:** `/ws/advisor`, G-17…G-19 + S-23…S-25; không dựng module C trên live; `build_live_runtime`.
- **P7:** ReportGenerator I-06; I-09 JSONL↔WS.

## 2. Khớp SAFETY / D-5 / V-20 (17/12/2026)

| Kiểm tra | Kết quả |
|---|---|
| Live không EXECUTE | Chưa `build_live_runtime` (P6). Replay SUGGEST_ONLY. Sim EXECUTE qua bootstrap sim. |
| Nhóm C trên live | V-20 + G-13: **luôn chặn**, kể cả `riot_approved`+ref+ack. |
| Nhóm C trên sim/replay | V-20: `riot_approved` + ref (nhãn offline nội bộ) + ack. |
| Không profile live dùng `riot_approved` để bật C | **Đúng** — live-advisor = `personal_local` + chỉ A/B. |

## 3–8

Giữ các mục lệch TESTING_PLAN / stub / meta_sync / kết luận như trước (feature freeze; **P0–P4 đã duyệt**; P5 đang đối chiếu §12).

---

## 9. Đối chiếu P2 — đã duyệt (`134b2f62`)

| # | Hạng mục | Kết quả |
|---|---|---|
| 1–7 | Stale-by-tick, RECORDING latch, ROUND_MILESTONE, STOP latency, hotkey, asserts, low | **Đạt** (nợ §1c) |

---

## 10. Đối chiếu P3 — đã duyệt (`300ab35` / `2718484`)

| Hạng mục | Kết quả |
|---|---|
| R-14 filter, milestones, API 409, pool NOOP, V-20 cũ, props | **Đạt** (nợ §1d) |

---

## 11. Đối chiếu P4 — docs only rồi **DUYỆT CÓ ĐIỀU KIỆN** (`fdaa9dd`)

Nguồn: ROADMAP §P4, TESTING_PLAN (`action_controller`, E-01…E-10, S-04/S-05, I-01/I-02/I-04, F-18), MODULE_SPEC §8, DATA_FLOW, SAFETY D-5/D-6.

### 11.1 Checklist DoD / acceptance

| Hạng mục | Kết quả | Evidence | Ghi chú |
|---|---|---|---|
| Pipeline MODULE_SPEC §8 (stop→conflict→stale→precond→rate→feature→permit→route) | **Đạt** | `controller.py:92-110`, `:117-182`, `:197-235` | Sort trước project/rate (lệch chữ §8, hành vi hợp lý) |
| Constructor guard S-04 | **Đạt** | `controller.py:62-68`; `test_safety.py:35-43` | |
| Feature gate R-14 chỉ `SUGGEST_ONLY` | **Đạt** | `controller.py:176-180`; `runtime.py:94-98` | EXECUTE không re-gate intent (module đã lọc R-14 ở pipeline) |
| Bootstrap sim EXECUTE + executor SimulatorAdapter | **Đạt** | `runtime.py:62-65,94-110,138-146` | Live chưa có runtime (P6) |
| SM tích hợp submit + `SURRENDER_TRIGGERED` | **Đạt** | `steps.py:203-218`, `:364-373` | Guard `SURRENDER_ALLOWED` chỉ simulator |
| E-01 20 trận LIMIT_REACHED | **Đạt** (SHORT) | `tests/e2e/test_e01_twenty_matches.py` | Accelerated ×100, không realtime `sim.yaml` |
| E-03 determinism | **Một phần** | cùng file E-01 | Bỏ ULID `session_id`/`match_id` (HISTORY) |
| E-02 realtime ±10% một trận | **Chưa** | `test_clock_and_dashboard.py:17-34` | Chỉ so `Clock.advance` |
| E-04 STOP mọi state | **Một phần** | `tests/unit/session_manager/test_stop.py` | Unit, không full e2e matrix |
| E-05 soak 100 seed | **Chưa** | — | |
| E-06 / E-07 / E-08 | **Đạt** / **Một phần** | e2e + I-02 | E-08 mốc `2-1` (fixture) ≠ chữ `"2-5"` plan |
| E-09 dashboard Playwright | **Một phần** | TestClient API/WS; Playwright skip nếu thiếu `DASHBOARD_URL` | |
| E-10 `vi.json` keys | **Một phần** | Dashboard có `vi.json`; chưa thấy assert E-01→keys trong AC unit | |
| I-01 / I-02 | **Đạt** | `test_simulator_actions.py` | |
| I-04 Replay → SUGGEST_ONLY, executor không gọi | **Một phần** | Gộp S-05 + barrier `test_readonly_execute_barrier.py`; S-05 không gắn ReplayAdapter | |
| S-05 property 1000 intent SUGGEST_ONLY | **Một phần** | `test_safety.py:47-84` | BoomExecutor không được truyền vào submit (assert vacuous) |
| Coverage `action_controller` ≥ core | **Đạt** (lúc ship) | HISTORY: **94%** | |
| Dashboard khung React Start/STOP/state | **Đạt** (khung) | `code/apps/dashboard` | Vitest/Vite WDAC local |

### 11.2 Kiểm riêng (a–d)

**(a) Intent → controller → adapter**

- SM `_decide` → `submit` → gates → `_route` EXECUTE/`publish` (`steps.py:203-206`, `controller.py:92-110`).
- Feature gate **chỉ** SUGGEST_ONLY (`controller.py:176-180`).
- Live không gửi input: chưa `build_live_runtime`; replay `executor=None` SUGGEST_ONLY; chỉ sim bootstrap gắn `SimulatorAdapter` EXECUTE (`runtime.py:62-65`). Barrier: `tests/safety/test_readonly_execute_barrier.py`.

**(b) ~69 INTENT_REJECTED / 3 trận — thiết kế hay lỗi?**

- **Thiết kế (giữ nguyên, quyết định 17/12/2026).** Controller stale dùng **một** `GameState` snapshot cho cả batch. Sau intent đầu `EXECUTED`, `SimulatorAdapter` so `based_on_state_hash` → `"intent is stale"`.
- Phân tích probe: **63 stale + 6 rate-limit** qua 3 trận (event `INTENT_REJECTED`). `MatchResult.rejected_intents` chỉ gộp reject phía adapter (stale mid-batch + precondition adapter); rate-limit là controller-side.
- SM **không** cộng streak recovery khi batch đã có EXECUTED/SUGGESTED. Intent bị loại lên kế hoạch lại sau 2–4 tick.

**(c) SURRENDER**

- Scenario `scenario_intents` → pipeline → controller EXECUTE → `SimulatorAdapter` → `surrender()` → SM emit `SURRENDER_TRIGGERED` + transition (`engine.py:79-106`, `adapter.py:216-217`, `steps.py:208-218`). Replay/live: `can_surrender=false`. SUGGEST_ONLY: NOTICE `notice.scenario_milestone` (`routing.py`).

**(d) Giới hạn chạy / STOP / lỗi-retry**

- Run limit: `SafetyGuard.check_run_limit` → `LIMIT_REACHED` qua RECORDING (`guard.py:77-90`, `steps.py:149-158`).
- STOP: `cancel_all` + `gate.is_stopped` → CANCELLED cả batch (`controller.py:99-100`); permit trước route ⇒ stop **giữa** execute trong cùng submit không hủy sibling đã permit.
- Controller: không retry; `TftError` → `FAILED` (`controller.py:246-254`). Retry/recovery thuộc SM (`faults.py`).

### 11.3 Chất lượng test (vấn đề)

| Vấn đề | File:line | Mức |
|---|---|---|
| `BoomExecutor` tạo ra nhưng `executor=None` → `assert boom.calls == 0` luôn đúng | `test_action_pipeline.py:236-246`; `test_safety.py:48-79` | High (S-05/I-04 overclaim) |
| `assert results` / `assert ctl.routed` yếu | `test_safety.py:77-80` | Medium |
| Tên `test_s05_and_i04` không gắn ReplayAdapter | `test_safety.py:47` | Medium |
| E-01/I-01 dựa SHORT harness, không realtime `sim.yaml` | `harness.py:18-35`; `test_e01_*.py` | Medium (DoD timing) |
| ActionConfig hardcode trong conftest AC | `tests/unit/action_controller/conftest.py:45-54` | Low |
| E-08 stage `"2-1"` vs plan `"2-5"` | `test_e01_twenty_matches.py:113` | Low (fixture) |
| Thiếu unit mid-batch adapter stale | (thiếu) vs `adapter.py:140-148` | Medium |
| Feature gate không matrix mọi cờ | `test_action_pipeline.py:259-268` | Low |

### 11.4 Vượt scope P4 → defer

| Mục | Defer |
|---|---|
| `build_live_runtime` / input / nhóm C live | **P6** |
| F-22, recognition, replay accuracy, stale-by-tick observe | **P5** |
| `/ws/advisor` streaming | **P6** |
| E-05 soak 100; E-02 realtime đo trận | Ngoài freeze hoặc P4 conditional nếu duyệt |
| Đổi semantics mid-batch stale | Cần quyết định — không sửa lặng |
| Directive→intent (Nợ P3 L3) | P4/P5 nếu duyệt |

### 11.5 Đề xuất sửa (khi được duyệt có điều kiện)

**High**

1. Siết S-05/I-04: truyền `BoomExecutor` fail-on-call vào đường submit **hoặc** assert qua mock; I-04 thật trên ReplayAdapter (executor không gọi).
2. Unit test mid-batch: batch ≥2 intent EXECUTE trên `SimulatorAdapter` → intent sau `INTENT_REJECTED_STALE` / `"intent is stale"`; SM không vào RECOVERING vì streak.

**Medium**

3. Ghi rõ / quyết định sản phẩm về 69 stale (giữ vs cắt batch).
4. E-02 đo một trận realtime ±10% hoặc hạ DoD có chủ đích.
5. E-09 Playwright khi có `DASHBOARD_URL`; bỏ qua có lý do trong AUDIT.
6. STOP mid-batch: document hoặc hủy sibling còn lại khi stop giữa execute.

**Low**

7. Đổi tên test overclaim; đọc `ActionConfig` từ base.yaml trong conftest nơi hợp lý.
8. E-08 align stage label với TESTING_PLAN hoặc ghi fixture_mini.
9. Matrix feature gate R-14 (subset đủ).

### 11.6 P4 conditional — **đã duyệt** (`7eb8c0e`)

| # | Hạng mục | Kết quả | Evidence |
|---|---|---|---|
| 1 | STOP mid-batch → CANCELLED phần còn lại | **Đạt** | `controller.py` `_stopped_before_dispatch`; `test_stop_mid_batch_cancels_remaining_intents` |
| 2 | S-05/I-04 test thật (spy reachable) | **Đạt** (nợ L-d session) | `test_s05_…`; `test_i04_replay_runtime_…` |
| 3 | Mid-batch stale trên SimulatorAdapter thật | **Đạt** (nợ L-a streak/re-plan) | `test_mid_batch_stale.py` |
| 4 | EXECUTE chỉ simulator (constructor + bootstrap) | **Đạt** (nợ L-b/L-c) | `test_execute_simulator_only.py` (3 case) |
| 5 | E-02 / E-05 markers + fixture params | **Đạt** (nợ L-e full realtime) | fixtures `p4_e0*.yaml` |
| 6 | Stale design giữ + docs/AUDIT 63+6 | **Đạt** | MODULE_SPEC §8; DATA_FLOW; §11.2(b) |
| 7 | Log mọi CANCELLED | **Đạt** (nợ L-f coverage reasons) | `_record` + early-stop |
| 8 | non-TftError → FAILED + log | **Đạt** | `_execute`; unit test |

LOW + L-a…L-f → §1e Nợ P4.

---

## 12. Đối chiếu P5 — docs only (audit `3715a42`) + sửa có điều kiện

Nguồn: ROADMAP §P5, MODULE_SPEC §3 / §11.5 / §11.11, TESTING_PLAN (recognition/replay/clip, §7, I-03/04/10/14/15, F-06/14/22, B-03/04), SAFETY D-5/D-6 + G-17…G-19. Tip audit docs: `3715a42`.

### 12.1 Checklist DoD / acceptance

| Hạng mục | Kết quả | Evidence | Ghi chú |
|---|---|---|---|
| `ReplayAdapter` read-only (no `execute`/`start_match`) | **Đạt** | `adapters/replay/adapter.py:42-45`; `test_replay.py:34-51`; `test_i03_replay.py:62-63` | |
| `bootstrap_replay` / `build_replay_runtime` SUGGEST_ONLY, executor=null, OBSERVE | **Đạt** | `bootstrap/replay.py:88-98,142-167`; `test_i03_replay.py:49-64` | |
| LayoutProfile 1080p + anchors | **Một phần** | `layout.py` (TODO OQ-06 illustrative) | Không đo client thật |
| `ScanScheduler` / ScanPlan theo phase | **Đạt** | `scan.py:18+`; dùng trong bootstrap replay | |
| Readers (number/shop/board/…) | **Một phần** | `fields.py`, `assemble.py`; `test_readers.py` | Template hash synthetic, không icon/glyph thật |
| `StateSmoother` N-frame; weak/null không promote | **Đạt** (sau sửa) | `smoother.py`; `test_smoother.py` | Giá trị đầu cũng cần `confirm_frames`; `_hold` → `weak=True` |
| `StageInference` | **Đạt** | `stage_infer.py` | |
| `ModelContractChecker` | **Đạt** | `contract.py:15-25+` | |
| `InferenceWorker` watchdog / CPU fallback | **Một phần** | `worker.py:18+` (TODO OQ-06); `test_recognition_edges.py:78` | Không model ⇒ unused; chưa chứng minh watchdog crash→restart đầy đủ |
| `AccuracyEvaluator` + CLI `benchmark` + baseline | **Đạt** (synthetic) | `evaluator.py`; `test_label_benchmark.py:49-73`; `benchmarks/baseline.json` | `nfr05_met=false` |
| Dataset ≥ 500 frame có nhãn | **Chưa** | `fixture_mini_frames` **40** PNG; `mini_dataset.py:3` TODO OQ-06 | Acceptance M5 chưa đạt |
| NFR-05 / B-03 accuracy mục tiêu trên data thật | **Chưa** | `baseline.json` `nfr05_met:false`; gap_plan TODO OQ-06 | Mini test 24 frame synthetic = 1.0 nhưng không claim NFR-05 |
| B-04 recognition latency p95 ≤ 250 ms | **Đạt** (mini) | `test_label_benchmark.py:73` | Trên synthetic |
| `clip_recorder` opt-in, mask, retention, disk cap | **Đạt** | `clip_recorder/recorder.py`; `test_recorder.py:28-80`; V-22 | OQ-17 vẫn ĐỀ XUẤT |
| CLI label + che tên | **Đạt** | `cli/label_frames.py`; `test_label_benchmark.py:19` | |
| Training bước 1 template+NCC | **Đạt** | `ncc.py`, `templates.py`, `match.py` (no-guess) | |
| Training bước 2 ONNX classifier | **Chưa** | `worker.py:3` TODO OQ-06 | Chỉ khi cần — **ĐỀ XUẤT – CHỜ XÁC NHẬN** data thật |
| Observe path / OBSERVE_RESYNC | **Đạt** | `state_machine.py:59-73`; `resync.py`; `test_observe_frames.py` | |
| I-03 replay → GameState khớp nhãn | **Đạt** | `test_i03_replay.py`; `test_i03_i10_i14_i15.py` | Ngưỡng `quality.accuracy.*` |
| I-04 SUGGEST_ONLY, executor không gọi | **Đạt** | `test_p5_replay_session.py` I-04 session + P4 spies | |
| I-10 drive vs observe | **Đạt** (mặt điều khiển) | `test_i03_i10_i14_i15.py` | Chuỗi phase đầy đủ vẫn Nợ nếu cần parity sâu |
| I-14 timeline sim + clip replay | **Một phần** | sim OK; replay skip nếu không milestone | Nợ P5: labels giàu hơn |
| I-15 spectating / started_mid_match (replay) | **Đạt** (spectating) | `test_i03_i10_i14_i15.py` | started_mid_match e2e vẫn mỏng |
| F-06 augment unreadable → NOOP | **Đạt** | `test_augments.py:64`; `test_readers.py:330-331` | |
| F-14 clip hỏng → skip + CLIP_UNREADABLE | **Đạt** | `adapter.py`; `test_replay.py` | Video = stub skip |
| F-22 `NO_VALID_STATE` watchdog | **Đạt** (S/R) | `watchdog.py` reset sau fire; không đếm QUEUEING/LOADING; `test_watchdog.py`; `test_p5_replay_session.py` | Live ẩn gợi ý = P6 |
| Session replay hết dataset | **Đạt** | `dataset_exhausted` → `COMPLETED`/`CLIP_END` | **Nguyên nhân frames=0 trận trước đây = H1** (skip trả `_last_raw` của frame *không liền trước* → kẹt LOADING), không phải “mỗi frame đổi phase”. Sau sửa: **chỉ skip khi chữ ký trùng frame liền trước** + fixture `confirm_repeats` |
| Video replay | **Chưa** — **ĐỀ XUẤT – CHỜ XÁC NHẬN** | `adapter.py` `video_stub` | Ngoài phạm vi P5 |
| OCR engine đọc chữ | **Chưa** | HISTORY + config `ocr_engine` giữ nhưng chưa đọc | |
| `meta_sync` aggregator trước P6 (D-6) | **Chưa** (đúng freeze) | ROADMAP; không package code | Ngoài P5 feature freeze |
| Test “không đoán” (R-05 margins) | **Đạt** | `match.py`; smoother weak/null | |

### 12.2 Nợ hẹn xử lý ở P5 (trước sửa có điều kiện) → xem §12.5

| Nợ | Sau sửa có điều kiện |
|---|---|
| Tick-stale replay (Nợ P2) | **Đạt** test `test_tick_stale_on_replay_observe` |
| F-22 | **Đạt** watchdog + test |
| Nợ P3 L2 V-20 replay | **Đạt** `test_v20_replay.py` |
| Nợ P4 L-d I-04 session | **Đạt** |
| Nợ P3 L1 / L3 / L4 | Không đụng (freeze) |
| Nợ P4 L-e | Không bắt buộc P5 |

### 12.3 Ranh giới an toàn live/replay

| Kiểm tra | Kết quả | Evidence |
|---|---|---|
| Live chỉ đọc: không chuột/phím, không R/W bộ nhớ game, không DLL/hook | **Đạt** (kiến trúc + stub) | `live_advisor/__init__.py` stub; denylist S-02 `test_denylist.py`; chưa `build_live_runtime` (P6) |
| Live chỉ A/B; V-20/G-13 chặn C | **Đạt** | `policy_rules` V-20; `test_feature_matrix`; G-13 startup; live-advisor = `personal_local` |
| G-17 / G-18 / G-19 | **Chưa** (đúng phase) | SAFETY: implement guard **P6** cùng live; S-23…S-25 |
| Replay không execute / không SURRENDER execute | **Đạt** | `can_surrender=false` wiring; no execute |

### 12.4 Lỗ hổng đã xử lý trong sửa có điều kiện

1. Session replay frames: skip signature **tăng tick** + re-feed smoother; labeled_state: `dataset_exhausted` → `COMPLETED`/`CLIP_END`.
2. F-22 `NoValidStateWatchdog` trên observe/`_advance`.
3–8. Stale-by-tick replay; I-04 session; I-03 vs labels; I-10/14/15; V-20 replay; smoother confirm đầu + hold weak.

### 12.4b Vòng sửa có điều kiện #2 (tip sau `f364b297`)

1. **H1:** skip chỉ khi chữ ký trùng frame liền trước (adjacent-only; thumbnail 16×16 dễ đụng độ); docs DATA_FLOW / MODULE_SPEC.
2. **M1:** session frames assert play phase + phase match ≥ `quality.accuracy.gold_hp_level`; fixture mini = 40 logical × `confirm_frames` repeats (80 PNG).
3. **M2:** F-22 `reset()` sau fire; `watchdog_applies` chỉ in-game (không QUEUEING/LOADING).
4. **M3:** I-10 observe = `build_replay_runtime` + `start` + executor spy + ≥1 suggestion.
5. **M4:** CI job `integration` (`-m integration`, không e2e/benchmark/soak).
6. **L6–L8:** unit `compare_state`; skip tăng tick; `pytest-timeout` trong pyproject (`timeout=120`).
7. **L9:** AUDIT:250 nguyên nhân frames=0 = H1 (không “mỗi frame đổi phase”).

### 12.4c Vòng sửa ngắn cuối (sau `db8b82f`) — test/docs/config only

1. F-22 test: khoảng cách ≥ `no_valid_state_seconds` giữa các lần bắn (ĐỎ nếu bỏ `reset()`).
2. phase_match đo trên observe session; báo cáo all-frames + settled; assert settled ≥ `quality.accuracy.phase`.
3. Thêm `quality.accuracy.phase: 0.98` (schema/base/CONFIGURATION).
4. `pytest-timeout` `timeout_method=signal` (Linux/CI); Windows fallback thread.
5. AUDIT:250 / CONFIG / DATA_FLOW: adjacent-only skip; F-22 không đếm QUEUEING/LOADING.

### 12.5 Nợ P5 (còn lại — không sửa thêm trong vòng này)

| Mục | Ghi chú |
|---|---|
| Dataset ≥500 frame thật | Chờ dữ liệu tự thu; mini = 40 logical × confirm_repeats synthetic |
| OCR / templates thật (OQ-06) | Hash synthetic; OCR engine chưa đọc chữ |
| ONNX bước 2 + InferenceWorker thật | Chờ model tự train; không CoachingTFT |
| NFR-05/B-03 | `gap_plan` trong evaluator + baseline; kế hoạch thu/nhãn/metric/ngưỡng |
| `clip_recorder` OQ-17 | **ĐỀ XUẤT – CHỜ XÁC NHẬN** |
| Video replay decode | Ngoài P5; stub skip — **ĐỀ XUẤT – CHỜ XÁC NHẬN** |
| `build_live_runtime` + G-17…G-19 | P6 |
| P3 L3 directive→intent | Giữ Nợ |
| I-14 milestones trên clip nghèo | Skip/Nợ tới khi labels giàu stage |

Khi hoàn thành mỗi phase, bổ sung gate vào `HISTORY.md`.
