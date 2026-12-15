# CURSOR_IMPLEMENTATION_GUIDE – Hướng dẫn giao việc cho Cursor

Tài liệu này dành cho **Cursor (AI coding agent)** và người điều phối. Nó cho biết: cấu trúc repo, quy ước, luật bắt buộc, và **prompt copy-paste cho từng phase** của [ROADMAP.md](ROADMAP.md). Tech stack dưới đây là **ĐỀ XUẤT – CHỜ XÁC NHẬN (OQ-01: khuyến nghị Python core + React đã gửi, chờ xác nhận cuối)**; nếu đổi sang NestJS/TypeScript (khả thi cho nhận diện dựa model nhỏ – R-17; dùng `onnxruntime-node` + worker/utility process, không dùng `tesseract.js` trên đường nóng), giữ nguyên module, hợp đồng và luật — chỉ thay công cụ tương ứng.

> **v2**: bộ tài liệu đã hợp nhất nghiên cứu CoachingTFT (R-01…R-17) và quyết định người dùng 15/12/2026 (CHANGELOG_V2.md). Điểm khác v1 mà Cursor phải nhớ: `policy_profile` + cờ tính năng (mặc định realtime **tắt**), nhận diện lai + `FieldReading`, `window_locator`, `clip_recorder`, backend overlay `window|overwolf`, `GepStateSource` tuỳ chọn, `game_config_tool` tách riêng, i18n tiếng Việt.

## 1. Cách dùng
1. Đặt bộ tài liệu vào `docs/` của repo (hoặc đính kèm làm context).
2. Làm **đúng một phase mỗi lần**, theo thứ tự P0 → P7. Không sang phase sau khi phase trước chưa đạt Definition of Done (§7).
3. Mỗi phase: dán prompt tương ứng (§6) vào Cursor; Cursor đọc các tài liệu được liệt kê **trước khi viết code**.
4. Sau mỗi phase: chạy checklist TESTING_PLAN §13 phần liên quan; cập nhật tài liệu nếu thực tế khác. Local: `pip install -e ".[dev]"` rồi `pip install "numpy>=1.26"` (khớp CI); gate gồm `ruff check` **và** `ruff format --check`, mypy, lint-imports, pytest.
5. Khi gặp điểm chưa xác nhận (OQ-xx): triển khai **qua config/scenario với mặc định đã ghi**, thêm `TODO(OQ-xx)`, **không tự quyết âm thầm** — báo trong phần "Báo cáo cuối" của phase.

## 2. Tài liệu cần đọc theo phase

| Phase | Bắt buộc đọc |
|---|---|
| Mọi phase | README, SAFETY_AND_AUTHORIZATION, §4–§5 của tài liệu này |
| P0 | MODULE_SPECIFICATION §1–2, §10–§12; CONFIGURATION; DATA_FLOW §2–§3; SAFETY §2.2, §3–§4; TESTING_PLAN §2, §10, §10.1 |
| P1 | SYSTEM_ARCHITECTURE §4, §7; CONFIGURATION (simulator.*, data_catalog.*); DATA_FLOW §2; MODULE_SPEC §11.3–§11.4 |
| P2 | SYSTEM_ARCHITECTURE §5, §6, §8; GAMEPLAY_WORKFLOW; MODULE_SPEC §9, §11.8 |
| P3 | MODULE_SPEC §4–§7; GAMEPLAY_WORKFLOW §4–§6; CONFIGURATION §7 |
| P4 | MODULE_SPEC §8, §11.9; DATA_FLOW §5–§6; TESTING_PLAN §5 |
| P5 | MODULE_SPEC §3, §11.5, §11.11; TESTING_PLAN §7; DATA_FLOW §2.1, §7; CONFIGURATION §3 (recognition.*), §8; SYSTEM_ARCHITECTURE §9, §13 |
| P6 | SAFETY (toàn bộ, đặc biệt §2, §4, §7); MODULE_SPEC §11.6–§11.7, §11.10, §11.12–§11.13; DATA_FLOW §8–§9; TESTING_PLAN §10, §10.1 |
| P7 | MODULE_SPEC §10.1–§10.2; TESTING_PLAN §8–§9, §12–§14; QA_REPORT; CHANGELOG_V2 |

## 3. Cấu trúc repo (monorepo) – RV-01

Mã nguồn nằm dưới `code/` (tài liệu ở `docs/` ngang hàng). Mọi đường dẫn `config/`, `data/`, `datasets/`, `logs/`, `results/`, `reports/`, `layouts/`, `scenarios/` trong tài liệu là **tương đối `code/`**; package Python tính từ `code/apps/backend/src/tft_automation/`.

