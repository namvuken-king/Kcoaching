# CHANGELOG_V2 – Thay đổi từ v1 sang v2

Ngày: 15/12/2026. v1 (`/workspace/tft-automation-docs/` hoặc `d:\Project\tft-automation-docs`) **không bị sửa**; v2 là bản sao đã chỉnh sửa cùng 14 tệp + `research/COACHINGTFT_TEARDOWN.md`.
Phạm vi: toàn bộ khuyến nghị **R-01…R-17** của teardown, các sửa review **RV-01…RV-09**, và 4 quyết định người dùng ngày 15/12/2026.

## v2.1 – 2026-12-15

Chỉnh sửa hẹp theo xác nhận chủ dự án sau rà soát v2 (repo đích `Kcoaching`: `docs/` + `code/` mới; không vá code v1). Teardown giữ nguyên.

| # | Thay đổi | Tệp / mục |
|---|---|---|
| 1 | `SessionEndReason` thêm `ADVISE_LIMIT` | DATA_FLOW §2.4 |
| 2 | Hành vi `advise_limit`: sau `RESULT_RECORDED` trận thứ N → `SESSION_END` ngay (`session_end_reason=ADVISE_LIMIT`); **không** "tắt gợi ý nhưng vẫn quan sát"; mặc định `live.max_matches_advised=null` | DATA_FLOW §2.4 (khớp ARCH §5.1) |
| 3 | Unit `config`: dải validate `V-01..V-26` (sửa sót `V-01..V-23`) | TESTING_PLAN §3 |
| 4 | `.cursor/rules/` và `.github/workflows/` đặt ở **gốc repo**; CI `working-directory: code` | CURSOR_IMPLEMENTATION_GUIDE §3 |
| 5 | Bỏ nhãn ĐỀ XUẤT ở Safety Guard, Config, Data Catalog, Adapters, Simulator, API, Dashboard/Overlay; giữ ĐỀ XUẤT cho window_locator / clip_recorder / GEP / overlay_overwolf / game_config_tool | PROJECT_OVERVIEW §4 |
| 6 | Đóng OQ-01 (tech stack P0), OQ-16 (nhóm A/B/C = SAFETY §2.2); ghi quyết định ADVISE_LIMIT (bổ sung OQ-14) | OPEN_QUESTIONS §A/§B |

| 7 | Đồng bộ ADVISE_LIMIT: bỏ "ngừng gợi ý / vẫn quan sát"; đạt N trận đã ghi nhận → `SESSION_END` ngay | GAMEPLAY §8/§10, MODULE §9, SAFETY §6.2 |

## v2.2 – 2026-12-16

Chỉnh sửa theo quyết định **D-5** (đóng OQ-11) và **D-6** (meta_sync + luật chính sách bổ sung – phần lớn ĐỀ XUẤT chờ xác nhận).

| # | Thay đổi | Tệp / mục |
|---|---|---|
| 1 | Đóng OQ-11: Live = A (tĩnh/trước trận) + B (hậu trận); không xây C trên live; P6 = `personal_local`; giữ enum `riot_approved` (schema/test) nhưng không nhắm tính năng / không kế hoạch xin duyệt; `policy_review.md` là **mẫu** (ngày để trống); chủ dự án tự điền | OPEN_QUESTIONS §A/§B; `docs/policy_review.md` |
| 2 | Đóng OQ-09: Live **không** có `milestone_notice`; `surrender_at_stage` chỉ simulator | OPEN_QUESTIONS; SAFETY; GAMEPLAY; MODULE |
| 3 | Đóng OQ-15 (phạm vi live): `board_hint` / carousel / item realtime chỉ simulator, không trên live | OPEN_QUESTIONS; MODULE; DATA_FLOW |
| 4 | SAFETY §2.2–§2.3 + ROADMAP P6/M6: bỏ blocker OQ-11 và câu "gợi ý realtime chỉ với riot_approved"; điều kiện Live = `policy_review.md` có ngày kiểm chứng + `riot_policy_acknowledged=true`; G-13: **mọi** cờ C bị chặn trên live bất kể profile | SAFETY; ROADMAP |
| 5 | Đồng bộ MODULE / CONFIG / GAMEPLAY / DATA_FLOW / TESTING: nhóm C trên live = không; C (nếu có) chỉ simulator/replay | các tệp tương ứng |
| 6 | **Code P0 (D-5):** V-20 luôn từ chối nhóm C trên `live_advisor`; cập nhật `test_feature_matrix` + G-13 case riot_approved+C | `policy_rules.py`; tests safety/unit |
| 7 | **D-6 docs (đã chốt):** luật §2.1 → G-17…G-19 / S-23…S-25 (implement P6); S-26 chốt; `augment_stats_static` nhóm A mặc định tắt (enum P6 + `policy_review` §6); `meta_sync` phase: static sau P1, aggregator trước P6; `DATA_STORAGE.md`; Live khoá snapshot | SAFETY; policy_review; MODULE §11.14; CONFIG; DATA_FLOW; DATA_STORAGE; TESTING; ROADMAP |

