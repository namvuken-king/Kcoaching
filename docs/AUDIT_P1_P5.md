# AUDIT_P1_P5 – Rà soát triển khai P1→P5 (16/12/2026)

Audit sau khi đóng băng tính năng (D-5/D-6 docs + V-20). Mục tiêu: ghi lệch so với docs, stub, rủi ro an toàn, và việc cần làm trước P6 / meta_sync. **Không** mở tính năng mới ngoài phạm vi duyệt có điều kiện.

Commit tham chiếu: P1 duyệt `0094a9b`; P2 duyệt `134b2f62`; P3 conditional (hash trong báo cáo / HISTORY).

## 1. Tóm tắt

| Phase | Trạng thái code | Gate / duyệt | Rủi ro chính |
|---|---|---|---|
| P0 | Đủ skeleton + FeaturePolicy | **Đã duyệt** | V-20 đã siết D-5 |
| P1 | `data_catalog` + `simulator` | **Đã duyệt** (`0094a9b`) | Nợ nhẹ bên dưới |
| P2 | session + api + reporting repo | **Đã duyệt** (`134b2f62`) | Nợ P2 bên dưới (không sửa ngay) |
| P3 | scenario + 3 decision thuần | **Sửa có điều kiện** (mục 10) | Nợ P3 bên dưới |
| P4 | action_controller + dashboard khung | Có code, chờ duyệt | EXECUTE trong sim runtime; feature gate R-14 |
| P5 | recognition + replay + clip_recorder | Có code, chờ duyệt | F-22; stale-by-tick trên observe |

## 1b. Nợ P1 (không sửa ngay)

- I-01 (`tests/integration/test_simulator_actions.py:46-67`): kiểm riêng từng bước (readings; EQUIP_ITEM; phân biệt MATCH_ENDED / RESULT_RECORDED).
- Hypothesis (`tests/unit/simulator/test_match.py:193-253`): `derandomize=True`.

## 1c. Nợ P2 (KHÔNG sửa bây giờ)

Sau duyệt `134b2f62` (Linux: ruff/format/mypy PASS, lint-imports 8/8, unit+safety 508, full 522/1 skipped, cov 92.79%):

- `tests/unit/api/test_api.py:97-98` (OpenAPI): chưa kiểm schema **response/request thật** (mới kiểm `$ref`/keys/`description`).
- `tests/unit/session_manager/test_rv02_events.py`: chưa assert đúng **số** `ROUND_MILESTONE` mỗi trận theo `MatchResult.timeline`.
- `tests/unit/session_manager/test_base_stale.py`: assert bound vẫn qua nếu payload thiếu `seconds` (mặc định `0`).
- `session_manager/steps.py:180-188`: nhánh FATAL ở `begin_match` chưa có test; cân nhắc mã lỗi riêng thay cho `STATE_INCONSISTENT`.
- **P5:** xem lại stale theo `GameState.tick` cho replay/live (tick lặp lại, hoặc tick vẫn tăng khi nội dung đóng băng).
- Nợ cũ: **F-22** (P5/P6); **FR-18 SIGINT → STOP + CLI `serve`**.
- **POOL_EXHAUSTED (simulator domain log):** `simulator/rules/shop.py` — khác NOOP intent `POOL_EXHAUSTED` của resource_management (P3).

## 1d. Nợ P3 (KHÔNG sửa trừ khi tiện tay khi đổi tên/comment)

Sau sửa có điều kiện P3 (HIGH 1–3 + MEDIUM 4–6):

- Literal priority/TTL hardcode trong test decision (`test_directive.py:40-41`, `test_items.py:32-33`, `test_resources.py:52`, `test_augments.py:49`).
- import-linter yếu hơn test AST "chỉ shared" (**đề xuất** thêm contract — **CHỜ XÁC NHẬN**).
- Property test chưa kiểm reserve/interest (`test_resources_props.py:46-61`).
- Đổi tên `test_bootstrap_builds_a_live_pipeline` → đã đổi thành `test_bootstrap_simulator_pipeline_loads_scenario` trong đợt này.
- Comment cũ ở `simulator/scripted.py:3` (TODO OQ-03 “Priorities… in P3”).
- `test_intent_keys_cover_every_action` chỉ kiểm key không trùng.
- **69 INTENT_REJECTED "stale" / 3 trận:** để review ở **P4** (Action Controller).

## 1e. DEFER (P4+)

- **P4:** ActionController EXECUTE trong runtime sim; `/ws/state` streaming; stop giữa intent (`controller.py:197-218`); feature gate R-14 đầy đủ ở controller; INTENT_REJECTED stale volume.
- **P5:** observe path replay, I-10, F-22 watchdog; stale-by-tick trên observe.
- **P6:** `/ws/advisor`, `HEALTH_SUMMARY`, F-22 live; G-17/G-18/G-19.
- **P7:** ReportGenerator siết I-06 INCOMPLETE; I-09 JSONL↔WS.