```text
tft-automation/                   # repo gốc (vd. Kcoaching)
├─ README.md
├─ docs/                          # bộ tài liệu v2 + policy_review.md + research/
├─ .cursor/rules/*.mdc            # luật cho Cursor (§9) — ở gốc repo (v2.1)
├─ .github/workflows/ci.yml       # CI: working-directory: code (hoặc code/apps/backend) — ở gốc repo (v2.1)
└─ code/
   ├─ config/                     # base.yaml, dev.yaml, test.yaml, sim.yaml, live-advisor.yaml
   │  └─ input_injection_denylist.txt
   ├─ scenarios/default.yaml
   ├─ layouts/                    # <WxH>_<locale>.yaml (nền chuẩn 1080p – R-03)
   ├─ data/
   │  ├─ templates/<tft_set>/     # template sinh từ icon catalog (R-09/R-10)
   │  ├─ models/<tft_set>/        # ONNX tự huấn luyện + model_contract.json
   │  ├─ anchors/                 # anchor học được
   │  ├─ catalog_cache/<tft_set>/ + catalog_aliases.yaml
   │  └─ game_cfg_backups/        # chỉ do game_config_tool tạo
   ├─ datasets/
   │  ├─ replay/                  # clip + labels.jsonl (KHÔNG commit dữ liệu lớn/nhạy cảm)
   │  └─ recordings/              # clip_recorder opt-in
   ├─ benchmarks/baseline.json
   ├─ apps/
   │  ├─ backend/
   │  │  ├─ pyproject.toml        # ruff, mypy, import-linter contracts, pytest markers
   │  │  ├─ src/tft_automation/
   │  │  │  ├─ shared/            # models, contracts, errors, constants (FieldReading, FeaturePolicy types, ScanPlan, interfaces)
   │  │  │  ├─ config/
   │  │  │  ├─ app_logging/       # sinks/, health/, crash/
   │  │  │  ├─ safety_guard/      # + feature_policy/
   │  │  │  ├─ data_catalog/
   │  │  │  ├─ window_locator/    # allowlist riêng, 4 hàm đọc (R-15)
   │  │  │  ├─ game_config_tool/  # entry point tft-gamecfg; KHÔNG được import bởi module khác (G-16)
   │  │  │  ├─ simulator/         # engine/, rules/, adapter.py
   │  │  │  ├─ adapters/replay/
   │  │  │  ├─ adapters/live_advisor/   # allowlist imports (SAFETY §5)
   │  │  │  ├─ adapters/gep/            # tuỳ chọn, chỉ đọc (OQ-02b)
   │  │  │  ├─ advisor_output/
   │  │  │  ├─ game_state_recognition/  # layout/, scheduler/, readers/, smoother/, worker/, evaluator/
   │  │  │  ├─ gameplay_scenario/
   │  │  │  ├─ item_management/
   │  │  │  ├─ resource_management/
   │  │  │  ├─ augment_selection/
   │  │  │  ├─ reporting/         # repository/, generators/, timeline/
   │  │  │  ├─ clip_recorder/     # opt-in (R-13)
   │  │  │  ├─ action_controller/
   │  │  │  ├─ session_manager/   # state_machine/, pipeline/, recovery/, tick_loop/
   │  │  │  ├─ api/               # rest/, ws/, ingest/, hotkey_listener.py
   │  │  │  ├─ bootstrap/         # composition root
   │  │  │  └─ cli/               # run-session, benchmark, label tools
   │  │  └─ tests/{unit,integration,e2e,safety,benchmark,fixtures}/
   │  ├─ dashboard/               # React + TypeScript + Vite
   │  │  └─ src/{features/{session,state,suggestions,logs,reports,health},api/,generated-types/,i18n/vi.json}
   │  ├─ overlay/                 # backend overlay "window" (Electron/Tauri; contextIsolation:true) – mặc định
   │  └─ overlay_overwolf/        # backend "overwolf" (ow-electron/SDK) – TUỲ CHỌN, cần phê duyệt (V-24)
   ├─ packages/schemas/           # JSON Schema sinh từ pydantic → type TS
   └─ tools/                      # script phụ trợ (sinh template từ icon, prune theo set)
```

Ánh xạ package ↔ ID module: MODULE_SPECIFICATION §1. Thư mục con trong module (vd `readers/`) là cách **chia nhỏ file**, mỗi file ≤ 400 dòng.

## 4. Quy ước code
- Chữ ký trong tài liệu dùng camelCase (kiểu TS); mã Python dùng snake_case tương ứng; **tên module/key/state/event/error giữ nguyên**.
- **Python 3.12**, type hints đầy đủ, `mypy --strict`, `ruff` (lint + format). Model dùng **pydantic v2**, `frozen=True`.
- **TypeScript strict** cho frontend; không `any`; type sinh từ schema backend.
- Tên module/state/event/error/config key: **đúng như tài liệu** (không đổi tên, không viết tắt khác). Đổi tên = sửa tài liệu trong cùng PR.
- Lỗi: luôn ném `TftError(code, cls, context)` với `ErrorCode` chuẩn; không `except Exception: pass`.
- Thời gian/ngẫu nhiên: trong `simulator` và decision chỉ dùng `Clock`/`Rng` được tiêm; không `time.time()`/`random` toàn cục.
- Logging: chỉ qua `EventLogger`; không `print`.
- Async: tick loop và API dùng `asyncio`; code CPU-bound chạy executor; vòng lặp nào cũng kiểm tra `StopSignal`.
- Commit nhỏ, message dạng `feat(module): …` / `test(module): …`; PR theo phase (hoặc theo module trong phase lớn).
- Docstring ngắn nêu trách nhiệm + tham chiếu FR/NFR liên quan.

## 5. Luật bắt buộc cho Cursor (không được vi phạm)