### Quyết định người dùng 2026-12-16

| # | Quyết định | Hệ quả trong tài liệu |
|---|---|---|
| D-5 | **Live chỉ nhóm A/B.** Không xây nhóm C (gợi ý realtime theo state) cho live. P6 nhắm `personal_local`. Enum `riot_approved` giữ cho schema/test P0, không có tính năng/plan xin duyệt. Chủ dự án kiểm chứng chính sách; Cursor chỉ tạo mẫu `policy_review.md` (ngày trống). Không đổi: live không input, không memory, không DLL/hook tự viết, không scouting | OPEN_QUESTIONS OQ-11/09/15; SAFETY §2.2–§2.3; ROADMAP P6; policy_review mẫu; đồng bộ MODULE/CONFIG/GAMEPLAY/DATA_FLOW/TESTING; **code V-20/G-13** |
| D-6 | **Meta liên tục từ Riot** (Data Dragon static + TFT API aggregator) + luật (không Legend WR; không scouting trong trận; không MMR/ELO) → **G-17…G-19 / S-23…S-26 đã chốt** (guard code + test ở P6). `augment_stats_static` nhóm A, mặc định tắt; enum/schema P6; chỉ bật khi `policy_review` §6 có ngày. Phase: static sync **ngay sau P1**, aggregator **trước P6**, overlay A ở **P6**. Live khoá snapshot khi bắt đầu trận. P1 vẫn `fixture_mini` | MODULE §11.14; DATA_STORAGE; CONFIG; SAFETY §2.1–§2.2 §4; ROADMAP; TESTING S-23…S-26; policy_review §6 |

## 1. Quyết định người dùng 2026-12-15

| # | Quyết định | Hệ quả trong tài liệu |
|---|---|---|
| D-1 | **Overlay injection chỉ được phép qua nền tảng Overwolf chính thức** (ow-electron/Overwolf SDK), như `overlay.backend: window` hoặc `overwolf` (mặc định `window`). Cần phê duyệt Overwolf + tuân thủ chính sách Riot (thêm vào cổng OQ-11 / gating `policy_profile`, khoá `policy.overwolf_approval_ref`). **DLL injection / hook tiến trình game tự viết vẫn CẤM.** **Overwolf GEP** chấp nhận làm StateSource tuỳ chọn (OQ-02b, vẫn chỉ đọc). Gói live chỉ được phụ thuộc Overwolf SDK, không có API input | SAFETY §1.2, §2.3, §4 (G-14, G-15), §5, §7.2; CONFIG `overlay.backend`, `live.state_source`, `live.gep.*`, V-24, V-25; MODULE §11.7, §11.13 (`adapters_gep`), `overlay_overwolf`; DATA_FLOW `/ws/ingest/gep`, `GEP_SOURCE_*`; ARCH ADR-9, ADR-10; TESTING S-22; OQ-02b, OQ-11, OQ-12 |
| D-2 | **Sửa `game.cfg` được phép như tiện ích người dùng kích hoạt** (đặt `WindowMode` borderless): chỉ khi game không chạy, sao lưu trước khi ghi, xác nhận tường minh, ghi log, có restore. Nằm trong package riêng `game_config_tool` (không thuộc live adapter). R-15 cập nhật tương ứng | MODULE §11.12; CONFIG `game_config_tool.*`, V-26; SAFETY G-16, §7.3; DATA_FLOW `GAME_CONFIG_*`; TESTING S-21; ARCH ADR-12; OQ-19 |
| D-3 | **Model/meta data của CoachingTFT KHÔNG được dùng lại** (bản quyền). Giữ kế hoạch tự huấn luyện + Community Dragon/nguồn công khai | R-10; GUIDE §5 luật 16; SAFETY §8; OQ-06 |
| D-4 | **Không đổi**: live không gửi chuột/bàn phím, không đọc/ghi bộ nhớ; tự động hoá chỉ ở simulator | SAFETY §1.2, G-01…G-16; mọi tài liệu |

## 2. Thay đổi theo khuyến nghị R-xx

