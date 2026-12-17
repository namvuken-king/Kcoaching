# HISTORY – Lịch sử dự án TFT Automation (Kcoaching)

Nhật ký ngắn các mốc tài liệu, quyết định và triển khai. Chi tiết kỹ thuật xem `CHANGELOG_V2.md`, `OPEN_QUESTIONS.md`, `ROADMAP.md`.

## 2026-12-15 – Khởi tạo repo đích & docs v2.1

- Chọn làm việc trong **Kcoaching** với `docs/` + `code/` mới; v1 giữ tại `d:\Project\tft-automation-docs` (xem `archive/README.md`).
- Đồng bộ **ADVISE_LIMIT** (v2.1): sau `RESULT_RECORDED` trận N → `SESSION_END` ngay; không giữ trạng thái “tắt gợi ý nhưng vẫn quan sát”.
- Đóng **OQ-01** (stack Python 3.12 / pydantic / FastAPI) và **OQ-16** (nhóm feature A/B/C = SAFETY §2.2).
- Quy tắc Cursor: `SAFETY > SPEC`; Live Advisor chỉ đọc; không tái dùng CoachingTFT; một phase ROADMAP mỗi lần; CI/rules ở gốc repo.
- Quyết định người dùng (D-1…D-4): Overwolf SDK là ngoại lệ overlay; `game_config_tool` chỉ `WindowMode`; cấm model/meta CoachingTFT; live không input/memory.

## 2026-12-15 – P0 Skeleton

- Package `tft_automation`: `shared`, `config` (V-01…V-26), `app_logging`, `safety_guard` (+ `FeaturePolicy`), `bootstrap` nhánh simulator, CLI.
- Safety: denylist AST, live read-only, profile × feature matrix; `policy.profile` mặc định `study_only`.
- Gate: unit + safety xanh; coverage cao; ruff/mypy sạch. `import-linter` trên máy local có thể bị WDAC chặn; CI vẫn chạy.

## 2026-12-15 – P1 Data Catalog + Simulator

- `data_catalog`: loader local, validate, aliases VI-EN, `round_schedule`, economy, recipes/effect groups, lớp mùa cũ, `prune_templates`.
- Fixtures: `fixture_mini`, `fixture_alt`. Community Dragon / Data Dragon + sinh template từ icon → `TODO(OQ-06)`.
- `simulator` + `SimulatorAdapter`: luật §7, clock/seed, fault injection; demo `cli.demo_sim_match`.
- Acceptance: trận scripted; determinism theo seed; coverage simulator ≥ 85%.

## 2026-12-15 – P2 State machine + Session

- `session_manager`: bảng transition ARCH §5.1 (drive/observe), tick loop, recovery, đếm trận, `finalize_session`, STOP mọi state (E-04), giới hạn trận (E-06).
- `reporting.ResultRepository`: ghi nguyên tử, idempotent, `results/pending/`.
- `api`: start/stop/status/health + `/ws/state`; `hotkey_listener` listen-only (ngoại lệ denylist).
- `bootstrap.build_simulator_runtime`: gắn simulator + DecisionPipeline stub + ActionController stub (chưa `execute`).
- Recovery F-01…F-04 (+ F-07/08/11/12) qua fake adapter. Coverage `session_manager` ≥ 90%.

## 2026-12-15 – P3 Scenario + Decision modules

- `gameplay_scenario`: YAML + schema; gom mọi lỗi vào `SCENARIO_INVALID`; `directive`; `scenarioIntents` (SURRENDER một lần / `match_id`); milestone. `code/scenarios/default.yaml` khớp `fixture_mini`, không có `surrender_at_stage`.
- `item_management` / `resource_management` / `augment_selection`: thuần, chỉ import `shared`; chiến lược đọc từ scenario (TODO OQ-03, OQ-04 trong `default.yaml` và schema).
- `DecisionPipeline` chọn module theo phase, gộp/dedupe, sắp priority. Pipeline không lọc feature (để P4); `study_only` giữ nguyên, realtime tắt.
- Gate: `pytest -m "unit or safety or benchmark"` **339 passed**, 4 deselected; coverage tổng **93.78%** (ngưỡng 80%). Bốn package P3 **100%** (statement + branch): `gameplay_scenario`, `item_management`, `resource_management`, `augment_selection`. B-02 (10k decide, p95 ≤ 20 ms) nằm trong suite. ruff và mypy sạch.
- `import-linter` / grimp native bị WDAC chặn trên máy này (cùng kiểu `lint-imports` ở P0). Thay bằng `tests/unit/test_decision_imports.py` (AST). `hypothesis` ghim `<6.112` vì 6.112+ kéo `_native` cũng bị WDAC; máy này chạy 6.111.2.

