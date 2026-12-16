# AUDIT_P1_P5 – Rà soát triển khai P1→P5 (16/12/2026)

Audit sau khi đóng băng tính năng (D-5/D-6 docs + V-20). Mục tiêu: ghi lệch so với docs, stub, rủi ro an toàn, và việc cần làm trước P6 / meta_sync. **Không** mở tính năng mới trong audit này.

Commit tham chiếu lúc viết: `4971ab1` (+ CI-fix / P1 fix). P1 duyệt: `0094a9b`.

## 1. Tóm tắt

| Phase | Trạng thái code | Gate / duyệt | Rủi ro chính |
|---|---|---|---|
| P0 | Đủ skeleton + FeaturePolicy | **Đã duyệt** | V-20 đã siết D-5 |
| P1 | `data_catalog` + `simulator` | **Đã duyệt** (`0094a9b`; Linux: 412 passed, cov 92.66%) | Nợ nhẹ bên dưới; template synthesize TODO(OQ-06) |
| P2 | session + api + reporting repo | **Đang duyệt lại** (docs 16/12) | Test DoD yếu (transition tautology, atomic overclaim); thiếu RV-02 spy / OpenAPI / F-22; code đã vượt stub P2 (P3/P4) |
| P3 | scenario + 3 decision thuần | Có code, chờ duyệt | OQ-03/OQ-04 vẫn TODO |
| P4 | action_controller + dashboard khung | Có code, chờ duyệt | WDAC chặn Vitest/rollup local |
| P5 | recognition + replay + clip_recorder | Có code, chờ duyệt | Dataset synthetic 40 frame; NFR-05 chưa đạt thật |

## 1b. Nợ P1 (không sửa ngay – backlog)

- I-01 (`tests/integration/test_simulator_actions.py:46-67`): kiểm **riêng** từng bước trong 9 bước — bước 3: readings; bước 4: `EQUIP_ITEM`/item action; bước 7: phân biệt `MATCH_ENDED` và `RESULT_RECORDED`.
- Hypothesis (`tests/unit/simulator/test_match.py:193-253`): thêm `derandomize=True` để CI lặp lại được.

## 2. Khớp SAFETY / D-5

| Kiểm tra | Kết quả |
|---|---|
| Live không EXECUTE | Chưa có `build_live_runtime` (P6). Replay = SUGGEST_ONLY. Simulator EXECUTE chỉ qua bootstrap sim. |
| Nhóm C trên live | V-20 + ma trận + G-13: luôn từ chối (kể cả `riot_approved`) |
| Import adapters → action_controller | Forbidden (import-linter). |
| session_manager / bootstrap → action_controller | **Được phép** (dùng chung sim + observe). Không tách contract import được; dựa runtime test `test_readonly_execute_barrier.py`. |
| Stub live/gep/window_locator/game_config_tool | Chỉ `__init__.py` — chưa wiring P6 |

## 3. Lệch docs / TESTING_PLAN (đã biết)

- E-02: chưa đo trận realtime ±10%.
- E-05 soak 100 seed: chưa.
- E-03: chưa ULID riêng ngoài timestamp.
- Dataset ≥500 frame: **chưa** (40 synthetic).
- `nfr05_met=false`.
- Overlay Playwright / dashboard browser: local WDAC.
- G-03…G-08, G-12, G-14…G-16, G-17…G-19: phần lớn **P6**.

## 4. Stub / package ngoài phạm vi “đã xanh P5”

| Package | Nội dung |
|---|---|
| `adapters/live_advisor` | stub |
| `adapters/gep` | stub |
| `window_locator` | stub |
| `game_config_tool` | stub |
| `clip_recorder` | có code; mặc định tắt (OQ-17) |
| `meta_sync` | **chưa có package** (D-6: static sau P1, aggregator trước P6) |

## 5. An toàn còn mở (trước P6)

1. Implement `build_live_runtime` chỉ SUGGEST_ONLY + G-01…G-19.
2. Runtime trap S-11 trên pipeline live đầy đủ.
3. Không bật `augment_stats_static` trước `policy_review` §6 có ngày.

## 6. meta_sync / catalog (D-6)

- P1 data: `fixture_mini` only — đúng chốt.
- Static Data Dragon: ngay sau P1 (P1b) khi CI xanh / P1 duyệt — **chưa mở** (feature freeze + chờ duyệt phase).
- Aggregator TFT API: trước P6.
- Parser Set 19.1+: đọc tài liệu Riot trước khi code.

## 7. Kết luận audit

P0–P1 đã duyệt. P2–P5 có code dưới feature freeze, đang duyệt lại. Live production (P6) và meta_sync chưa mở.

## 8. Việc tiếp theo

1. Duyệt P2 (báo cáo đối chiếu docs-only).
2. Static `meta_sync` sau khi chủ dự án mở (D-6).
3. P6 live A/B + G-17…G-19 / S-23…S-26.

---

## 9. Đối chiếu P2 (16/12/2026, docs only — không sửa code)

Phạm vi ROADMAP §P2: `session_manager`, `reporting.ResultRepository`, `api` (start/stop/status/`/ws/state`/`hotkey_listener`), `bootstrap` simulator. Acceptance: N trận quyết định rỗng; transition 100%; STOP (E-04); limit (E-06); F-01…F-04; MatchResult nguyên tử.

### 9.1 Checklist DoD