Cột "Vị trí" liệt kê tệp: các mục (§/tiêu đề) có gắn nhãn id đó trong v2.

| ID | Thay đổi | Vị trí |
|---|---|---|
| R-01 | `policy_profile` {study_only (mặc định), personal_local, riot_approved}; nhóm tính năng A/B/C; trích điều khoản Riot/Overwolf/Vanguard + ngày kiểm chứng; cổng OQ-11; guard G-13; V-18…V-20; AT-7 | CONFIG: §2, §3, §5, §6; GUIDE: CURSOR_IMPLEMENTATION_GU, §5; DATA_FLOW: §2.2, §2.4; MODULE: §2, §8, §11.2; OVERVIEW: Quy tắc cứng; SPEC: §1.6; SAFETY: §1.2, §2.2, §4; ARCH: §1, §12, §13; TESTING: §4 |
| R-02 | Chốt OQ-02: nhận diện lai theo loại đối tượng (template+NCC / anchor+classifier ONNX / digit templates-OCR vùng nhỏ); engine chọn bằng benchmark | CONFIG: §3; GUIDE: P5; MODULE: §3; SPEC: §1.6; ROADMAP: P5; ARCH: §10, §12, §13; TESTING: §3 |
| R-03 | LayoutProfile chuẩn hoá 1080p + anchor học được; tỉ lệ theo height/1080; cảnh báo sai lệch tỉ lệ | CONFIG: §3, §6, §8; GUIDE: §3, P5; DATA_FLOW: §4; MODULE: §3; SPEC: §1.6; ARCH: §13 |
| R-04 | ScanScheduler/ScanPlan theo phase + round_schedule thay cho fps cố định; frame_signature + thumbnail cache; tự hạ perf profile low | CONFIG: §3, §5, §6; GUIDE: P5; DATA_FLOW: §5; MODULE: §3, §11.6; SPEC: §1.6; ARCH: §4, §9, §13; TESTING: §4, §9 |
| R-05 | FieldReading{value, confidence, second_best, margin, weak, derived?, source?}; N-frame xác nhận; luật "không đoán" (NOOP FIELD_WEAK) | CONFIG: §3, §6; GUIDE: P5; DATA_FLOW: §2.1, §4; GAMEPLAY: §3; MODULE: §2, §3, §7; SPEC: §1.2, §1.6; ARCH: §1, §13; TESTING: §4, §8 |
| R-06 | StageInference từ level (fallback có cờ), spectating, started_mid_match; gating theo round_schedule | CONFIG: §3, §6; GUIDE: P2, P5; DATA_FLOW: §2.1, §5; GAMEPLAY: §3; MODULE: §3, §4; SPEC: §1.6; ROADMAP: P5; ARCH: §6, §13; TESTING: §3, §4 |
| R-07 | Overlay: cửa sổ top-level click-through, loại khỏi capture, borderless; backend `window` hoặc `overwolf` (mở rộng bởi quyết định 15/12/2026); G-14/G-15, V-24, S-22 | CONFIG: §3, §5, §6; GUIDE: P6; MODULE: §1, §3, §11.7; OVERVIEW: §4; ROADMAP: P6; SAFETY: §4, §7.1, §9; ARCH: §10, §12, §13; TESTING: §10 |
| R-08 | Overwolf GEP: ban đầu không mặc định; nay StateSource tuỳ chọn chỉ đọc (OQ-02b): `live.state_source`, `adapters_gep`, `/ws/ingest/gep`, V-25 | CONFIG: §3; DATA_FLOW: §2.1; MODULE: §1, §11.5, §11.13; OVERVIEW: §4; SAFETY: §7.2; ARCH: §12, §13; TESTING: §4, §8 |
| R-09 | Data Catalog giàu: recipes, effect groups, alias ID/tên VI-EN, round_schedule, lớp mùa cũ, UNKNOWN_CATALOG_KEY; script sinh template từ icon + prune theo set | CONFIG: §3, §6; GUIDE: §3, P1; DATA_FLOW: §2.1, §4; MODULE: §2, §5, §7, §11.3; ROADMAP: Bảng tổng quan, P1; ARCH: §12, §13; TESTING: §3, §8 |
| R-10 | Chiến lược training 2 bước từ dữ liệu tự gán nhãn; cấm dùng model/meta/dữ liệu CoachingTFT (bản quyền – xác nhận 15/12/2026) | GUIDE: §3, §5, P5; DATA_FLOW: §4; MODULE: §3; ROADMAP: P5, Rủi ro lộ trình; SAFETY: §1.2, §8; ARCH: §1, §12, §13; TESTING: §3, §7 |
| R-11 | InferenceWorker tách tiến trình + watchdog + fallback CPU; ModelContractChecker (`MODEL_CONTRACT_MISMATCH`); `model_contract.json` | CONFIG: §3, §5, §6; GUIDE: P5; MODULE: §2, §3, §11.6; SPEC: §1.6; ROADMAP: P5; ARCH: §9, §12, §13; TESTING: §3, §4, §8 |
| R-12 | HealthReporter (`HEALTH_SUMMARY`), crash log, payload-sample allowlist, cắt log; khoá `logging.*` | CONFIG: §3, §6; GUIDE: P7; DATA_FLOW: §2.5, §3, §9, §10; MODULE: §10.1; SPEC: §1.6; ROADMAP: P7; ARCH: §13; TESTING: §3 |
| R-13 | Timeline `RoundMilestone` trong MatchResult/báo cáo; `clip_recorder` opt-in cục bộ; thông báo mốc (`milestone_notice`) | CONFIG: §3, §5, §6; GUIDE: §3; DATA_FLOW: §2.3, §4, §10; GAMEPLAY: §7, §9; MODULE: §1, §9, §10.2, §11.5, §11.11; OVERVIEW: §4; SPEC: §1.6; ROADMAP: P5, P7; SAFETY: §8; ARCH: §13; TESTING: §3, §4 |
| R-14 | `FeaturePolicy` bất biến sau khi nạp; bootstrap không dựng feature tắt; cờ `advisor.features.*` mặc định OFF; Action Controller feature gate | CONFIG: §3, §5; GUIDE: §5; MODULE: §2, §8, §9, §11.2, §11.9; SPEC: §1.6; SAFETY: §1.2; ARCH: §1, §12, §13; TESTING: §3, §4, §10.1 |
| R-15 | `window_locator` (4 hàm đọc); `game_config_tool` tách riêng (cập nhật 15/12/2026: tiện ích người dùng kích hoạt, chỉ WindowMode, G-16, V-26, S-21) | CONFIG: §3, §6; GUIDE: §3, P6; DATA_FLOW: §4; MODULE: §1, §11.7, §11.10, §11.12, §12; OVERVIEW: §4; SPEC: §1.6; ROADMAP: P6; SAFETY: §1.2, §4, §5, §7.3; ARCH: §9, §12, §13; TESTING: §3, §4, §8, §10 |
| R-16 | Không telemetry; overlay `contextIsolation:true`, `nodeIntegration:false`; quyền riêng tư cho clip/GEP/backup | CONFIG: §1, §3, §5, §6; GUIDE: §5, P6; DATA_FLOW: §10; MODULE: §11.7; ROADMAP: P6; SAFETY: §1.2, §4, §7.1, §8; ARCH: §10, §13; TESTING: §10 |
| R-17 | Tín hiệu cho OQ-01: TS toàn stack khả thi cho nhận diện model nhỏ; khuyến nghị Python core + React/TS; OQ-01 ghi "khuyến nghị đã gửi, chờ xác nhận cuối" | GUIDE: CURSOR_IMPLEMENTATION_GU; OVERVIEW: §10; ARCH: §10, §13 |