## 2026-12-15 – P4 Action Controller + dashboard khung

- `action_controller`: pipeline MODULE_SPEC §8 (dừng, xung đột, hết hạn, vàng/slot, rate limit, feature gate chỉ `SUGGEST_ONLY`, permit, execute hoặc publish). Constructor ném `SAFETY_VIOLATION` khi `EXECUTE` không có executor hoặc `SUGGEST_ONLY` lại có executor. SURRENDER ở `SUGGEST_ONLY` thành NOTICE `notice.scenario_milestone`. Không import simulator/adapters.
- `advisor_output`: `NullAdvisorOutput`, `LogAdvisorOutput`, `RecordingAdvisorOutput`. `bootstrap.build_simulator_runtime` gắn executor simulator, gate, policy, `NullAdvisorOutput`, mode `EXECUTE`.
- `session_manager`: `submit(intents, state)`; `SURRENDER` `EXECUTED` phát `SURRENDER_TRIGGERED` rồi chuyển `GAME_OVER`. Một kết quả `EXECUTED`/`SUGGESTED` trong cùng batch xóa streak rejection (intent thừa sau hành động thành công không kéo phiên vào RECOVERING). Batch chỉ toàn `REJECTED` vẫn đếm như cũ (F-03).
- `reporting.ReportGenerator`: JSON/MD/HTML khi đóng phiên. Dashboard React+TS tại `code/apps/dashboard` (`src/i18n/vi.json`, Start/STOP, poll `/api/session`, WS `/ws/state`).
- Gate: `pytest -m "unit or safety or integration or e2e or benchmark" --cov=tft_automation --cov-fail-under=80` — **366 passed**, 1 skipped, 3 deselected; coverage tổng **93.85%**. `action_controller` **94%**. ruff và mypy sạch. `study_only` và cờ realtime trong base không bật.
- E-01 (seeds 1..20, accelerated): 20/20 `SURRENDERED` tại `3-5`, placement 8, `LIMIT_REACHED`, không FATAL. Hành động: BUY_CHAMPION 54, PLACE_UNIT 48, PICK_ITEM_CHOICE 20, PICK_CAROUSEL 40, SELECT_AUGMENT 40, EQUIP_ITEM 35, SURRENDER 20, BUY_XP 3. Mỗi trận 2 augment. Có báo cáo json/md/html.
- Lệch so với TESTING_PLAN: E-02 chỉ so `Clock.advance` accelerated và realtime, chưa đo một trận realtime ±10%. E-03 bỏ thêm `session_id`/`match_id` (ULID) bên cạnh timestamp. E-05 soak 100 seed chưa chạy. E-08 dùng mốc `2-1` (có trên lịch `fixture_mini`). E-09: TestClient start/stop/session/ws xanh; spec Playwright có `npm run e2e` và bỏ qua nếu không có `DASHBOARD_URL`. Vitest/Vite không chạy được vì WDAC chặn `rollup.win32-x64-msvc.node`. Chưa mở dashboard trên trình duyệt.
- TODO còn: OQ-03, OQ-04, OQ-06, OQ-08, OQ-09, OQ-15.

## 2026-12-16 – P5 Replay + nhận diện lai