1. **Không dồn mọi thứ vào một file.** Mỗi module một package; mỗi file ≤ 400 dòng; một lớp/một trách nhiệm chính mỗi file.
2. **Không hardcode** tham số có thể cấu hình (ngưỡng, thời gian, toạ độ, hệ số, danh sách tướng/item/augment, mốc stage). Chúng nằm trong config/scenario/catalog/layout.
3. **Luôn thêm test** cùng code (unit; integration nếu chạm biên module). PR không có test = chưa xong.
4. **KHÔNG BAO GIỜ thêm input injection hoặc bất kỳ cơ chế điều khiển game thật vào Live Advisor hay bất kỳ nơi nào** (chuột/bàn phím/tin nhắn cửa sổ/đọc-ghi bộ nhớ/**DLL injection hay hook tự viết**/chặn gói tin/né anti-cheat/giấu bot/cày phần thưởng). Không thêm cờ, plugin, "debug mode" để làm điều đó. **Hai ngoại lệ có kiểm soát (quyết định 15/12/2026)**: (a) backend overlay/GEP *qua nền tảng Overwolf chính thức*, chỉ trong `code/apps/overlay_overwolf` + `adapters/gep`, tắt mặc định, cần V-24/V-25; (b) tiện ích `game_config_tool` (chỉ `WindowMode`, chỉ khi game tắt, sao lưu + xác nhận + log + khôi phục), không được import từ đâu khác. Nếu một yêu cầu dường như đòi hỏi thêm gì ngoài hai ngoại lệ → **dừng và báo**.
5. **Không thêm method `execute`/`startMatch` vào `LiveAdvisorAdapter` hoặc `ReplayAdapter`.** Chỉ `SimulatorAdapter` implement `ExecutableAdapter`.
6. **Decision modules thuần**: `item_management`, `resource_management`, `augment_selection` chỉ import `shared`; không I/O, không đồng hồ/ngẫu nhiên toàn cục; deterministic.
7. **Action Controller là nơi duy nhất** gọi `execute` hoặc `AdvisorOutput.publish` cho intent.
8. **Tôn trọng thứ tự tầng** (MODULE_SPEC §12); không import ngược; không tạo vòng. Chạy `import-linter` trước khi xong.
9. **Không skip/xfail/nới** bất kỳ test safety (S-01…S-14, S-16…S-22); không sửa denylist/allowlist, bảng `policy_profile` × cờ, hay cờ mặc định trừ PR `safety-change` được duyệt.
10. **Không thêm tính năng ngoài FR** trong PROJECT_SPEC. Ý tưởng mới → ghi vào `docs/PROPOSALS.md` (nhãn ĐỀ XUẤT), không tự cài.
11. **"Không đoán"**: recognition/decision gặp dữ liệu không chắc → `null`/`NOOP` + log, không bịa giá trị.
12. **Không commit** ảnh/video ghi hình, dữ liệu cá nhân, token/secret; dataset để ngoài git (hoặc git-lfs có kiểm duyệt).
13. **Không kết luận tính khả thi trên game thật từ kết quả simulator**; báo cáo luôn ghi mode.
14. Một phase mỗi lần; **không** làm trước phase sau.
15. **Chính sách mặc định (R-01, R-14)**: mặc định `policy.profile=study_only`, mọi cờ realtime = false; không dựng/chạy feature bị tắt; không tạo đường nào bật cờ ngoài config đã validate (V-18…V-20).
16. **Không dùng lại model, mã, dữ liệu meta của CoachingTFT hay bên thứ ba** (bản quyền – quyết định 15/12/2026); model/template/dataset tự tạo từ nguồn công khai (Community Dragon/Data Dragon) và dữ liệu tự gán nhãn (R-10).
17. **Không telemetry**, không ping/ID cài đặt; UI overlay `contextIsolation:true`, `nodeIntegration:false` (R-16).
18. **Không chuỗi tiếng Việt cứng trong backend**: phát `message_key` + `params`; UI render `vi.json` (RV-08).
19. **Session Manager là chủ duy nhất của transition + event chuyển trạng thái** (RV-02); module thuần không phát event.

## 6. Prompt cho từng phase (copy–paste)

> Mẫu chung: mỗi prompt bắt đầu bằng ngữ cảnh + danh sách tài liệu cần đọc; kết thúc bằng Definition of Done và yêu cầu báo cáo cuối.