## 3. Thay đổi theo sửa review RV-xx

| ID | Thay đổi | Vị trí |
|---|---|---|
| RV-01 | Đường dẫn trong tài liệu tương đối `code/`; package Python tính từ `code/apps/backend/src/tft_automation/`; repo layout GUIDE §3 viết lại | CONFIG: §1; GUIDE: §3; MODULE: §1 |
| RV-02 | Session Manager là chủ duy nhất của transition và event chuyển trạng thái (Scenario chỉ trả intent; SURRENDER_TRIGGERED do SM phát) | GUIDE: §5, P2; DATA_FLOW: §3, §5; GAMEPLAY: §7; MODULE: §4, §8, §9; SPEC: §1.3; ARCH: §1, §5.1, §12; TESTING: §4 |
| RV-03 | Tách `match_end_reason` (SURRENDERED/ELIMINATED/VICTORY/…) khỏi `session_end_reason` (thêm `ADVISE_LIMIT`) | GUIDE: P2; DATA_FLOW: §2.3, §2.4; GAMEPLAY: §7; MODULE: §10.2; SPEC: §1.3; TESTING: §4 |
| RV-04 | Live không có `max_matches`; khoá `live.max_matches_advised` (tuỳ chọn) → `SessionRecord.advise_limit`, `session_end_reason=ADVISE_LIMIT` | CONFIG: §3, §6; GUIDE: P2; DATA_FLOW: §2.4; GAMEPLAY: §2, §8; MODULE: §9; SPEC: §1.1, §1.6; SAFETY: §6.2; ARCH: §4, §5.1, §6 |
| RV-05 | Component đã xác nhận (đã có trong kho) mất nhãn ĐỀ XUẤT trong Item/Action Controller | GUIDE: P4; MODULE: §1 |
| RV-06 | Chỉ tiêu số NFR là mặc định cấu hình `quality.*`, không phải hằng cứng | CONFIG: §1, §3, §6; GUIDE: P5; SPEC: §2; TESTING: §3, §7 |
| RV-07 | Quy tắc giải quyết xung đột intent theo priority (`action.conflict_resolution`) | CONFIG: §6, §7; GUIDE: P4; MODULE: §8; SPEC: §1.4; TESTING: §3 |
| RV-08 | Stack/i18n: `message_key` + `params` → `i18n/vi.json`; backend không chứa chuỗi UI | GUIDE: §5, P4; DATA_FLOW: §1; MODULE: §8, §11.7, §11.8; SPEC: §1.6; ARCH: §10; TESTING: §4, §5 |
| RV-09 | OQ-07 đã đóng (không có tài liệu cũ để đối chiếu) |  |