- `game_state_recognition`: layout 1080p (minh họa, TODO OQ-06), NCC template, smoother (weak/null không được promote), stage từ level, ScanPlan, ModelContract FATAL, InferenceWorker (không model thì không dùng). `ReplayAdapter` chỉ đọc: không `execute` / `start_match`. `clip_recorder` tắt mặc định; bật thì cần `privacy.store_frames` (V-22). TODO(OQ-17).
- Dataset thật ≥500 frame **chưa có**. Có format `labels.jsonl`, bộ synthetic `code/datasets/replay/fixture_mini_frames/` (40 PNG: 16 train / 24 test), `code/benchmarks/baseline.json`, CLI `label` và `benchmark-replay`. `nfr05_met=false`.
- Accuracy trên split test synthetic (24 frame) so với `quality.accuracy.*`:

  | Trường | Mục tiêu | Mini test | Lệch số |
  |---|---:|---:|---:|
  | stage_round | 0.99 | 1.00 | 0 |
  | gold_hp_level | 0.98 | 1.00 | 0 |
  | shop_champion | 0.95 | 1.00 | 0 |
  | augment_name | 0.95 | 1.00 | 0 |
  | board_position | 0.95 | 1.00 | 0 |
  | item | 0.90 | 1.00 | 0 |
  | phase (không có key riêng; so với mục tiêu gold_hp_level) | 0.98 | 1.00 | 0 |
  | max_weak_rate | ≤0.10 | 0.00 | 0 |

  Khoảng cách thật: 40 frame synthetic so với ≥500 frame tự gán nhãn. TODO(OQ-06): gán nhãn bằng CLI; TODO(OQ-17): ghi clip local khi bật recorder và `privacy.store_frames`; giữ split test; benchmark lại. Classifier chỉ là bước sau nếu NCC trên ảnh thật còn thấp. Không dùng model/meta bên thứ ba.
- Gate: `pytest -m "unit or safety or integration or e2e or benchmark" --cov=tft_automation --cov-fail-under=80` — **398 passed**, 1 skipped, 3 deselected; coverage tổng **92.12%**. `game_state_recognition` **89%**, `adapters/replay` **83%**, `clip_recorder` **85%**. ruff và mypy sạch. `study_only` và cờ realtime không bật.
- Lệch: WDAC chặn DLL numpy và Pillow; NCC và PNG chạy bằng Python thuần / zlib, và dùng numpy/Pillow khi import được. Template là mẫu hash, không phải icon/glyph; `ocr_engine` giữ cấu hình nhưng chưa đọc chữ. Template mùa cũ vẫn nằm trên đĩa để hit bị đánh weak. Video replay là stub. Smoother công bố giá trị mạnh đầu tiên ngay; đổi giá trị vẫn cần N frame.

## Ghi chú vận hành

| Mục | Trạng thái |
|---|---|
| Push GitHub | Public repo; dulwich khi `git.exe` bị WDAC. P1 duyệt tại `0094a9b` |
| `gh auth` / WDAC | `git.exe` / `lint-imports` native có thể bị WDAC; dùng dulwich + WSL/`ubuntu-latest` |
| Phase tiếp theo | **P0–P4 đã duyệt** (`7eb8c0e`). P5 có code, đang duyệt lại. Feature freeze. |

## 2026-12-16 – D-5 / đóng OQ-11 (docs only)

- Live Advisor **chỉ nhóm A/B**; không xây nhóm C trên live. P6 = `personal_local`. Enum `riot_approved` giữ schema/test, không plan xin duyệt.
- `docs/policy_review.md` = **mẫu** (ngày trống). OQ-09/OQ-15 đóng theo D-5. SAFETY §2.2–§2.3, ROADMAP M6, MODULE/CONFIG/GAMEPLAY/DATA_FLOW/TESTING đồng bộ.
- Code/test P0 (V-20 / feature_matrix): **đã** siết ở mục “D-5 code P0” bên dưới (không còn “chưa sửa”).

## 2026-12-16 – D-5 code P0 + D-6 docs

- **D-5 code:** `policy_rules.py` V-20 — live + bất kỳ cờ C → luôn từ chối; cập nhật `test_feature_matrix` + G-13 (riot_approved+ref+ack+C trên live vẫn chặn).
- **D-6 docs:** SAFETY §2.1 luật bổ sung; `augment_stats_static`; `meta_sync`; `DATA_STORAGE.md`; CHANGELOG v2.2.

## 2026-12-16 – Duyệt D-5 code + chốt D-6 (7 điểm)

- Chốt **G-17…G-19** và **S-23…S-25** (guard+test implement ở P6); chốt **S-26**.
- Chốt `augment_stats_static` nhóm A, mặc định tắt; enum/schema ở P6; chỉ bật khi `policy_review` §6 có ngày.
- Chốt phase `meta_sync`: static sync **ngay sau P1**, aggregator **trước P6**, overlay A ở **P6** (bỏ nhãn ĐỀ XUẤT trên ROADMAP).
- **Chưa** thêm enum/schema / package code `meta_sync` (đúng phase). P1 data vẫn `fixture_mini`; P1 chờ CI xanh trước khi làm static sync.