### P0 – Skeleton, config, logging, safety nền
```text
Bạn là kỹ sư backend triển khai dự án "TFT Automation". Làm PHASE P0 (xem docs/ROADMAP.md).
ĐỌC TRƯỚC (bắt buộc): docs/README.md, docs/SAFETY_AND_AUTHORIZATION.md, docs/CURSOR_IMPLEMENTATION_GUIDE.md §3–§5,
docs/MODULE_SPECIFICATION.md §1–§2 và §10–§12, docs/CONFIGURATION.md, docs/DATA_FLOW.md §2–§3, docs/SAFETY_AND_AUTHORIZATION.md §2.2, §3–§4, docs/TESTING_PLAN.md §2, §10 và §10.1.

NHIỆM VỤ (theo thứ tự):
1. Tạo monorepo theo CURSOR_IMPLEMENTATION_GUIDE §3 (mã dưới code/; chỉ thư mục/khung cần cho P0). Thiết lập pyproject, ruff, mypy --strict, pytest (markers: unit, integration, e2e, safety, benchmark), import-linter với contract "layers" và "forbidden" đúng bảng ở MODULE_SPECIFICATION §12, pre-commit, CI.
2. Package shared: mọi model ở DATA_FLOW §2 (pydantic v2, frozen; schema_version=2; FieldReading, Suggestion.feature/message_key, MatchResult.timeline, enum match_end_reason/session_end_reason), ErrorCode/TftError, EventType (gồm GEP_*, GAME_CONFIG_*), interface GameSource/ExecutableAdapter/ReadOnlyAdapter/AdvisorOutput/CatalogReader/DecisionModule/DecisionContext, hàm so sánh StageLabel theo số, hash state, hằng an toàn (DRIVE_ENABLED_LIVE=false, LIVE_HAS_EXECUTE=false), interface StateIngest (GEP) và ScanPlan.
3. Package config: loader (base.yaml → <env>.yaml → TFTA__ env var → --set), schema pydantic cho TOÀN BỘ key trong CONFIGURATION §6 (gồm policy.*, advisor.features.*, quality.*, overlay.*, game_config_tool.*), validate V-01…V-26 (V-18…V-20 policy/cờ; V-24…V-26 Overwolf/GEP/game_config_tool: chỉ cần chặn đúng, thành phần thật làm ở P6), config_hash, file config/*.yaml đúng §3–§4.
4. Package app_logging: EventLogger, JsonlFileSink, ConsoleSink, InMemorySink, xoay vòng, redact, lỗi sink không làm sập.
5. Package safety_guard: StopSignal (thread-safe, idempotent), requestStop, checkRunLimit, SafetyGate, **FeaturePolicy (immutable sau load; bootstrap không dựng feature tắt)**, assertStartup với G-01, G-02, G-09, G-10, G-11, G-13 (các G còn lại để P6).
6. config/input_injection_denylist.txt theo SAFETY §5 và test an toàn S-02, S-07.
RÀNG BUỘC: không file > 400 dòng; không hardcode tham số cấu hình được; không import ngược tầng; không thêm tính năng ngoài tài liệu.
TEST BẮT BUỘC: unit cho từng package (coverage ≥ 90% cho 4 module), V-01…V-26 mỗi quy tắc một case đúng + một case sai, bảng policy_profile × cờ (TESTING §10.1), S-02, S-07, S-16…S-18 phần FeaturePolicy, kiểm tra import-linter.
DEFINITION OF DONE: CI xanh (lint, type, import-linter, test); load được 4 môi trường; JSON Schema của models sinh được; không còn TODO không gắn OQ.
BÁO CÁO CUỐI: danh sách file, điểm lệch so với tài liệu (nếu có), các TODO(OQ-xx).
```

### P1 – Data Catalog + Simulator
```text
Làm PHASE P1 của "TFT Automation" (docs/ROADMAP.md). Phase P0 đã xong và CI xanh.
ĐỌC TRƯỚC: docs/SYSTEM_ARCHITECTURE.md §4 và §7, docs/CONFIGURATION.md (simulator.*, data_catalog.*), docs/DATA_FLOW.md §2, docs/MODULE_SPECIFICATION.md §11.3–§11.4.

NHIỆM VỤ:
1. data_catalog: schema + loader nguồn "local" **theo từng tft_set** cho champions/items(công thức, recipes)/effect groups/augments(tier)/traits/round_schedule/economy_rules (bench_size, shop_size, hp_max, thu nhập, lãi, XP, tỉ lệ cost) + alias ID/tên VI-EN (catalog_aliases.yaml) + lớp item/augment mùa cũ; khoá lạ → UNKNOWN_CATALOG_KEY (V theo data_catalog.fail_on_unknown_key); script sinh template từ icon + prune theo set (R-09); cung cấp CatalogReader; tạo catalog mini "fixture_mini" trong tests/fixtures. KHÔNG hardcode dữ liệu set trong code. (Loader Community Dragon/Data Dragon: chỉ khung interface, ĐỀ XUẤT – chưa cài.)
2. simulator (engine + SimulatorAdapter) theo SYSTEM_ARCHITECTURE §7: 8 người chơi, shop/reroll/pool, bench 9, board 4x7 (hàng A–D, cột 1–7), XP/level, interest, streak, hợp nhất sao, item + ghép, vòng augment (offer, timeout → chọn ngẫu nhiên theo seed), carousel đơn giản + chọn item (item-select) theo config, combat đơn giản hoá (công thức + hệ số từ config simulator.combat.*), loại người chơi/placement, SURRENDER (placement = số người còn sống), clock realtime/accelerated, Rng(seed) duy nhất, hook fault injection (chỉ environment=test).
3. SimulatorAdapter implements ExecutableAdapter: startMatch(seed), observe() → GameState (confidence=1.0), execute(intent) → ActionResult; validate theo luật; từ chối hành động bất hợp lệ.
RÀNG BUỘC: simulator chỉ phụ thuộc shared/config/app_logging/data_catalog; mọi ngẫu nhiên qua Rng; mọi hệ số từ config/catalog.
TEST BẮT BUỘC: unit từng luật; property test invariant (gold ≥ 0, len(board) ≤ level, unit_id duy nhất, pool không âm) sau mỗi tick với hành động ngẫu nhiên hợp lệ/không hợp lệ; determinism (cùng seed → cùng kết quả); script demo chạy 1 trận bằng hành động tay.
DoD: coverage simulator ≥ 85%; B-01 (tick p95 ≤ 50 ms) đạt; mọi GameState hợp lệ schema; docs cập nhật nếu luật thực tế khác.
BÁO CÁO CUỐI: các đơn giản hoá thực tế đã áp dụng (đối chiếu SYSTEM_ARCHITECTURE §7), TODO(OQ-06).
```

