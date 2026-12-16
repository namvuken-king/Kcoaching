# AUDIT_P1_P5 – Rà soát triển khai P1→P5 (16/12/2026)

Audit sau khi đóng băng tính năng (D-5/D-6 docs + V-20). Mục tiêu: ghi lệch so với docs, stub, rủi ro an toàn, và việc cần làm trước P6 / meta_sync. **Không** mở tính năng mới ngoài phạm vi duyệt có điều kiện.

Commit tham chiếu: P1 duyệt `0094a9b`; P2 duyệt `134b2f62`; đối chiếu P3 docs-only (commit sau).

## 1. Tóm tắt

| Phase | Trạng thái code | Gate / duyệt | Rủi ro chính |
|---|---|---|---|
| P0 | Đủ skeleton + FeaturePolicy | **Đã duyệt** | V-20 đã siết D-5 |
| P1 | `data_catalog` + `simulator` | **Đã duyệt** (`0094a9b`) | Nợ nhẹ bên dưới |
| P2 | session + api + reporting repo | **Đã duyệt** (`134b2f62`) | Nợ P2 bên dưới (không sửa ngay) |
| P3 | scenario + 3 decision thuần | Có code, **đang đối chiếu** | `enabled_features` không lọc; OQ-03/04; SM chưa emit `SCENARIO_MILESTONE_REACHED` |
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
- **POOL_EXHAUSTED:** domain log simulator (`simulator/rules/shop.py`); lifecycle/Diagnostic vẫn thuộc SM theo DATA_FLOW §3.

## 1d. DEFER (P4+)

- **P4:** ActionController EXECUTE trong runtime sim; `/ws/state` streaming; stop giữa intent (`controller.py:197-218`); feature gate R-14 đầy đủ ở controller.
- **P5:** observe path replay, I-10, F-22 watchdog; stale-by-tick trên observe.
- **P6:** `/ws/advisor`, `HEALTH_SUMMARY`, F-22 live; G-17/G-18/G-19.
- **P7:** ReportGenerator siết I-06 INCOMPLETE; I-09 JSONL↔WS.

## 2. Khớp SAFETY / D-5

| Kiểm tra | Kết quả |
|---|---|
| Live không EXECUTE | Chưa `build_live_runtime` (P6). Replay SUGGEST_ONLY. Sim EXECUTE qua bootstrap sim. |
| Nhóm C trên live | V-20 + G-13 (schema/startup). Pipeline vẫn dựng 3 module C nếu catalog/scenario có — gate thực ở ActionController (P4) / không dựng live pipeline (P6 R-14). |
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

## 10. Đối chiếu P3 — docs only (không sửa code)

Nguồn: ROADMAP §P3, TESTING_PLAN (gameplay_scenario / item / resource / augment / B-02), MODULE_SPEC §4–7 + DecisionPipeline R-14, SAFETY D-5/D-6.

### 10.1 Checklist DoD

