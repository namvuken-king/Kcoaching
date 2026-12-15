# TFT Automation – Bộ tài liệu kỹ thuật (v2 – tích hợp nghiên cứu CoachingTFT)

Bộ tài liệu đặc tả để giao cho **Cursor** triển khai dự án **TFT Automation**: tự động hoá hoàn toàn quy trình 9 bước (đủ `max_matches_per_session = 20` trận) trên **simulator TFT-like**, đo/đào tạo nhận diện bằng **replay**, và **trợ lý chỉ-đọc** trên game thật (người chơi tự thao tác).

> **v2 (15/12/2026)** = v1 + teardown công khai CoachingTFT (R-01…R-17, [research/COACHINGTFT_TEARDOWN.md](research/COACHINGTFT_TEARDOWN.md)) + sửa 9 điểm review (RV-01…RV-09) + 4 quyết định người dùng ngày 15/12/2026. Danh sách thay đổi đầy đủ: **[CHANGELOG_V2.md](CHANGELOG_V2.md)**. Bản v1 nguyên vẹn nằm ở `tft-automation-docs/`.

> **Quy tắc cứng:** chế độ Live Advisor **không bao giờ** gửi input (chuột/bàn phím) tới game, **không đọc/ghi bộ nhớ**, không DLL injection/hook tự viết, không né anti-cheat, không che giấu bot, không cày phần thưởng/tài khoản. Live sản phẩm chỉ **nhóm A/B** (`personal_local`, D-5); nhóm C realtime **không xây trên live**. Bật Live trên game thật: `policy_review.md` có ngày + `riot_policy_acknowledged`. Overwolf/GEP/`game_config_tool` tắt mặc định / ngoài kế hoạch live hiện tại. Xem [SAFETY_AND_AUTHORIZATION.md](SAFETY_AND_AUTHORIZATION.md).

## Mục lục

| # | Tài liệu | Nội dung |
|---|---|---|
| 1 | [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) | Mục tiêu, 3 chế độ, quy trình 9 bước, phạm vi, quyết định 15/12/2026, thuật ngữ |
| 2 | [PROJECT_SPEC.md](PROJECT_SPEC.md) | FR-01…FR-41, NFR-01…NFR-16 (số liệu = mặc định `quality.*`), AT-1…AT-7 |
| 3 | [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) | Tầng, GameAdapter, state machine, nhận diện lai, ScanPlan, overlay backend, ADR-1…ADR-12, tham khảo CoachingTFT (§13) |
| 4 | [GAMEPLAY_WORKFLOW.md](GAMEPLAY_WORKFLOW.md) | 9 bước × 3 chế độ; stage fallback, spectating, mid-match |
| 5 | [MODULE_SPECIFICATION.md](MODULE_SPECIFICATION.md) | 23 module, interface/config/lỗi/test; ma trận phụ thuộc không vòng, 0 vi phạm tầng |
| 6 | [DATA_FLOW.md](DATA_FLOW.md) | `FieldReading` (schema_version 2), ActionIntent, MatchResult(timeline), Event; sequence; WS gồm `/ws/ingest/gep` |
| — | [DATA_STORAGE.md](DATA_STORAGE.md) | Catalog/meta paths, `meta_sync` (D-6 ĐỀ XUẤT), snapshot khoá khi bắt đầu trận |
| 7 | [CONFIGURATION.md](CONFIGURATION.md) | Config (policy.*, advisor.features.*, overlay.*, quality.*, game_config_tool.*, meta_sync.* ĐỀ XUẤT), V-01…V-26, scenario YAML |
| 8 | [TESTING_PLAN.md](TESTING_PLAN.md) | Unit/integration/e2e/replay benchmark/failure injection/safety S-01…S-22; ma trận profile × cờ; truy vết |
| 9 | [SAFETY_AND_AUTHORIZATION.md](SAFETY_AND_AUTHORIZATION.md) | policy_profile, Live A/B (D-5/D-6), guard G-01…G-19, allowlist, Overwolf/GEP, game_config_tool, quyền riêng tư |
| — | [policy_review.md](policy_review.md) | Mẫu kiểm chứng chính sách (ngày để trống cho chủ dự án) |
| 10 | [CURSOR_IMPLEMENTATION_GUIDE.md](CURSOR_IMPLEMENTATION_GUIDE.md) | Cấu trúc repo (`code/`), quy ước, luật cho Cursor, **prompt từng phase** |
| 11 | [ROADMAP.md](ROADMAP.md) | Phase P0–P7, task theo module, milestone, acceptance |
| + | [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md) | Câu hỏi còn mở (OQ-01…OQ-19 trừ phần đã đóng) + câu hỏi đã đóng ở v2 |
| + | [QA_REPORT.md](QA_REPORT.md) | Kết quả kiểm tra nhất quán v2 |
| + | [AUDIT_P1_P5.md](AUDIT_P1_P5.md) | Rà soát code P1–P5 vs docs / an toàn / stub (16/12/2026) |
| + | [CHANGELOG_V2.md](CHANGELOG_V2.md) | Thay đổi v1 → v2 theo R-xx / RV-xx / quyết định 15/12/2026 |
| + | [research/COACHINGTFT_TEARDOWN.md](research/COACHINGTFT_TEARDOWN.md) | Phân tích công khai CoachingTFT: kiến trúc, rủi ro chính sách, khuyến nghị R-01…R-17 |

## Thứ tự đọc
- **Chủ dự án**: PROJECT_OVERVIEW → CHANGELOG_V2 → OPEN_QUESTIONS → SAFETY (§2) → ROADMAP.
- **Cursor**: README → SAFETY → CURSOR_IMPLEMENTATION_GUIDE → tài liệu của phase (bảng §2 trong guide).

## Quy ước
- Viết tiếng Việt; thuật ngữ/định danh giữ tiếng Anh. Tên module, state, event, error code, config key, model là **chuẩn** — không đổi tên khi triển khai.
- Nội dung chưa được xác nhận: **ĐỀ XUẤT – CHỜ XÁC NHẬN (OQ-xx)**.
- Ví dụ code/YAML trong tài liệu là **hợp đồng minh hoạ**, không phải mã triển khai.
- Đường dẫn `config/`, `data/`, `layouts/`… tương đối `code/`; package Python tính từ `code/apps/backend/src/tft_automation/` (RV-01).
- Thứ tự ưu tiên khi mâu thuẫn: SAFETY > PROJECT_SPEC > MODULE_SPEC/DATA_FLOW/CONFIGURATION > còn lại.
- Không dùng lại mã, model hay dữ liệu meta của CoachingTFT/bên thứ ba; dữ liệu tự tạo từ nguồn công khai.

## Tóm tắt kiến trúc
Decision modules thuần (Item/Resource/Augment) ra `ActionIntent` → `ActionController` (nơi duy nhất thực thi/route; feature gate theo `FeaturePolicy`) → `SimulatorAdapter.execute` (tự động) **hoặc** `AdvisorOutput` (gợi ý). Adapter replay/live **không có** `execute`. Nhận diện lai (template+NCC / classifier ONNX / digit-OCR) trả `FieldReading` theo `ScanPlan` của phase. Nguồn trạng thái live: `vision` (mặc định) | `gep` | `hybrid`. Session Manager sở hữu mọi transition: `IDLE → INITIALIZING → QUEUEING → LOADING → IN_GAME{PLANNING, AUGMENT_SELECT, COMBAT, CAROUSEL} → GAME_OVER → RECORDING → QUEUEING | SESSION_END`, lỗi → `RECOVERING` → quay lại hoặc `ERROR`, `STOPPED` từ mọi trạng thái.