## 2026-12-16 – CI fix (format, NCC, execute barrier)

- `ruff format` 13 file; gate báo cáo gồm `ruff format --check`.
- NCC: `pytest.approx` + parametrize numpy/pure.
- Safety: `test_readonly_execute_barrier` (replay + live-shaped SUGGEST_ONLY); ghi chú import-linter không tách session→action_controller.
- Docs: TESTING_PLAN / GUIDE `pip install numpy`; `docs/AUDIT_P1_P5.md`.
- mypy overrides `pynput`/`uvicorn`/`onnxruntime`: **giữ** (lazy import thật).

## 2026-12-16 – P1 conditional review fixes (feature freeze)

- Determinism: so khớp toàn bộ MatchResult + state cuối; seed 1..8 phân kỳ; E-03 chạy 20 trận × 2.
- Simulator readings §11.4 confidence=1.0 / weak=false; hypothesis invariants; I-01 9 bước; I-02 surrender đúng 3-5.
- `validate.py` thêm nhánh trùng id / rỗng / round kind / economy; board A–D/1–7 ghi luật cố định MODULE_SPEC §11.4.
- Barrier: bootstrap_simulator reject live + replay; docstring boot thật vs controller tay.

## 2026-12-16 – P1 đã duyệt + đối chiếu P2 (docs only)

- **P1 đã duyệt** (commit `0094a9b`). Kiểm tra độc lập Linux: ruff/format/mypy PASS, lint-imports 8/8, unit+safety 398 passed, full 412 passed/1 skipped, cov 92.66%.
- **P0, P1 đã duyệt**; P2–P5 có code, đang duyệt lại. Feature freeze giữ.
- Đối chiếu P2 (không sửa code): ROADMAP §P2 DoD phần lớn Đạt; test yếu ở transition tự tham chiếu RULES, atomic/idempotent overclaim, thiếu spy RV-02 / OpenAPI / F-22 / RoundMilestone SM. Chi tiết `AUDIT_P1_P5.md`.

## 2026-12-16 – P2 conditional review fixes (feature freeze)

- Stale: budget = `stale_state_seconds` + độ dài phase; test base config (không SHORT) → LIMIT_REACHED; F-04 freeze thật vẫn STATE_STALE.
- Transition: fixture §5.1 độc lập; guard=false + illegal matrix; LIMIT latch qua RESULT_RECORDED; bỏ gán IDLE trực tiếp.
- RV-02: SM emit MATCH_ENDED / ROUND_MILESTONE; spy sole source; POOL_EXHAUSTED = simulator domain log (DATA_FLOW).
- OpenAPI I-07, repository mid-fail/idempotent/pending, STOP live loop (kể cả SESSION_END/ERROR) với latency ≤ config budget.
- E-06 không MATCH_STARTED N+1; E-09 chỉ STOPPED; hotkey/literals từ config; F-22 defer P5/P6; FR-18 SIGINT/`serve` ghi nợ.
- Gate vòng 1: `44a65772` / `57d25178`.

## 2026-12-16 – P2 conditional #2 + P2 đã duyệt

- Stale theo `GameState.tick`; F-04 default ≤ `stale_state_seconds` + 1/tick_rate; 1/3/20 trận LIMIT_REACHED.
- Xóa gán `machine.state = RECORDING`; ROUND_MILESTONE chỉ từ timeline; STOP latency gửi→STOPPED (+ GAME_OVER/RECORDING).
- Hotkey qua `create_app(hotkey_factory=…)`; OpenAPI schema; assert STOPPED; guard=false không skip; finalize STOPPED≠COMPLETED.
- **P2 đã duyệt** (commit `134b2f62`). Linux: ruff/format/mypy PASS, lint-imports 8/8, unit+safety 508, full 522/1 skipped, cov 92.79%. Stale 15.1s; STOP gửi→STOPPED ~1–6ms.
- **P0, P1, P2 đã duyệt**; P3–P5 có code, đang duyệt lại. Feature freeze giữ.

## 2026-12-16 – Đối chiếu P3 (docs only)

- Không sửa code. Checklist ROADMAP §P3 / TESTING_PLAN / MODULE_SPEC / SAFETY D-5/D-6 → `AUDIT_P1_P5.md` mục P3.
- Nợ P2 (không sửa): OpenAPI schema response; ROUND_MILESTONE count vs timeline; stale payload `seconds`; begin_match FATAL untested; stale-by-tick trên replay/live; F-22; SIGINT/`serve`.