| Hạng mục | Kết quả | Evidence | Ghi chú |
|---|---|---|---|
| `gameplay_scenario` loader + schema + validate catalog | **Đạt** | `gameplay_scenario/loader.py`, `schema.py`; `tests/unit/gameplay_scenario/test_load.py` | `scenarios/default.yaml` load được; gom lỗi `SCENARIO_INVALID` |
| directive + milestones | **Một phần** | `engine.py:61-77`; `test_directive.py:18-26` | Directive có `milestones_reached`; **SM chưa emit** `SCENARIO_MILESTONE_REACHED` (chỉ có enum ở `event_types.py:19`) |
| `scenarioIntents` SURRENDER (1 lần / mốc / `canSurrender=false` / null) | **Đạt** | `engine.py:79-106`; `test_directive.py:30-58` | Đúng TESTING_PLAN |
| `item_management` (MODULE_SPEC §5) | **Đạt** (OQ-03) | `item_management/module.py`; `test_items.py`, `test_items_props.py` | Luật illustrative TODO(OQ-03); đọc túi scenario |
| `resource_management` (MODULE_SPEC §6) | **Đạt** (OQ-03) | `resource_management/plan.py:1-4`, `module.py`; props `Σcost≤gold` | TODO(OQ-03); ngưỡng từ scenario/catalog |
| `augment_selection` (MODULE_SPEC §7) | **Đạt** (OQ-04) | `augment_selection/module.py:1-3`; `test_augments.py` | TODO(OQ-04) công thức điểm illustrative |
| `DecisionPipeline` phase / merge / dedupe | **Đạt** | `pipeline.py:59-89`, `_modules_for` `:105-115`, `_merge` `:118-128`; `test_pipeline.py` | Item+Resource ở PLANNING/CAROUSEL; Augment ở AUGMENT_SELECT |
| `enabled_features` lọc module (R-14 / MODULE_SPEC §11.9) | **Chưa** | `pipeline.py:34-43`, `:52`, `:85-88` — lưu `enabled_features` nhưng **không** lọc; luôn `_default_modules()` | Comment đẩy gate sang ActionController (P4). Bootstrap sim/replay vẫn gắn đủ 3 module (`runtime.py:127-135`, `replay.py:180-188`) |
| 3 decision chỉ import `shared` | **Đạt** | `tests/unit/test_decision_imports.py`; import-linter “Decision modules stay pure” (`pyproject.toml:159-174`) | AST + forbidden contracts |
| B-02 p95 ≤ `quality.decision_p95_ms` | **Đạt** | `tests/benchmark/test_decision_b02.py:20-45` | 10⁴ calls; limit từ config |
| Coverage core ≥90% (ROADMAP) | **Một phần** | Gate tổng ~92%; **không** thấy báo cáo riêng ≥90% từng package P3 trong HISTORY/AUDIT lần này | Cần đo `--cov=…item_management`… khi duyệt có điều kiện |
| OQ-03 / OQ-04 qua scenario, không hardcode chiến lược | **Một phần** | Schema/module có TODO; weights/economy từ YAML | Thuật toán vẫn cố định trong code (đúng “illustrative”); đổi chiến lược = đổi scenario **trong khung công thức hiện tại** |
| D-5: nhóm C chỉ sim/replay, không live | **Một phần** | Không có `build_live_runtime`; V-20/G-13 chặn C trên live adapter | Replay vẫn dựng full DecisionPipeline C (`replay.py:171-188`) — RESEARCH OK; live P6 phải **không dựng** module C (R-14) |
| G-17 / G-18 / G-19 | **Đạt (N/A P3)** | Không field Legend WR / scouting / MMR trong decision packages | Implement guard+test ở **P6** |

### 10.2 Chất lượng test (vấn đề)

| Vấn đề | File:line | Mức |
|---|---|---|
| Tên `test_bootstrap_builds_a_live_pipeline` nhưng dùng `boot()` simulator/SHORT, không phải live | `tests/unit/session_manager/test_pipeline.py:168-178` | Medium |
| `priority == 100`, `expires_tick == … + 5` hardcode thay vì đọc `DEFAULT_INTENT_PRIORITY` / `action.intent_ttl_ticks` | `test_directive.py:40-41`; tương tự `test_items.py:32-33`, `test_resources.py:52`, `test_augments.py:49`, `decision_factory.py:109` (`ttl: int = 5`) | Medium |
| `enabled_features` không có test chứng minh tắt cờ ⇒ không gọi module | (thiếu) vs `pipeline.py:43` | High |
| Không test SM emit `SCENARIO_MILESTONE_REACHED` từ `milestones_reached` | (thiếu) vs MODULE_SPEC §9 / DATA_FLOW §3 | High |
| Property tests dùng `mini_scenario`/`fixture_mini`, chưa thử matrix với **base config + default.yaml** đầy đủ phase dài (ngoài B-02/unit thuần) | `tests/decision_factory.py`; props modules | Low |
| `test_intent_keys_cover_every_action` kiểm uniqueness key, không phải hành vi pipeline thật | `test_pipeline.py:132-165` | Low |
| `test_stub_pipeline_still_returns_nothing`: `DecisionPipeline(())` gán `enabled_features=()` nhưng `modules=None` → vẫn `_default_modules()`; empty intents do thiếu catalog/scenario (`pipeline.py:64-66`), **không** chứng minh lọc feature | `test_pipeline.py:55-60` | High |
| `test_non_numeric_weights_score_as_zero`: 1 offer → `index==0` luôn; weights không chứng minh đổi hạng | `test_augments.py:71-93` | Medium |
| `...unwanted_recipes_stay_out` nửa sau chỉ assert type với 1 option carousel | `test_items.py:148-173` | Medium |
| Resource TESTING_PLAN “pool cạn → NOOP” thiếu dưới `tests/unit/resource_management/` | (thiếu) | Medium |
| Props resource: `spent ≤ gold` nhưng không property-assert `min_gold_reserve` / lãi (unit riêng có) | `test_resources_props.py:46-61` | Low |
| Import-linter “Decision modules stay pure” cấm subset package, không bằng AST “chỉ shared”; AST = `test_decision_imports.py` | `pyproject.toml:159-174` | Low |
| `pipeline.run(state, directive)` bỏ directive caller khi đã load scenario (luôn rebuild) | `pipeline.py:64-68` | Medium |
| Không thấy assert tự so với chính fixture RULES kiểu P2; decision tests nhìn chung so với hành vi mong đợi | — | OK |

