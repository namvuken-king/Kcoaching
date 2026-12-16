# AUDIT_P1_P5 – Rà soát triển khai P1→P5 (16/12/2026)

Audit sau khi đóng băng tính năng (D-5/D-6 docs + V-20). Mục tiêu: ghi lệch so với docs, stub, rủi ro an toàn, và việc cần làm trước P6 / meta_sync. **Không** mở tính năng mới ngoài phạm vi duyệt có điều kiện.

Commit tham chiếu: P1 duyệt `0094a9b`; audit docs `2761f1e`; P2 conditional fix (commit sau).

## 1. Tóm tắt

| Phase | Trạng thái code | Gate / duyệt | Rủi ro chính |
|---|---|---|---|
| P0 | Đủ skeleton + FeaturePolicy | **Đã duyệt** | V-20 đã siết D-5 |
| P1 | `data_catalog` + `simulator` | **Đã duyệt** (`0094a9b`) | Nợ nhẹ bên dưới |
| P2 | session + api + reporting repo | **Đang duyệt có điều kiện** (fix stale/transition/RV-02/OpenAPI/STOP…) | Defer P3–P7 bên dưới |
| P3 | scenario + 3 decision thuần | Có code, chờ duyệt | OQ-03/OQ-04; pipeline mặc định gắn decision |
| P4 | action_controller + dashboard khung | Có code, chờ duyệt | EXECUTE trong sim runtime |
| P5 | recognition + replay + clip_recorder | Có code, chờ duyệt | F-22 watchdog; dataset 40 frame |

## 1b. Nợ P1 (không sửa ngay)

- I-01 (`tests/integration/test_simulator_actions.py:46-67`): kiểm riêng từng bước (readings; EQUIP_ITEM; phân biệt MATCH_ENDED / RESULT_RECORDED).
- Hypothesis (`tests/unit/simulator/test_match.py:193-253`): `derandomize=True`.

## 1c. Nợ / ghi chú P2 (sau fix có điều kiện)

- **FR-18 SIGINT → STOP + CLI entry `serve` API:** chưa thêm entry point CLI; ghi nợ — làm sau hoặc P7.
- **POOL_EXHAUSTED:** giữ emit domain log trong `simulator/rules/shop.py` (không phải lifecycle RV-02). Lifecycle/Diagnostic `POOL_EXHAUSTED` vẫn thuộc Session Manager theo DATA_FLOW §3 — đã chú thích trong DATA_FLOW.
- **F-22:** watchdog S/R → **P5**; live (cảnh báo, ẩn gợi ý) → **P6** (ROADMAP + TESTING_PLAN).

## 1d. DEFER (không sửa trong P2 conditional)

- **P3:** decision modules là pipeline mặc định; `enabled_features` chưa lọc module (`pipeline.py:43`).
- **P4:** ActionController EXECUTE trong runtime sim; `/ws/state` streaming; kiểm stop giữa intent (`controller.py:197-218`) trừ khi chặn đo latency STOP.
- **P5:** observe path replay, I-10, F-22 watchdog.
- **P6:** `/ws/advisor`, `HEALTH_SUMMARY`, F-22 live.
- **P7:** ReportGenerator siết I-06 INCOMPLETE; I-09 JSONL↔WS.

## 2. Khớp SAFETY / D-5

| Kiểm tra | Kết quả |
|---|---|
| Live không EXECUTE | Chưa `build_live_runtime` (P6). Replay SUGGEST_ONLY. Sim EXECUTE qua bootstrap sim. |
| Nhóm C trên live | V-20 + G-13 |
| session → action_controller | Được phép (sim + observe); barrier test |

## 3–8

Giữ các mục lệch TESTING_PLAN / stub / meta_sync / kết luận như trước (feature freeze; P0–P1 đã duyệt).

---

## 9. Đối chiếu P2 — cập nhật sau fix có điều kiện

| # | Hạng mục | Sau fix |
|---|---|---|
| 1 | Stale vs phase length | **Đạt** — budget = `stale_state_seconds` + độ dài phase; test base config không SHORT |
| 2 | Transition vs §5.1 fixture | **Đạt** — `arch_5_1_fixture.py` độc lập; guard=false + illegal matrix |
| 3 | RV-02 sole emitter + MATCH_ENDED / ROUND_MILESTONE | **Đạt** — SM emit; spy test; POOL_EXHAUSTED = simulator domain log |
| 4 | OpenAPI I-07 | **Đạt** — contract REST + route `/ws/state`; STOP idempotent; 409 start lần 2 |
| 5 | Repository atomic/idempotent/pending | **Đạt** — mid-replace, khác payload cùng id, pending path |
| 6 | STOP live loop + SESSION_END/ERROR | **Đạt** — không adopt; latency ≤ `stop_latency_budget_ms` |
| 7 | F-22 | **Defer P5/P6** (ghi ROADMAP/TESTING) |
| 8–11 | E-06 / E-09 / API hotkey / literals | **Đạt** |
| 12–14 | Event order (một phần), docstring, FR-18 | Docstring OK; FR-18 nợ; event order cải thiện trong I-01/E-06 |
