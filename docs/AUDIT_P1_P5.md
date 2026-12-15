# AUDIT_P1_P5 – Rà soát triển khai P1→P5 (16/12/2026)

Audit sau khi đóng băng tính năng (D-5/D-6 docs + V-20). Mục tiêu: ghi lệch so với docs, stub, rủi ro an toàn, và việc cần làm trước P6 / meta_sync. **Không** mở tính năng mới trong audit này.

Commit tham chiếu lúc viết: `4971ab1` (+ commit CI-fix tiếp theo nếu có).

## 1. Tóm tắt

| Phase | Trạng thái code | Gate gần nhất (HISTORY) | Rủi ro chính |
|---|---|---|---|
| P0 | Đủ skeleton + FeaturePolicy | coverage cao | V-20 đã siết D-5 |
| P1 | `data_catalog` + `simulator` | CI xanh; đang duyệt lại P1 có điều kiện | Lệch đã ghi (1–7): (1) determinism/E-03 so khớp MatchResult đầy đủ + seed phân kỳ; (2) sim readings confidence=1/weak=false (§11.4); (3) hypothesis invariants thật; (4) I-01 9 bước / I-02 surrender đúng 3-5; (5) validate.py nhánh trùng/rỗng/kind/economy; (6) board A–D/1–7 = luật cố định MODULE_SPEC; (7) barrier reject replay + docstring boot vs tay. Template = ảnh tổng hợp (`tools/synthesize_templates.py` TODO(OQ-06)), chưa sinh từ icon. Chỉ `fixture_mini`; chưa Data Dragon |
| P2 | session + api + reporting repo | recovery F-xx | — |
| P3 | scenario + 3 decision thuần | 100% 4 package | OQ-03/OQ-04 vẫn TODO |
| P4 | action_controller + dashboard khung | E-01 20 trận | WDAC chặn Vitest/rollup local |
| P5 | recognition + replay + clip_recorder | 398→402 tests, ~92% cov | Dataset synthetic 40 frame; NFR-05 chưa đạt thật |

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
- Static Data Dragon: ngay sau P1 (P1b) khi CI xanh.
- Aggregator TFT API: trước P6.
- Parser Set 19.1+: đọc tài liệu Riot trước khi code.

## 7. Kết luận audit

P1–P5 đủ để simulator + replay research. Live production (P6) và meta_sync chưa mở. CI phải xanh (ruff check **+ format --check**, mypy, lint-imports, unit/safety) trước bước static sync.

## 8. Việc tiếp theo (không làm trong commit CI-fix trừ khi được giao)

1. CI xanh trên `master`.
2. Static `meta_sync` (sau P1) theo ROADMAP D-6.
3. P6 live A/B + G-17…G-19 / S-23…S-26.