## 2026-12-16 – P3 conditional (feature freeze)

- **R-14:** `DecisionPipeline` lọc module theo `enabled_features`; sim/test/dev bật nhóm C; live giữ A/B.
- **RV-02:** SM emit `SCENARIO_MILESTONE_REACHED` 1 lần / milestone / trận.
- **API 409:** phiên nhiều trận; ×30. **Resource:** shop rỗng → `NOOP`/`POOL_EXHAUSTED`.
- Commit `99dcc69` — Linux: lint-imports 8/8; full **1 fail** ổn định (`test_resources_props` NOOP) → **chưa duyệt**.

## 2026-12-17 – P3 vòng 2 (feature freeze) + quyết định V-20

- **V-20 (chủ dự án 17/12/2026):** khôi phục luật cũ — sim/replay bật nhóm C **chỉ** khi `riot_approved` + `riot_approval_ref` (nhãn **nội bộ offline**, không phải duyệt Riot) + `riot_policy_acknowledged`; live **luôn** chặn C (kể cả approved). Rút nới `99dcc69` trong `policy_rules.py`.
- `sim`/`test`/`dev.yaml`: `riot_approved` + ref + ack + C; `base` giữ `study_only` + C=false.
- **`_shop_exhausted`:** chỉ empty/all-None (không tính `used_shop`); props khớp; gắn `pytest.mark.unit` cho 3 file `*_props.py`.
- C-off timeline PICK_*/SELECT_AUGMENT = simulator `_timeout` (`flow.py:156-171` + `offers.py` `note_action`), không phải decision module.
- Commit nội dung `2718484`; tip `300ab35` (xóa file temp).

## 2026-12-17 – P3 đã duyệt + đối chiếu P4 (docs only)

- **P3 đã duyệt** (tip `300ab35`, nội dung `2718484`). Linux: ruff/format/mypy PASS, lint-imports 8/8, unit+safety 517, full 528/1 skipped ×3 exit 0, cov 92.80%, P3+pipeline 100%, Hypothesis 2000 PASS, V-20 11 probe khớp.
- **P0–P3 đã duyệt**; **P4–P5 có code, đang duyệt lại**. Feature freeze giữ.
- Nợ P3 bổ sung L1–L4 → `AUDIT_P1_P5.md` §1d (không sửa code).
- Đối chiếu P4 (không sửa code): ROADMAP §P4 / TESTING_PLAN / MODULE_SPEC §8 / DATA_FLOW / SAFETY D-5 → `AUDIT_P1_P5.md` mục P4. Kết luận: 69 stale mid-batch = **thiết kế**; S-05/I-04 test yếu; E-02/E-05/I-04 thật còn lệch.

## 2026-12-17 – P4 DUYỆT CÓ ĐIỀU KIỆN (audit `fdaa9dd`) — HIGH/MED

- **STOP mid-batch:** re-check STOP/`permit` trước mỗi dispatch; phần còn lại `CANCELLED` (`stopped`).
- **S-05/I-04:** spy/fail-on-call reachable trên SUGGEST path + `build_replay_runtime` thật.
- **Stale mid-batch:** unit trên `SimulatorAdapter` thật; SM không cộng streak; re-plan tick sau. Giữ thiết kế (63 stale + 6 rate-limit).
- **EXECUTE↔simulator-only** guard (controller + `build_simulator_runtime` + `build_replay_runtime`). Live không gửi input.
- **E-02** realtime ±10% (marker `benchmark`); **E-05** soak 100×3 (marker `soak`); params từ fixture.
- Log mọi `CANCELLED`; non-`TftError` → `FAILED`. LOW → Nợ P4.
- Gate local: ruff/format/mypy PASS; lint-imports **8/8**; unit+safety **526** (14 deselected: e2e/benchmark/soak); full (unit|safety|integration|e2e|benchmark) **539** / 1 skipped; cov **92.80%**. E-02 wall/virtual **+1.21%** (~6.4s); E-05 **32.6s** 100/100 LIMIT_REACHED.

## 2026-12-17 – P4 đã duyệt + đối chiếu P5 (docs only)