Bổ sung từ rà soát độc lập ([P3 modules](a377596e-28b9-4aad-8f73-c84aa9e4756e), [P3 MODULE_SPEC](8c75cce7-8a40-4f98-ae67-525616192615)).

### 10.3 Vượt scope P3 → defer P4+

| Mục | Defer |
|---|---|
| Feature gate hủy intent / `FEATURE_DISABLED_BY_POLICY` | **P4** ActionController |
| Không dựng DecisionPipeline C trên live (`personal_local`) | **P6** bootstrap R-14 |
| EXECUTE + E-01 với decision thật end-to-end siết | **P4** (đã có I-01/E-01 một phần) |
| G-17…G-19 / S-23…S-25 | **P6** |
| F-22, stale-by-tick observe | **P5** |
| Đóng OQ-03/OQ-04 chiến lược “chốt” | Ngoài freeze; giữ TODO + scenario-driven |

### 10.4 Đề xuất sửa (khi được duyệt có điều kiện)

**High**

1. `DecisionPipeline`: lọc module theo `enabled_features` (map `AUGMENT_HINT`→Augment, `ITEM_CRAFT`/`CAROUSEL`/`ITEM_SELECT`→Item, `ECONOMY_HINT`/`BOARD_HINT`→Resource — đúng bảng feature); test tắt từng cờ.
2. Session Manager: emit `SCENARIO_MILESTONE_REACHED` từ `directive.milestones_reached` (RV-02); spy test.
3. (Nợ P2 đã ghi) siết OpenAPI schema / ROUND_MILESTONE count / stale `seconds` / begin_match FATAL test — **không** gộp vào P3 trừ khi duyệt chung.

**Medium**

4. Đổi tên / tách `test_bootstrap_builds_a_live_pipeline` và `test_stub_pipeline_still_returns_nothing` (không overclaim feature filter / live).
5. Literal TTL/priority trong test decision/scenario → đọc config / `DEFAULT_INTENT_PRIORITY`.
6. Báo cáo coverage riêng 4 package P3 ≥ `quality.coverage_core` (ROADMAP 90% vs `fail_under` 80% global).
7. Siết `test_non_numeric_weights` (≥2 offers); `unwanted_recipes` thật sự loại recipe; thêm pool-cạn→NOOP nếu thuộc P3.
8. Document / align `run(..., directive=)` — rebuild từ scenario vs chấp nhận directive ngoài.

**Low**

9. Thêm 1–2 case decision với config mặc định (không chỉ `mini_scenario`) cho regression OQ.
10. Document rõ R-14: lọc module ở pipeline/bootstrap vs gate publish ở ActionController — comment `pipeline.py:22-23` mâu thuẫn MODULE_SPEC §11.9.
11. Props: reserve/interest; siết import-linter cho khớp AST allowlist.