| # | Hạng mục | Kết quả | Bằng chứng |
|---|---|---|---|
| 1 | `SessionStateMachine` drive + observe | **Đạt** | `state_machine.py:27-79` |
| 2 | Bảng transition + test 100% | **Một phần** | `transitions.py:52-111` + `test_transitions.py:25-52` — test **tự tham chiếu** `RULES`/`rule_cases()`, không đối chiếu SYSTEM_ARCHITECTURE §5.1; guard luôn `True` |
| 3 | Tick loop + stop mỗi vòng | **Đạt** | `loop.py:231-261`, `249-251` |
| 4 | `DecisionPipeline` stub rỗng | **Một phần** | Stub còn: `pipeline.py:64-66`, `test_manager.py:161-174`. Default đã gắn decision modules P3: `pipeline.py:101-102`, `runtime.py:113-135` |
| 5 | Recovery F-01…F-04 | **Đạt** | `test_recovery.py:106-178`; `recovery.py` / `faults.py` |
| 6 | Đếm trận / E-06 | **Một phần** | 1/3: `test_manager.py:66-81`; 20: `test_session_limit.py:21-54` — thiếu assert **không** bắt đầu trận N+1 |
| 7 | `finalize_session` | **Đạt** | `finalize.py:14-59`; `faults.py:79-98` |
| 8 | `ResultRepository` atomic/idempotent/pending | **Một phần** | Code: `repository.py:34-92`. Test overclaim: `test_repository.py:61-70` (chỉ “không còn `*.tmp`” + placement) |
| 9 | API start/stop/status | **Đạt** | `app.py:63-87` |
| 10 | `/ws/state` tối thiểu | **Đạt** | `app.py:114-124` (snapshot + ping/ack) |
| 11 | `hotkey_listener` | **Đạt** | `hotkey_listener.py:42-59`; `app.py:54-58` |
| 12 | Bootstrap sim (ROADMAP: chưa AC / stub) | **Một phần** | Boot: `simulator.py:67-71`. Runtime đã gắn AC+executor P4: `runtime.py:62-66,94-110` |
| A3 | STOP mọi state (E-04) | **Một phần** | `test_stop.py:12-42` — `adopt_state` rồi stop, không phải tick loop sống |
| A | N trận quyết định rỗng | **Đạt** | `test_session_limit.py` + pipeline `()` |
| §9 | Chỉ SM phát `STATE_TRANSITION`/`SURRENDER_TRIGGERED` (RV-02) | **Chưa** | Không có spy; chỉ membership rải rác |
| §9 | `NO_VALID_STATE` watchdog (F-22) | **Chưa** | Có mã lỗi lẻ (`test_edges.py:133`); không watchdog `no_valid_state_seconds` |
| §9 | RoundMilestone từ session loop | **Một phần** | Incomplete: `results.py:44` `timeline=()`; timeline từ sim, không assert qua SM |
| §10.2 | ReportGenerator | **Vượt P2** (P4/P7) | `generator.py`; gọi từ `faults.py:126-138` |
| §11.8 | OpenAPI contract / I-07 | **Chưa** | `test_api.py` happy path, không schema |
| §11.8 | `/ws/advisor`, `HEALTH_SUMMARY` trên health | **Chưa** / **Một phần** | Không `/ws/advisor`; health thiếu `HEALTH_SUMMARY` (`app.py:89-101`) |
| D-5 | Replay không EXECUTE; live không nhóm C qua P2 | **Đạt** | `replay.py:88-94`; V-20; barrier tests |

### 9.2 Vượt scope P2 / lệch spec / nhóm C

- **Vượt scope (đã có từ P3/P4, không phải leak live):** Decision modules trong pipeline; ActionController + EXECUTE trên sim runtime; ReportGenerator đầy đủ; SURRENDER path `steps.py:189-198`.
- **Lệch spec:** pipeline không lọc theo `enabledFeatures` (gate ở AC; EXECUTE bỏ qua gate — `controller.py:176-180`); state IN_GAME phẳng vs `InGameSubState`; `/ws/state` không stream transition/health; docstring bootstrap/package còn nói “stub P2”.
- **Nhóm C ngoài sim/replay:** **Không** thấy lọt live qua session/api. Replay = SUGGEST_ONLY + `NullAdvisorOutput`. Sim EXECUTE full decision là đúng D-5 cho simulator, không phải advisor live.

### 9.3 Đề xuất sửa (chờ duyệt — không làm trong commit này)

**High**

1. Transition tests: đối chiếu bảng §5.1 (hoặc fixture doc), thêm guard=false / illegal matrix — không chỉ replay `RULES` (`test_transitions.py:17-48`).
2. Spy RV-02: chỉ `session_manager` được emit `STATE_TRANSITION` / `SURRENDER_TRIGGERED`.
3. OpenAPI / contract I-07 cho API P2.
4. Siết `test_save_is_atomic_and_idempotent`: mô phỏng ghi dở / payload khác cùng `match_id` (`test_repository.py:61-70`).

**Medium**

5. E-06: assert không `MATCH_STARTED` / `start_match` trận N+1; đọc limit từ config.
6. F-22 `NO_VALID_STATE` watchdog theo `recognition.no_valid_state_seconds`.
7. E-04 STOP trong vòng lặp đang chạy (không chỉ `adopt_state`).
8. I-09 JSONL↔WS; I-10 cùng chuỗi GameState drive vs observe.
9. Bỏ hardcode host/port/hotkey/`surrender_at` trong test API/pipeline — lấy từ config.
10. E-09: assert state cập nhật trong phiên, không chấp nhận mọi terminal (`test_clock_and_dashboard.py:74-78`).
11. Báo cáo đánh dấu INCOMPLETE rõ (I-06).

**Low**

12. Event log: thứ tự/payload thay vì chỉ `"X" in types`.
13. Cập nhật docstring package/bootstrap cho khớp P3/P4.
14. Snapshot md/html ReportGenerator (P4/P7) tách khỏi DoD P2 thuần.