### P2 – State machine + Session
```text
Làm PHASE P2 của "TFT Automation". P0–P1 xong.
ĐỌC TRƯỚC: docs/SYSTEM_ARCHITECTURE.md §5, §6, §8; docs/GAMEPLAY_WORKFLOW.md (toàn bộ); docs/MODULE_SPECIFICATION.md §9, §10.2 (ResultRepository), §11.8–§11.9; docs/DATA_FLOW.md §4–§6; docs/TESTING_PLAN.md §6.

NHIỆM VỤ:
1. session_manager: SessionStateMachine (mode drive/observe) tạo từ BẢNG transition SYSTEM_ARCHITECTURE §5.1 (dữ liệu, không if-else rải rác); tick loop; DecisionPipeline (stub trả []); recovery (TRANSIENT/RECOVERABLE/FATAL, recovery.* config); đếm trận + safety.checkRunLimit; finalize_session(session_end_reason) dùng chung cho SESSION_END/ERROR/STOPPED (match_end_reason ≠ session_end_reason; thêm ADVISE_LIMIT cho Live – RV-03); STOP từ mọi state; **Session Manager là chủ duy nhất của transition và event chuyển trạng thái (RV-02)**; Live không có max_matches (RV-04); StageInference khi stage thiếu, spectating, started_mid_match (R-06).
2. reporting.ResultRepository: lưu MatchResult/SessionRecord nguyên tử (tmp+rename), idempotent theo match_id, results/pending khi lỗi.
3. api tối thiểu: POST /api/session/start, POST /api/session/stop, GET /api/session, GET /api/health, WS /ws/state; api/hotkey_listener.py (chỉ lắng nghe hotkey STOP). Bind loopback.
4. bootstrap nhánh simulator với ActionController stub (không thực thi).
RÀNG BUỘC: session_manager không import adapter cụ thể (chỉ interface shared); observe mode KHÔNG gọi startMatch; mọi vòng lặp kiểm tra StopSignal.
TEST BẮT BUỘC: test bảng transition 100% cho cả hai mode; F-01…F-04, F-07, F-08, F-11, F-12; E-04 (STOP mọi state) và E-06 (giới hạn 1/3/20) phiên bản với quyết định rỗng; I-07.
DoD: phiên N trận chạy hết và sinh MatchResult/SessionRecord; coverage session_manager ≥ 90%; import-linter xanh.
BÁO CÁO CUỐI: deviations, TODO(OQ-xx).
```

### P3 – Scenario + Decision modules
```text
Làm PHASE P3 của "TFT Automation". P0–P2 xong.
ĐỌC TRƯỚC: docs/MODULE_SPECIFICATION.md §2, §4–§7; docs/GAMEPLAY_WORKFLOW.md §4–§6; docs/CONFIGURATION.md §7; docs/DATA_FLOW.md §2.2.

NHIỆM VỤ:
1. gameplay_scenario: loader YAML + pydantic schema; validate tham chiếu catalog; gom MỌI lỗi vào SCENARIO_INVALID; directive(state, scenario); scenarioIntents → chỉ SURRENDER khi capabilities.canSurrender và tới scenario.surrender_at_stage (so sánh số học); milestone.
2. item_management, resource_management, augment_selection: hàm thuần theo MODULE_SPECIFICATION §5–§7; mọi tham số đọc từ DecisionContext.params (nguồn scenario). resource_management gồm lấp board (BUY_CHAMPION/PLACE_UNIT) + vàng (BUY_XP/REROLL_SHOP/SELL_CHAMPION).
3. DecisionPipeline thật: chọn module theo phase (AUGMENT_SELECT → augment; PLANNING/CAROUSEL → item+resource), gộp, dedupe, gán priority.
4. scenarios/default.yaml hợp lệ với catalog fixture.
RÀNG BUỘC: 3 module quyết định CHỈ import shared; không I/O, không random/time toàn cục; deterministic; không "magic number".
TEST BẮT BUỘC: bảng (stage × gold × level × board); property (hypothesis): Σcost ≤ gold, không âm, không id không tồn tại, không vượt max_per_unit, index augment hợp lệ, deterministic; scenario hợp lệ/sai từng loại lỗi; SURRENDER đúng 1 lần.
DoD: coverage ≥ 90% cho 4 module; B-02 đạt; import-linter xanh.
BÁO CÁO CUỐI: giả định chiến lược đã dùng (OQ-03, OQ-04) và nơi chúng nằm trong scenario.
```