## 4. Thay đổi OPEN_QUESTIONS.md

- **Đóng**: OQ-07 (RV-09); OQ-14 (RV-04: Live không có max_matches; `live.max_matches_advised` → `SessionRecord.advise_limit`); OQ-02 (R-02: nhận diện lai).
- **Cập nhật**: OQ-01 "khuyến nghị đã gửi, chờ user xác nhận cuối" (R-17); OQ-05, OQ-06, OQ-08, OQ-09 (mở rộng `milestone_notice`), OQ-11 (blocker P6 + Overwolf approval + `policy_profile`), OQ-12 (overlay `window` mặc định, `overwolf` tuỳ chọn).
- **Mới**: OQ-02b (GEP tuỳ chọn, chỉ đọc), OQ-15 (carousel/item-select/board_hint), OQ-16 (phân nhóm tính năng), OQ-17 (clip_recorder), OQ-18 (window_locator), OQ-19 (game_config_tool vs điều khoản Riot).

## 5. Thành phần mới ở v2

- **Module (ma trận MODULE_SPEC §12: 23 package backend, 92 cạnh phụ thuộc, 0 vòng, 0 vi phạm tầng)**: `window_locator`, `clip_recorder`, `game_config_tool` (L3, không ai import – G-16), `adapters_gep` (L4); app JS ngoài ma trận: `overlay_overwolf`; thêm sub-component `FeaturePolicy`, `ScanScheduler`, `InferenceWorker`, `ModelContractChecker`, `StageInference`, `HealthReporter`.
- **EventType mới**: `HEALTH_SUMMARY`, `GEP_SOURCE_CONNECTED/LOST`, `GAME_CONFIG_CHANGED/RESTORED/REFUSED`, cùng các event của recognition/feature gate (xem DATA_FLOW §3).
- **Quy tắc validate**: V-18…V-26 (policy/cờ/Overwolf/GEP/game_config_tool). **Guard**: G-13…G-16. **Safety test**: S-16…S-22. **Test khác**: I-11…I-17, E-10, F-19…F-27, B-08, B-09. **Yêu cầu**: FR-29…FR-41, NFR-15/16, AT-7, C-04…C-06. **ADR**: ADR-6…ADR-12.
- **Tệp mới**: `CHANGELOG_V2.md`, `research/COACHINGTFT_TEARDOWN.md`.

## 6. Nhật ký chi tiết theo tệp (từng chỉnh sửa được ghi lại)

Ghi chú: nhật ký chỉ ghi các chỉnh sửa theo từng bước thực hiện ở giai đoạn sau; các chỉnh sửa giai đoạn đầu cho DATA_FLOW/MODULE/CONFIG/… được tổng hợp ở §2–§3 theo vị trí nhãn id.

### CONFIGURATION.md

| ID | Mục | Thay đổi |
|---|---|---|
| R-07, R-08 | §3 policy.overwolf_approval_ref | Thêm khoá phê duyệt Overwolf |
| R-08 | §3 live.state_source, live.gep.* | Thêm StateSource tuỳ chọn GEP |
| R-07 | §3 overlay.backend | Thêm backend overlay window/overwolf |
| R-15 | §3 game_config_tool.* | Thêm cấu hình game_config_tool |
| R-07, R-08, R-15 | §5 V-24, V-25, V-26 | Thêm 3 quy tắc validate |
| R-07, R-08, R-15 | §6 bảng key: overlay.backend, policy.overwolf_approval_ref, live.state_source, game_config_tool.* | Thêm key |

