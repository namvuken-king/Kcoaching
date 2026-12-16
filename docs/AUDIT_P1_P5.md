# AUDIT_P1_P5 – Rà soát triển khai P1→P5 (16–17/12/2026)

Audit sau khi đóng băng tính năng (D-5/D-6 docs + V-20). Mục tiêu: ghi lệch so với docs, stub, rủi ro an toàn, và việc cần làm trước P6 / meta_sync. **Không** mở tính năng mới ngoài phạm vi duyệt có điều kiện.

Commit tham chiếu: P1 `0094a9b`; P2 `134b2f62`; P3 duyệt tip `300ab35` / nội dung `2718484`.

## 1. Tóm tắt

| Phase | Trạng thái code | Gate / duyệt | Rủi ro chính |
|---|---|---|---|
| P0 | Đủ skeleton + FeaturePolicy | **Đã duyệt** | V-20 (khôi phục 17/12/2026) |
| P1 | `data_catalog` + `simulator` | **Đã duyệt** (`0094a9b`) | Nợ nhẹ bên dưới |
| P2 | session + api + reporting repo | **Đã duyệt** (`134b2f62`) | Nợ P2 bên dưới (không sửa ngay) |
| P3 | scenario + 3 decision thuần | **Đã duyệt** (`300ab35` / `2718484`) | Nợ P3 bên dưới |
| P4 | action_controller + dashboard khung | **DUYỆT CÓ ĐIỀU KIỆN** (audit `fdaa9dd`) — sửa HIGH/MED | Xem §11.6 + Nợ P4 |
| P5 | recognition + replay + clip_recorder | Có code, chờ duyệt | F-22; stale-by-tick trên observe |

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

## 1f. Nợ P4 (KHÔNG sửa trừ khi tiện)

Sau conditional `fdaa9dd` (HIGH/MED đã làm ở §11.6):

- `suggestion_ttl_ms=4000` mặc định hardcode ở `controller.py` (bootstrap đã truyền giá trị config).
- Thứ tự sort trước projection/rate limit lệch MODULE_SPEC §8 bước 5/6 (hành vi vẫn ổn).
- `cancel_all` không bao giờ reset.
- E-01/E-07/E-08 chỉ chạy SHORT; E-08 dùng stage `2-1` thay vì `2-5` → căn lại hoặc ghi rõ fixture.
- `ActionConfig` hardcode trong conftest AC; nên nạp từ `base.yaml`.
- Audit cũ trích `runtime.py` cho feature gate; gate thật nằm ở controller.

## 1e. DEFER (P5+)

- **P5:** observe path replay, I-10, F-22; stale-by-tick; I-04 thật trên ReplayAdapter (nếu chưa siết ở P4).
- **P6:** `/ws/advisor`, G-17…G-19; không dựng module C trên live; `build_live_runtime`.
- **P7:** ReportGenerator I-06; I-09 JSONL↔WS.

## 2. Khớp SAFETY / D-5 / V-20 (17/12/2026)

| Kiểm tra | Kết quả |
|---|---|
| Live không EXECUTE | Chưa `build_live_runtime` (P6). Replay SUGGEST_ONLY. Sim EXECUTE qua bootstrap sim. |
| Nhóm C trên live | V-20 + G-13: **luôn chặn**, kể cả `riot_approved`+ref+ack. |
| Nhóm C trên sim/replay | V-20: `riot_approved` + ref (nhãn offline nội bộ) + ack. |
| Không profile live dùng `riot_approved` để bật C | **Đúng** — live-advisor = `personal_local` + chỉ A/B. |

## 3–8

Giữ các mục lệch TESTING_PLAN / stub / meta_sync / kết luận như trước (feature freeze; P0–P3 đã duyệt).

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

### 11.6 P4 conditional — đã sửa (chờ duyệt lại)

| # | Hạng mục | Kết quả | Evidence |
|---|---|---|---|
| 1 | STOP mid-batch → CANCELLED phần còn lại | **Đã làm** | `controller.py` `_stopped_before_dispatch`; `test_stop_mid_batch_cancels_remaining_intents` |
| 2 | S-05/I-04 test thật (spy reachable) | **Đã làm** | `test_s05_suggest_only_property_never_calls_execute`; `test_i04_replay_runtime_suggests_without_calling_execute` |
| 3 | Mid-batch stale trên SimulatorAdapter thật | **Đã làm** | `tests/unit/simulator/test_mid_batch_stale.py` |
| 4 | EXECUTE chỉ simulator (constructor + bootstrap) | **Đã làm** | `controller.py` ctor; `runtime.py` / `replay.py`; `test_execute_simulator_only.py` (3 case) |
| 5 | E-02 / E-05 markers + fixture params | **Đã làm** | `test_e02_realtime.py` (benchmark); `test_e05_soak.py` (soak); fixtures `p4_e0*.yaml` |
| 6 | Stale design giữ + docs/AUDIT 63+6 | **Đã làm** | MODULE_SPEC §8; DATA_FLOW; §11.2(b) |
| 7 | Log mọi CANCELLED | **Đã làm** | `controller.py` `_record` + early-stop path |
| 8 | non-TftError → FAILED + log | **Đã làm** | `controller.py` `_execute`; `test_non_tft_error_from_executor_becomes_failed` |

LOW → §1f Nợ P4 (không sửa).

Khi hoàn thành mỗi phase, bổ sung gate vào `HISTORY.md`.