### P4 – Action Controller + tự động hoá simulator (20 trận)
```text
Làm PHASE P4 của "TFT Automation". P0–P3 xong.
ĐỌC TRƯỚC: docs/MODULE_SPECIFICATION.md §8, §11.9; docs/DATA_FLOW.md §5–§6; docs/TESTING_PLAN.md §5; docs/SAFETY_AND_AUTHORIZATION.md §3.

NHIỆM VỤ:
1. action_controller: pipeline 8 bước (MODULE_SPECIFICATION §8), mode EXECUTE/SUGGEST_ONLY, constructor ném SAFETY_VIOLATION nếu mode/executor mâu thuẫn, **feature gate theo FeaturePolicy (intent thuộc nhóm tắt bị loại + log)**, priority/xung đột (action.conflict_resolution – RV-07)/hết hạn/rate limit/vàng dự phóng, **component đã xác nhận bỏ nhãn ĐỀ XUẤT (RV-05)**, cancelAll, chuyển SURRENDER ở SUGGEST_ONLY thành NOTICE trung tính.
2. Thay stub trong session_manager/bootstrap bằng ActionController thật; nối nhánh simulator đầy đủ; SURRENDER_TRIGGERED (do Session Manager phát) → GAME_OVER (match_end_reason=SURRENDERED).
3. dashboard (React+TS): Start/STOP (luôn bật), hiển thị state machine, GameState, log, báo cáo thô qua /ws/state; type sinh từ JSON Schema; **mọi chuỗi UI qua i18n/vi.json (message_key + params)** (RV-08).
RÀNG BUỘC: action_controller KHÔNG import simulator/adapters; không đường nào gọi execute ngoài ActionController.
TEST BẮT BUỘC: unit ActionController; I-01, I-02, I-04 (executor mock fail-on-call ở SUGGEST_ONLY), S-04, S-05; E-01 (20 trận seeds 1..20), E-02…E-08; E-09 (Playwright).
DoD (M4): E-01 xanh; 20 MatchResult, match_end_reason ∈ {SURRENDERED, ELIMINATED, VICTORY}; mỗi trận có augment được chọn ở mọi vòng augment trước mốc; không lỗi FATAL; coverage ≥ 90% action_controller.
BÁO CÁO CUỐI: thống kê 20 trận (placement, hành động, lỗi), TODO(OQ-xx).
```

### P5 – Replay + Game State Recognition (lai, đo bằng benchmark)
```text
Làm PHASE P5 của "TFT Automation". P0–P4 xong.
ĐỌC TRƯỚC: docs/MODULE_SPECIFICATION.md §3, §11.5, §11.11; docs/TESTING_PLAN.md §7; docs/DATA_FLOW.md §2.1 và §7; docs/CONFIGURATION.md (recognition.*, capture.*, clip_recorder.*, quality.*) và §8; docs/SYSTEM_ARCHITECTURE.md §9–§10, §13; docs/SAFETY_AND_AUTHORIZATION.md §8; docs/research/COACHINGTFT_TEARDOWN.md (chỉ để hiểu ý tưởng – KHÔNG sao chép mã/model/dữ liệu).

NHIỆM VỤ:
1. Định dạng dataset + công cụ gán nhãn tối giản (CLI) cho labels.jsonl; che tên người chơi trong ảnh lưu; clip_recorder opt-in (cục bộ, mask tên, retention – OQ-17).
2. adapters/replay: ReplayAdapter implements ReadOnlyAdapter (KHÔNG execute/startMatch): ảnh + video + nhãn, replay.speed.
3. game_state_recognition (nhận diện LAI theo loại đối tượng – R-02): LayoutProfile chuẩn hoá 1080p + anchor học được (R-03); ScanScheduler/ScanPlan theo phase + round_schedule, frame_signature + thumbnail cache, tự hạ perf profile "low" (R-04); Readers: template+NCC (icon/shop/board), anchor+classifier ONNX nhỏ (chỉ khi benchmark cần), digit templates / OCR vùng nhỏ cho số; carousel + item-choice reader; trả FieldReading{value, confidence, second_best, margin, weak}; N-frame xác nhận (StateSmoother); luật "không đoán" (R-05); StageInference từ level, spectating, started_mid_match (R-06).
4. InferenceWorker tách tiến trình với watchdog + fallback CPU; ModelContractChecker đọc model_contract.json (MODEL_CONTRACT_MISMATCH) (R-11). Script sinh template từ icon catalog + prune theo set; huấn luyện 2 bước (template trước, classifier sau) từ dữ liệu TỰ gán nhãn (R-10). KHÔNG dùng model/meta của CoachingTFT.
5. session_manager observe hoàn chỉnh (OBSERVE_RESYNC); bootstrap nhánh replay (executor=null).
6. CLI benchmark: accuracy theo trường, weak-rate, so benchmarks/baseline.json, gate không giảm > 1 điểm; ngưỡng đọc từ quality.accuracy.* (RV-06).
RÀNG BUỘC: recognition không import adapter/simulator; không hardcode toạ độ/ngưỡng/template; "không đoán"; không file > 400 dòng.
TEST BẮT BUỘC: unit mỗi Reader (ảnh mẫu nhỏ); golden file; frame trống/nhiễu → null/weak; I-03, I-04; F-06, F-14, F-19…F-27 phần recognition; B-03, B-04, B-08, B-09.
DoD (M5): báo cáo accuracy trên tập test từng trường theo quality.accuracy.* (đạt hoặc nêu khoảng cách + kế hoạch); không tinh chỉnh trên tập test.
BÁO CÁO CUỐI: bảng accuracy, engine/classifier chọn và lý do, TODO(OQ-06, OQ-17).
```