### CURSOR_IMPLEMENTATION_GUIDE.md

| ID | Mục | Thay đổi |
|---|---|---|
| OQ-01, R-17 | §0 Giới thiệu: v2 + R-17 | Ghi nhận v2 |
| R-01 | §2 bảng P0 | Thêm SAFETY §2.2 |
| R-09 | §2 bảng P1 | Thêm catalog |
| R-02, R-13 | §2 bảng P5 | Thêm |
| R-01, R-15 | §2 bảng P6 | Thêm |
| R-12, R-13 | §2 bảng P7 | Thêm |
| RV-01, R-15, R-07, R-08, R-13, RV-08 | ## 3. | §3 Cấu trúc repo viết lại: code/ gốc, window_locator, game_config_tool, adapters/gep, overlay + overlay_overwolf, clip_recorder, i18n |
| R-07, R-08, R-15 | §5 luật 4: hai ngoại lệ có kiểm soát | Quyết định 15/12/2026 |
| R-01 | §5 luật 9 | S-16…S-22 |
| R-01, R-14, R-10, R-16, RV-08, RV-02 | §5 thêm luật 15–19 | Thêm 5 luật |
| R-01 | P0 prompt ĐỌC TRƯỚC | Thêm SAFETY/TESTING §10.1 |
| RV-01 | P0 prompt task 1 | code/ |
| R-05, R-13, RV-03 | P0 prompt task 2 | FieldReading/enum |
| R-04, R-08 | P0 prompt task 2 hằng | StateIngest, ScanPlan |
| R-01, RV-06 | P0 prompt task 3 | V-01…V-26 |
| R-01, R-14 | P0 prompt task 5 | FeaturePolicy |
| R-01, R-14 | P0 prompt test | V-26, §10.1 |
| R-09 | P1 prompt task 1 | Catalog giàu |
| R-09 | P1 prompt task 2 | carousel/item-select |
| RV-02, RV-03, RV-04, R-06 | P2 prompt task 1 | Chủ transition, enum |
| R-14, RV-05, RV-07 | P4 prompt task 1 | Feature gate |
| RV-02, RV-03 | P4 prompt task 2 | SM sở hữu SURRENDER |
| RV-08 | P4 prompt task 3 | i18n |
| RV-03 | P4 DoD | Đổi tên enum |
| R-02, R-03, R-04, R-05, R-06, R-10, R-11, R-13, RV-06 | ### P5 – | P5 prompt viết lại: hybrid, ScanScheduler, InferenceWorker, training, clip_recorder |
| R-01, R-07, R-08, R-15, R-16 | ### P6 – | P6 prompt viết lại: cổng OQ-11, window_locator, overlay backend, GEP, game_config_tool, G-01…G-16, S-01…S-22 |
| R-12, R-13, RV-03, RV-06 | ### P7 – | P7 prompt viết lại |
| R-01, R-15, R-16, RV-08 | §9 .cursor/rules | Thêm luật v2 |

### DATA_FLOW.md

| ID | Mục | Thay đổi |
|---|---|---|
| R-08 | §2.1 FieldReading.source | Thêm trường source cho GEP/hybrid |
| R-08, R-15 | §3 EventType: GEP_SOURCE_*, GAME_CONFIG_* | Thêm 5 EventType |
| R-15 | §4 Lưu trữ: backup game.cfg | Thêm lưu trữ |
| R-07 | §8 Sequence Live: overlay backend | Ghi backend overlay |
| R-08 | §9 WS warning codes | Thêm gep_lost |
| R-08 | §9 WS: kênh ingest GEP | Thêm kênh ingest |
| R-08 | §9 WS | Làm rõ |

### GAMEPLAY_WORKFLOW.md

| ID | Mục | Thay đổi |
|---|---|---|
| R-15, R-08 | §1 Hành động L: G-16, tft-gamecfg, GEP | Cập nhật theo quyết định 15/12/2026 |
| R-08, R-15 | §10 Bảng lỗi: GEP, game_config_tool | Thêm tình huống |

### MODULE_SPECIFICATION.md