- **P4 đã duyệt** tại `7eb8c0e`. Linux độc lập: lint-imports 8/8; unit+safety 526; full ×2 539/1 skipped; soak pass; cov 92.8%; probe STOP/guard/CANCELLED/non-TftError đạt.
- Remote: fast-forward **master** → `7eb8c0e`; xoá nhánh `main` lệch; từ giờ chỉ push `master`.
- Nợ P4 bổ sung L-a…L-f → `AUDIT_P1_P5.md` §1e (không sửa code). Sắp lại §1e Nợ P4 / §1f DEFER.
- Đối chiếu P5 (không sửa code): ROADMAP §P5 / MODULE_SPEC / TESTING_PLAN / SAFETY → `AUDIT_P1_P5.md` §12. Kết luận chính: dataset ≥500 + NFR-05 **Chưa**; F-22 watchdog **Chưa**; I-10/I-14/I-15 **Một phần/Chưa**; G-17…G-19 đúng defer P6.

## 2026-12-17 – P5 DUYỆT CÓ ĐIỀU KIỆN (audit `3715a42`) — HIGH/MED

- **Replay session:** skip signature vẫn tăng tick + re-feed smoother; hết dataset → `COMPLETED` + `MatchEndReason.CLIP_END` (không ERROR/RECOVERY_EXHAUSTED).
- **F-22:** `NoValidStateWatchdog` trên observe/`_advance` (`recognition.no_valid_state_seconds`).
- **Smoother:** giá trị đầu cần `confirm_frames`; `_hold` đánh `weak=True`.
- **Tests:** session cả hai playback; tick-stale replay; I-03/I-04/I-10/I-15; V-20 replay; I-14 skip nếu thiếu milestone (Nợ P5).
- **Docs:** AUDIT §12.5 Nợ P5; NFR-05 gap_plan thật; video replay OOS **ĐỀ XUẤT – CHỜ XÁC NHẬN**.
- Gate local: ruff/format/mypy PASS; lint-imports **8/8**; unit+safety **532** (23 deselected: e2e/benchmark/soak/integration); full (unit|safety|integration|e2e|benchmark) **553** / 2 skipped (I-14 milestones Nợ P5; +1); cov **92.99%**.

## 2026-12-17 – P5 CHƯA DUYỆT → vòng sửa #2 (sau `f364b297`)

- **H1:** skip signature chỉ adjacent (không trả raw frame khác khi đụng độ 16×16); giữ `thumbnail_cache`.
- **M1:** frames session: play phase + phase accuracy; fixture `confirm_repeats=confirm_frames` (không hạ ngưỡng).
- **M2:** F-22 reset sau fire; không đếm QUEUEING/LOADING.
- **M3:** I-10 observe session thật + spy + ≥1 suggestion.
- **M4:** CI job `integration`.
- **L6–L9:** compare_state / skip-tick / pytest-timeout / AUDIT:250 (H1).
- Gate local: ruff/format/mypy PASS; lint-imports **8/8**; unit+safety **542** (24 deselected: e2e/benchmark/soak/integration); integration **15** / 1 skipped (I-14); full (unit|safety|integration|e2e|benchmark) **564** / 2 skipped; cov **93.08%**.
- Session probe: frames COMPLETED matches=1 recovery=0 ~2.6s phase_match=1.0; labeled_state COMPLETED matches=1 recovery=0 ~0.8s.

## 2026-12-17 – P5 CHƯA DUYỆT → vòng ngắn cuối (sau `db8b82f`)

- Test/docs/config only (không đổi runtime ngoài `quality.accuracy.phase`).
- F-22: assert khoảng cách ≥ budget giữa các lần NO_VALID_STATE (ĐỎ nếu bỏ reset).
- phase_match: đo từ session observe; all-frames + settled; assert settled ≥ `quality.accuracy.phase`.
- `pytest-timeout` → `signal` (Windows fallback thread); AUDIT/CONFIG/DATA_FLOW.
- Gate local: ruff/format/mypy PASS; lint-imports **8/8**; unit+safety **542** (24 deselected); integration **15**/1 skipped (I-14); full **564**/2 skipped; cov **93.10%**.
- Session frames phase_match: all_frames≈0.51, settled=1.0 (ngưỡng `quality.accuracy.phase`).

Khi hoàn thành mỗi phase, bổ sung một mục ngày + gate (test/coverage) vào tệp này.