### P6 – Live Advisor + Overlay (CHỈ ĐỌC; chỉ A/B – D-5)
```text
Làm PHASE P6 của "TFT Automation". P0–P5 xong. ĐÂY LÀ PHASE NHẠY CẢM VỀ AN TOÀN.
ĐIỀU KIỆN BẬT LIVE TRÊN GAME THẬT: docs/policy_review.md có ngày kiểm chứng (chủ dự án điền) + safety.riot_policy_acknowledged=true. Thiếu → chỉ replay/FakeCapture. Live chỉ nhóm A/B (personal_local). KHÔNG xây nhóm C trên live. KHÔNG kế hoạch riot_approved / Overwolf / GEP cho sản phẩm live hiện tại.
ĐỌC TRƯỚC (đọc kỹ, toàn bộ): docs/SAFETY_AND_AUTHORIZATION.md; docs/MODULE_SPECIFICATION.md §11.6–§11.7, §11.10, §11.12–§11.13; docs/DATA_FLOW.md §8–§9; docs/TESTING_PLAN.md §10 và §10.1.

NHIỆM VỤ:
1. adapters/live_advisor: LiveAdvisorAdapter implements ReadOnlyAdapter: chụp màn hình CHỈ ĐỌC (mss, theo ScanPlan), queue drop-oldest, capture.*; imports tuân thủ ALLOWLIST (SAFETY §5). KHÔNG execute/startMatch, KHÔNG subprocess/socket/ctypes trực tiếp. Live KHÔNG có max_matches; chỉ có live.max_matches_advised tuỳ chọn → SessionRecord.advise_limit / session_end_reason=ADVISE_LIMIT.
2. window_locator (R-15): 4 hàm đọc (rect, DPI, monitor, borderless?) với allowlist riêng; sai lệch tỉ lệ/độ phân giải → cảnh báo qua message_key.
3. advisor_output: targets log/dashboard/overlay, TTL, thay thế, max_visible; phát message_key + params (UI render vi.json: "Mua <champion> ở ô shop 3", "Đặt <champion> vào C4", "Chọn augment 2"); SURRENDER → NOTICE trung tính (milestone_notice, qua feature gate).
4. safety_guard.assertStartup đầy đủ G-01…G-16 (gồm safety.riot_policy_acknowledged, G-13 FeaturePolicy, G-15 Overwolf, G-16 game_config_tool); bootstrap nhánh live_advisor KHÔNG nạp simulator và KHÔNG dựng feature tắt; bootstrap không import game_config_tool.
5. api: /ws/advisor, /ws/state (health, warning); overlay backend "window" (mặc định: top-level, click-through, loại khỏi capture, contextIsolation:true, banner "Chế độ chỉ-đọc: bạn tự thao tác" + policy_profile, mức tin cậy) – KHÔNG hook vào game (R-07, R-16).
6. TUỲ CHỌN (chỉ làm khi có overwolf_approval_ref / OQ-02b / OQ-19 được xác nhận; mỗi mục tắt mặc định):
   a. code/apps/overlay_overwolf: backend overlay "overwolf" chỉ dùng API cửa sổ overlay của Overwolf SDK; không API input; backend Python KHÔNG phụ thuộc SDK (S-22).
   b. adapters/gep: GepStateSource nhận sự kiện GEP qua /ws/ingest/gep (loopback) vào StateIngest; live.state_source = vision|gep|hybrid; chỉ đọc (V-25).
   c. game_config_tool: tft-gamecfg apply|restore|status; allowed_keys=[WindowMode] (hằng cứng); chỉ khi game tắt; sao lưu trước; xác nhận tường minh; log; restore (V-26, S-21). Đây là package riêng, không nằm trong live adapter.
7. Hoàn thiện bộ safety test S-01…S-14, S-16…S-22 + checklist S-15.
TUYỆT ĐỐI KHÔNG: gửi chuột/bàn phím/tin nhắn cửa sổ; đọc/ghi bộ nhớ; DLL injection/hook tự viết; chặn gói tin; né anti-cheat; giấu tiến trình; thêm cờ/plugin cho phép thực thi; ghi file game ngoài WindowMode; bật nhóm C ngoài riot_approved. Nếu bạn nghĩ cần một trong các thứ này: DỪNG và báo.
TEST BẮT BUỘC: S-01…S-14 và S-16…S-22 (chặn merge), I-05, I-11, I-16, I-17, B-05, B-07.
DoD (M6): mọi S-xx xanh, không skip; demo bằng video phát lại hiển thị gợi ý đúng (profile giả lập); checklist SAFETY §7 (7.1–7.3) điền xong; chưa chạy trên game thật cho tới khi chủ dự án xác nhận đã kiểm chứng chính sách Riot (SAFETY §2).
BÁO CÁO CUỐI: kết quả S-xx, độ trễ B-05, trạng thái cổng OQ-11, mọi điểm chưa chắc về an toàn.
```