## 2. Khớp SAFETY / D-5

| Kiểm tra | Kết quả |
|---|---|
| Live không EXECUTE | Chưa `build_live_runtime` (P6). Replay SUGGEST_ONLY. Sim EXECUTE qua bootstrap sim. |
| Nhóm C trên live | V-20 + G-13: live luôn chặn C. Sim/replay/test/dev **bật C** trong env YAML để DecisionPipeline gắn module (R-14). |
| G-17 / G-18 / G-19 | **P6** — P3 không có field Legend WR / scouting / MMR. |
| session → action_controller | Được phép (sim + observe); barrier test |

## 3–8

Giữ các mục lệch TESTING_PLAN / stub / meta_sync / kết luận như trước (feature freeze; P0–P2 đã duyệt).

---

## 9. Đối chiếu P2 — đã duyệt (`134b2f62`)

| # | Hạng mục | Kết quả |
|---|---|---|
| 1–7 | Stale-by-tick, RECORDING latch, ROUND_MILESTONE, STOP latency, hotkey, asserts, low | **Đạt** (nợ còn lại ở §1c) |

---

## 10. Đối chiếu P3 — sửa có điều kiện (audit tip `fbdabcc`)

Nguồn: ROADMAP §P3, TESTING_PLAN, MODULE_SPEC §4–7 + R-14, DATA_FLOW RV-02, SAFETY D-5.

### 10.1 Checklist DoD (sau sửa)

| Hạng mục | Kết quả | Evidence |
|---|---|---|
| `gameplay_scenario` loader + directive + SURRENDER | **Đạt** | như trước |
| `SCENARIO_MILESTONE_REACHED` từ SM | **Đạt** | `steps.py:_note_scenario_milestones`; 1 lần / milestone / trận; `test_rv02_events.py` |
| 3 decision modules + phase merge | **Đạt** | như trước |
| `enabled_features` lọc module (R-14) | **Đạt** | `pipeline.py:_modules_for_features`; bootstrap sim/replay truyền `policy.enabled()`; sim/test/dev bật C |
| `run(state, directive)` dùng directive caller | **Đạt** | `pipeline.py:92-96`; test tagged reason |
| Pool cạn → NOOP | **Đạt** | `plan.py` → intent `NOOP`/`POOL_EXHAUSTED` (không Diagnostic) |
| B-02 / coverage package P3 | **Đạt** (đo lại khi gate) | ROADMAP ≥90%; trước đó 100% statement+branch |
| D-5 live không C | **Đạt** | V-20; live-advisor YAML chỉ A/B |

### 10.2 Sửa có điều kiện — bảng 1–6

| # | Mục | Trạng thái | File:line (chính) |
|---|---|---|---|
| 1 | `enabled_features` lọc module + config C trên sim/test/dev + test tắt/bật + rename stub | **Đã làm** | `pipeline.py:22-44,130-141`; `runtime.py:127-135`; `replay.py:180`; `sim.yaml`/`test.yaml`/`dev.yaml`; `test_pipeline.py` filter/rename; `test_manager.py` rename |
| 2 | Emit `SCENARIO_MILESTONE_REACHED` 1×/milestone/trận | **Đã làm** | `steps.py:271-287`; `test_rv02_events.py` count vs `default.yaml` milestones |
| 3 | Flaky API 409 (SHORT 1 trận kết thúc trước) | **Đã làm** | `test_api.py` 409 trên phiên 20 trận đang chạy; chứng minh 30× |
| 4 | Pool cạn → NOOP `POOL_EXHAUSTED` | **Đã làm** | `plan.py:82-85,216-220`; `module.py` NoopParams; lý do chọn **intent** (DATA_FLOW §2.2 reason_code), không Diagnostic |
| 5 | `run` dùng directive truyền vào | **Đã làm** | `pipeline.py:92-96`; `test_pipeline.py` stage-tagged |
| 6 | Củng cố augments ≥3 + items wanted/unwanted | **Đã làm** | `test_augments.py`; `test_items.py` |

### 10.3 Vượt scope P3 → defer P4+

| Mục | Defer |
|---|---|
| Feature gate hủy intent / `FEATURE_DISABLED_BY_POLICY` | **P4** ActionController |
| Không dựng DecisionPipeline C trên live | **P6** bootstrap R-14 |
| INTENT_REJECTED stale volume | **P4** |
| G-17…G-19 / F-22 observe | **P6** / **P5** |

Khi hoàn thành mỗi phase, bổ sung một mục ngày + gate (test/coverage) vào `HISTORY.md`.
