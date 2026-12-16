# AUDIT_P1_P5 – Rà soát triển khai P1→P5 (16–17/12/2026)

Audit sau khi đóng băng tính năng (D-5/D-6 docs + V-20). Mục tiêu: ghi lệch so với docs, stub, rủi ro an toàn, và việc cần làm trước P6 / meta_sync. **Không** mở tính năng mới ngoài phạm vi duyệt có điều kiện.

Commit tham chiếu: P1 duyệt `0094a9b`; P2 duyệt `134b2f62`; P3 conditional `99dcc69` → vòng 2 (hash trong báo cáo).

## 1. Tóm tắt

| Phase | Trạng thái code | Gate / duyệt | Rủi ro chính |
|---|---|---|---|
| P0 | Đủ skeleton + FeaturePolicy | **Đã duyệt** | V-20 (khôi phục 17/12/2026) |
| P1 | `data_catalog` + `simulator` | **Đã duyệt** (`0094a9b`) | Nợ nhẹ bên dưới |
| P2 | session + api + reporting repo | **Đã duyệt** (`134b2f62`) | Nợ P2 bên dưới (không sửa ngay) |
| P3 | scenario + 3 decision thuần | **Vòng 2 — chờ duyệt** | Nợ P3 bên dưới |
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

- Literal priority/TTL hardcode trong test decision (`test_directive.py:40-41`, `test_items.py:32-33`, `test_resources.py:52`, `test_augments.py:49`).
- import-linter yếu hơn test AST "chỉ shared" (**đề xuất** thêm contract — **CHỜ XÁC NHẬN**).
- Property test chưa kiểm reserve/interest (`test_resources_props.py`).
- Comment cũ ở `simulator/scripted.py:3` (TODO OQ-03).
- `test_intent_keys_cover_every_action` chỉ kiểm key không trùng.
- **69 INTENT_REJECTED "stale" / 3 trận:** để review ở **P4** (Action Controller).
- **`run(state, directive)`:** pipeline đã dùng directive caller, nhưng decision modules **không đọc** `ctx.directive` để đổi intent (test chỉ chứng minh directive được lưu / stage-tagged scripted module). Xem lại ở **P4/P5**.

## 1e. DEFER (P4+)

- **P4:** ActionController EXECUTE; feature gate R-14 ở controller; INTENT_REJECTED stale; directive→intent coupling.
- **P5:** observe path replay, I-10, F-22; stale-by-tick.
- **P6:** `/ws/advisor`, G-17…G-19; không dựng module C trên live.
- **P7:** ReportGenerator I-06; I-09 JSONL↔WS.

## 2. Khớp SAFETY / D-5 / V-20 (17/12/2026)

| Kiểm tra | Kết quả |
|---|---|
| Live không EXECUTE | Chưa `build_live_runtime` (P6). Replay SUGGEST_ONLY. Sim EXECUTE qua bootstrap sim. |
| Nhóm C trên live | V-20 + G-13: **luôn chặn**, kể cả `riot_approved`+ref+ack. |
| Nhóm C trên sim/replay | V-20: chỉ khi `riot_approved` + `riot_approval_ref` (nhãn **nội bộ offline**, không phải duyệt Riot thật) + `riot_policy_acknowledged`. `dev`/`test`/`sim` YAML dùng cổng này. `base` giữ `study_only` + C=false. |
| Không profile live dùng `riot_approved` để bật C | **Đúng** — live-advisor = `personal_local` + chỉ A/B. |

## 3–8

Giữ các mục lệch TESTING_PLAN / stub / meta_sync / kết luận như trước (feature freeze; P0–P2 đã duyệt).

---

## 9. Đối chiếu P2 — đã duyệt (`134b2f62`)

| # | Hạng mục | Kết quả |
|---|---|---|
| 1–7 | Stale-by-tick, RECORDING latch, ROUND_MILESTONE, STOP latency, hotkey, asserts, low | **Đạt** (nợ còn lại ở §1c) |

---

## 10. Đối chiếu P3 — vòng 1 (`99dcc69`) + vòng 2

### 10.1 Đạt từ vòng 1 (giữ)

R-14 filter; `SCENARIO_MILESTONE_REACHED`; API 409×30; augments/items tests; pool NOOP intent.

### 10.2 Vòng 2 (chưa duyệt `99dcc69`)

| # | Mục | Trạng thái | File:line |
|---|---|---|---|
| 1 | Props NOOP + `_shop_exhausted` không tính `used_shop` | **Đã làm** | `plan.py:216-220`; `test_resources_props.py` |
| 2 | Khôi phục V-20 cũ + env YAML `riot_approved`+ref+ack | **Đã làm** | `policy_rules.py`; `sim`/`test`/`dev.yaml`; CONFIGURATION; safety/config tests |
| 3 | Giải thích C-off vẫn thấy PICK_* / SELECT_AUGMENT | **Giải thích (không sửa)** | xem §10.3 |

### 10.3 C-off: vì sao timeline vẫn có PICK_ITEM_CHOICE / PICK_CAROUSEL / SELECT_AUGMENT?

**Không** phải decision module / scenario (R-14 tắt module ⇒ pipeline không sinh các intent đó).

**Simulator tự áp dụng khi hết thời phase** (`_timeout`):

- `simulator/rules/flow.py:156-171` — hết `ticks_left` ở `CAROUSEL` / `AUGMENT` / `ITEM` → gọi `apply_carousel` / `apply_augment` / `apply_item` với index ngẫu nhiên.
- `simulator/rules/offers.py:60,71,82` — các `apply_*` gọi `note_action(...)` → đếm vào `MatchResult.actions`.

Vậy số liệu action trên timeline/match result vẫn tăng dù advisor không gợi ý (không intent từ DecisionPipeline).

Khi hoàn thành mỗi phase, bổ sung gate vào `HISTORY.md`.