### P7 – Reporting đầy đủ + hardening
```text
Làm PHASE P7 của "TFT Automation". P0–P6 xong.
ĐỌC TRƯỚC: docs/MODULE_SPECIFICATION.md §10.1–§10.2; docs/TESTING_PLAN.md §8, §9, §12–§14; docs/PROJECT_SPEC.md §4; docs/QA_REPORT.md; docs/CHANGELOG_V2.md.

NHIỆM VỤ:
1. reporting.ReportGenerator: json/md/html cho phiên (placement từng trận + trung bình, duration, hành động theo loại, lỗi/recovery, accuracy nhận diện nếu có, phân bố match_end_reason, trận INCOMPLETE, **timeline RoundMilestone theo round**, policy_profile + enabled_features); số liệu khớp log.
2. app_logging: HealthReporter (HEALTH_SUMMARY định kỳ), crash handler, payload sample theo allowlist, cắt log (R-12).
3. Failure-injection đầy đủ F-01…F-27; soak E-05; benchmark B-01…B-09; coverage gate theo quality.*.
4. Privacy: retention job theo privacy.retention_days (gồm clips và game_cfg_backups), mask tên, lệnh xoá thủ công; xác minh không telemetry (S-19).
5. Đồng bộ tài liệu với thực tế; chạy lại kiểm tra nhất quán (tên module/state/key/model); đóng băng schema_version.
RÀNG BUỘC: không thêm tính năng mới; không đổi hợp đồng đã chốt.
DoD (M7): AT-1…AT-7 đạt; bảng truy vết TESTING §12 không ô trống; mọi test xanh; báo cáo 20 trận ≤ 5 s (quality.perf.*).
BÁO CÁO CUỐI: bảng AT-1…AT-7 (đạt/không + bằng chứng), rủi ro còn lại.
```

## 7. Definition of Done chung (mọi phase)
- [ ] Mọi nhiệm vụ của phase hoàn thành; không còn TODO thiếu nhãn OQ.
- [ ] CI xanh: `ruff`, `mypy --strict`, `import-linter`, unit + integration + safety.
- [ ] Coverage đạt ngưỡng (NFR-02).
- [ ] Không file > 400 dòng; không hardcode tham số cấu hình được.
- [ ] Tên module/state/event/error/config key khớp tài liệu; nếu cần đổi → tài liệu được cập nhật cùng PR.
- [ ] Config/schema/`base.yaml`/CONFIGURATION khớp nhau.
- [ ] Checklist TESTING_PLAN §13 phần liên quan đã tick.
- [ ] Báo cáo cuối phase đã viết (deviations, OQ).

## 8. Quy trình mỗi task (khuyến nghị cho Cursor)
1. Đọc tài liệu liên quan → tóm tắt hợp đồng (vào/ra/lỗi/config) bằng 5–10 dòng trong PR.
2. Viết test trước cho hành vi chính (đặc biệt module thuần).
3. Cài đặt tối thiểu để test qua → refactor → chia file.
4. Chạy `ruff`, `mypy`, `import-linter`, test; sửa tới khi xanh.
5. Cập nhật tài liệu nếu có lệch; ghi OQ mới nếu phát hiện.

## 9. Gợi ý `.cursor/rules` (ĐỀ XUẤT)
```text
# .cursor/rules/tft-automation.mdc  (alwaysApply: true)
- Đọc docs/SAFETY_AND_AUTHORIZATION.md trước mọi thay đổi chạm adapters/, action_controller/, safety_guard/, bootstrap/.
- Không bao giờ thêm input injection/điều khiển game thật; Live Advisor chỉ đọc.
- Mỗi file ≤ 400 dòng; một module một package; không import ngược tầng.
- Không hardcode tham số cấu hình được; thêm key vào schema + base.yaml + CONFIGURATION.md.
- Decision modules (item_management, resource_management, augment_selection) chỉ import shared, thuần, deterministic.
- Luôn kèm test; không skip test safety.
- Dùng đúng tên module/state/event/error/key trong docs; đổi tên phải sửa docs.
- Mặc định policy.profile=study_only, cờ realtime tắt; không bật ngoài config đã validate; không dùng lại model/mã/dữ liệu CoachingTFT.
- Ngoại lệ duy nhất cho 'không hook': Overwolf SDK chính thức trong code/apps/overlay_overwolf; game_config_tool chỉ sửa WindowMode, tách riêng, không ai import.
- Backend phát message_key + params; UI render i18n/vi.json; overlay contextIsolation:true, nodeIntegration:false; không telemetry.
```

## 10. Khi tài liệu mơ hồ hoặc mâu thuẫn
Ưu tiên: (1) SAFETY_AND_AUTHORIZATION > (2) PROJECT_SPEC (FR/NFR) > (3) MODULE_SPECIFICATION/DATA_FLOW/CONFIGURATION > (4) các tài liệu còn lại. Mâu thuẫn không giải được → dừng, ghi vào báo cáo cuối kèm đề xuất, **không tự chọn nhánh nới lỏng an toàn**.