| ID | Mục | Thay đổi |
|---|---|---|
| R-07, R-15 | §11.7 overlay backend window/overwolf | Thêm backend overlay chính thức Overwolf (quyết định 15/12/2026) |
| R-15 | §11.10 window_locator: borderless | Cập nhật R-15 |
| R-08, R-07, R-15 | §11.9 bootstrap: state_source, G-16 | Thêm StateSource và G-16 |
| R-14 | §11.2 test | G-16 |
| R-15, R-08, R-07 | §1 Bảng module: thêm game_config_tool, adapters_gep, overlay_overwolf | Thêm 3 thành phần theo quyết định 15/12/2026 |
| R-08, R-15 | §11.12 game_config_tool, §11.13 adapters_gep (mới) | Thêm 2 module tuỳ chọn theo quyết định 15/12/2026 |
| R-15, R-08, RV-01 | ## 12. | §12 Ma trận phụ thuộc: sinh lại (23 module) có game_config_tool, adapters_gep |

### PROJECT_OVERVIEW.md

| ID | Mục | Thay đổi |
|---|---|---|
| R-01…R-17 | Đầu tài liệu: ghi nhận v2 | Ghi nhận v2 |
| R-01, R-07, R-08, R-15, R-10 | §1 Quy tắc cứng: bổ sung policy + quyết định 15/12/2026 | Bổ sung |
| RV-09 | §2 Bối cảnh: đóng OQ-07 | OQ-07 đã đóng |
| R-07, R-08, R-13, R-15 | §4 Thành phần bổ sung | Thêm 5 thành phần v2 |
| R-01, R-02, R-09, RV-08 | §7 Phạm vi | Cập nhật phạm vi v2 |
| R-10, R-16 | §7 Ngoài phạm vi | Bổ sung |
| R-01, R-17 | §10 Giả định: trích dẫn chính sách, OQ-01 | Cập nhật |
| R-08 | §5 sơ đồ: GEP | Thêm GEP |
| R-14 | §5 sơ đồ | FeaturePolicy |

### PROJECT_SPEC.md

| ID | Mục | Thay đổi |
|---|---|---|
| RV-03 | §1.1 FR-14 | Đổi tên enum + ADVISE_LIMIT |
| RV-04 | §1.1 FR-02 | Live không max_matches |
| R-05 | §1.2 FR-04 | FieldReading/weak/N-frame |
| R-05 | §1.3 FR-10 | weak ⇒ NOOP |
| RV-02, RV-03, R-01 | §1.3 FR-12 | Đổi tên, SM sở hữu event, milestone_notice |
| R-01, R-14, RV-07 | §1.4 FR-13 | Feature gate + xung đột priority |
| RV-03, R-13 | §1.5 FR-15 | match_end_reason + timeline |
| R-01, R-08 | §1.4 FR-22 | Feature gate, GEP |
| R-07 | §1.5 FR-24 | Overlay click-through/loại khỏi capture/backend |
| R-09, R-10 | §1.5 FR-25 | Mở rộng catalog |
| R-01…R-15, RV-03, RV-04, RV-06, RV-08 | §1.6 (mới) FR-29…FR-41; §2 chỉ tiêu là mặc định config | Thêm 13 FR mới; NFR tham chiếu quality.* |
| RV-06 | §2 NFR-02 | quality.* |
| RV-06 | §2 NFR-04 | quality.* |
| RV-06, R-05 | §2 NFR-05 | quality.accuracy.* |
| RV-06 | §2 NFR-06 | quality.* |
| RV-06, R-01, R-11, R-16 | §2 NFR-14 sửa; thêm NFR-15, NFR-16 | Thêm NFR |
| R-01, R-10, R-07, R-08, R-15 | §3 Ràng buộc C-03 sửa; thêm C-04…C-06 | Ràng buộc theo quyết định 15/12/2026 |
| R-01 | §4 AT-4 | Theo profile |
| R-01, R-14, R-15 | §4 AT-7 (mới) | Thêm nghiệm thu chính sách |

### ROADMAP.md

| ID | Mục | Thay đổi |
|---|---|---|
| R-01, R-09 | Sơ đồ P0/P1 | Cập nhật |
| RV-08 | Sơ đồ P4 | i18n |
| R-02, R-10, R-13 | Sơ đồ P5 | Cập nhật |
| R-01 | Sơ đồ P6 | Blocker OQ-11 |
| R-01, R-14 | Bảng P0 | Thêm policy/FeaturePolicy |
| R-09, RV-08 | Bảng P1 | Catalog giàu |
| R-14, RV-08 | Bảng P4 | Cập nhật |
| R-02, R-04, R-10, R-11, R-13 | Bảng P5 | Cập nhật |
| R-01, R-07, R-08, R-15 | Bảng P6 | Cập nhật theo quyết định 15/12/2026 |
| R-12, R-13 | Bảng P7 | Cập nhật |
| R-01, RV-06 | P0 config | V-26, policy, quality |
| R-01, R-14 | P0 safety_guard | FeaturePolicy, G-13 |
| R-05, R-13 | P0 shared | Cập nhật model |
| R-09 | P1 data_catalog | Catalog giàu |
| R-02, R-03, R-04, R-05, R-06, R-10, R-11, R-13 | P5 recognition + clip_recorder + training | Mở rộng P5 |
| R-01, R-07, R-08, R-15, R-16 | ## P6 | P6 viết lại: cổng OQ-11, window_locator, overlay backend, GEP/game_config_tool tuỳ chọn |
| R-12, R-13 | P7 reporting/logging | Cập nhật |
| RV-06 | P7 test | Cập nhật |
| R-01 | P7 acceptance | AT-7 |
| R-01, R-07, R-08, R-15 | Rủi ro lộ trình | Thêm rủi ro |
| R-10 | Rủi ro P5 | Cập nhật |

### SAFETY_AND_AUTHORIZATION.md

| ID | Mục | Thay đổi |
|---|---|---|
| R-15, R-07, R-08 | §1.2 mục 2 (v2.1) | Quyết định 15/12/2026: cho phép overlay Overwolf chính thức + game_config_tool; vẫn cấm DLL injection/hook tự viết |
| R-01 | §1.1 | G-01…G-16 |
| R-01 | §3 L5 | G-01…G-16 |
| R-15, R-07, R-08 | §4 G-14 sửa, thêm G-15, G-16 | Thêm G-15 (Overwolf gating), G-16 (game_config_tool tách tiến trình) |
| R-15 | §4 tập con | Thêm G-16 |
| R-15, R-07, R-08 | §5 thêm allowlist game_config_tool và Overwolf | Thêm allowlist |
| R-15 | §5 window_locator: cấm + chuyển borderless | Cập nhật R-15 |
| R-15, R-07, R-08, R-16 | ## 7. | §7 viết lại: 7.1 checklist chung, 7.2 Overwolf overlay/GEP (quyết định 15/12/2026), 7.3 game_config_tool |
| R-01, R-07, R-08 | §2.3 bước 4: Overwolf approval | Thêm cổng Overwolf vào OQ-11 |
| R-01 | §2.3 đánh số | Đánh số lại |
| R-10, R-16, R-08, R-15 | §8 nguồn dữ liệu, GEP, backup game.cfg | Cập nhật quyền riêng tư |
| R-07, R-08, R-15 | §9 rủi ro: Overwolf, game.cfg | Thêm 2 rủi ro |
| R-01 | §10 | S-16…S-22 |
| R-15 | §10 | S-21/S-22 |
| R-01 | §10 | S-16…S-22 |
| R-01 | §9 | S-16…S-22 |

### SYSTEM_ARCHITECTURE.md

| ID | Mục | Thay đổi |
|---|---|---|
| R-07, R-15 | §12 ADR-9 sửa, thêm ADR-12 | Cập nhật theo quyết định 15/12/2026 |
| R-08 | §12 ADR-10 | GEP tuỳ chọn |
| R-07 | §10 Overlay: backend | Cập nhật |
| R-07 | §13 bảng R-07 | Cập nhật |
| R-08 | §13 bảng R-08 | Cập nhật |
| R-15, R-10 | §13 bảng R-15/R-10 | Cập nhật |
| R-07, R-08, R-15, R-10 | §13 ghi quyết định 15/12/2026 | Ghi quyết định người dùng |

### TESTING_PLAN.md

| ID | Mục | Thay đổi |
|---|---|---|
| R-14 | §3 | G-16 |
| R-14 | §10 S-06 | G-16 |
| R-15, R-08 | §10 S-17 | Mở rộng adapters_gep, game_config_tool |
| R-15 | §10 S-19 | Làm rõ đường live vs game_config_tool |
| R-15, R-07, R-08 | §10 thêm S-21 (game_config_tool), S-22 (Overwolf) | Thêm 2 safety test |
| R-15, R-08 | §8 thêm F-26, F-27 | Thêm 2 failure case |
| R-08, R-15 | §4 thêm I-16, I-17 | Thêm 2 integration test |
| R-01 | §13 | S-16…S-22 |
| R-07, R-08, R-15 | §12 truy vết FR-40, FR-41 | Thêm truy vết |
| R-01 | §12 NFR-15 | S-21/S-22 |
| R-08 | §10 S-13 | Cập nhật cho ingest GEP |

