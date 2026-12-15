# QA_REPORT – Báo cáo kiểm tra chất lượng tài liệu (v2)

Ngày thực hiện: 2026-12-15 (UTC+7). Phạm vi: 14 tài liệu của v2 (11 tài liệu chính + README + OPEN_QUESTIONS + QA_REPORT) + CHANGELOG_V2 + research/COACHINGTFT_TEARDOWN. Phương pháp: script tự động (TypeScript + Python/PyYAML) trên toàn bộ tệp, kết hợp rà soát thủ công. Báo cáo này thay thế QA_REPORT của v1; kết quả v1 (14 hạng mục) được chạy lại đầy đủ trên v2.

## 1. Kiểm tra đã chạy lại trên v2

| # | Kiểm tra | Cách làm | Kết quả cuối |
|---|---|---|---|
| 1 | **Đủ yêu cầu đã chốt + 4 quyết định 15/12/2026** | Đối chiếu OVERVIEW/SPEC/SAFETY/CHANGELOG; mỗi quyết định có vị trí trong tài liệu (CHANGELOG §1) | Đạt |
| 2 | **Placeholder/fence** | Quét ký tự placeholder ` còn sót; đếm cặp code fence mỗi tệp | 0 placeholder, fence cân bằng ở mọi tệp |
| 3 | **ID nằm trong dải hợp lệ** | Whitelist: FR-01…41, NFR-01…16, AT-1…7, S-01…22, I-01…17, E-01…10, F-01…27, B-01…09, G-01…16, V-01…26, OQ-01…19 (+OQ-02b), ADR-1…12 | 0 ID ngoài dải |
| 4 | **Cụm dải cũ (stale range)** | Regex: G-01…G-1[0-4], S-01…S-14 (không kèm S-16…S-22), V-01…V-23, AT-1…AT-6, F-01…F-18, FR-01…FR-28, NFR-01…NFR-14, §10.4, B-01…B-07, I-01…I-10, capture.fps, `end_reason` trần | Phát hiện 25 khớp; 6 chỗ lỗi thật (F-01…F-18 ×3, V-01…V-23, `end_reason` trần, ý nghĩa đổi tên advise_limit) → đã sửa (§2); các khớp còn lại hợp lệ (`live.max_matches_advised` là tên khoá đúng; "S-01…S-14" luôn kèm "S-16…S-22"); 0 lỗi còn lại |
| 5 | **Test ID** | 85 test ID (S/I/E/F/B) được định nghĩa trong TESTING_PLAN; mọi ID được nhắc (kể cả mở rộng dải "X-01…X-nn") đều có định nghĩa | 0 test ID treo (S-15 là checklist có chủ đích) |
| 6 | **Truy vết yêu cầu → test** | 57 yêu cầu (FR-01…FR-41 gồm cả FR-29…41 mới, NFR-01…NFR-16) đối chiếu cột 1 bảng TESTING §12 | 57/57 có test; 0 FR/NFR được nhắc mà chưa định nghĩa |
| 7 | **Quy tắc V / guard G / AT / OQ** | V-01…V-26 (26/26 có hàng định nghĩa); G-01…G-16 (16/16 trong SAFETY §4); AT-1…AT-7; mọi OQ được nhắc đều có hàng trong OPEN_QUESTIONS (mở hoặc đã đóng) | Đạt |
| 8 | **Tham chiếu chéo §** | Script đối chiếu mọi cụm "<TÀI LIỆU> §n.m" với heading thật của tệp đích (bỏ qua heading trong code fence) | 1 tham chiếu hỏng (MODULE_SPEC → TESTING §3.2) → sửa thành §7; 0 còn lại |
| 9 | **Config key** | Parse PyYAML khối `base.yaml` (185 key lá) và đối chiếu bảng CONFIGURATION §6 (cho phép hàng gộp "a / b / c", "prefix.*", "{...}") + quét mọi `section.key` trong các tài liệu | 2 lệch (`action.conflict_resolution` có trong bảng, thiếu ở base.yaml; `simulator.fault_injection.profile` thiếu ở bảng) → đã sửa; 0 key lạ. Còn nhãn i18n `recognition.weak` (không phải config key – là khoá vi.json) |
| 10 | **Nhất quán token IN HOA** | 102 token backtick (EventType, ErrorCode, state, ActionType…); token chỉ xuất hiện ở 1 tài liệu được rà thủ công | 21 token đơn lẻ đều hợp lệ (định nghĩa ở DATA_FLOW, hoặc giá trị enum/tên tệp/tín hiệu OS) |
| 11 | **Ma trận phụ thuộc (đọc ngược từ bảng MODULE_SPEC §12)** | Parse ma trận: 23 package, 92 cạnh; DFS chu trình; kiểm tra mỗi cạnh đi xuống tầng thấp hơn | 0 chu trình, 0 vi phạm tầng |
| 12 | **Phụ thuộc cấm** | Từ chính ma trận | `game_config_tool` không bị module nào import (kể cả `bootstrap` – G-16); `simulator` chỉ do `bootstrap` import; `adapters_live_advisor` chỉ import shared/config/app_logging; 3 decision module chỉ import `shared`; `action_controller` không import adapter/simulator; `game_state_recognition` không import adapter |
| 13 | **Rà soát an toàn (đường tới "thực thi")** | Decision → ActionController (feature gate theo FeaturePolicy) → `ExecutableAdapter` (chỉ simulator). Live/replay: executor=null. Không có API input ở Overwolf overlay/GEP (S-22); `game_config_tool` chỉ ghi `WindowMode`, chỉ khi game tắt (S-21) | Không đường nào dẫn tới input/đọc-ghi bộ nhớ ở live |
| 14 | **Rà soát state machine** | SM là chủ duy nhất transition/event (RV-02); `match_end_reason` ≠ `session_end_reason` (RV-03); mermaid ↔ bảng ↔ test | Đạt |
| 15 | **Nhất quán chính sách mặc định** | Mọi nơi nhắc profile/cờ: mặc định `study_only`, nhóm C tắt, V-18…V-20, bảng TESTING §10.1 | Đạt |
| 16 | **Tính đầy đủ CHANGELOG_V2** | R-01…R-17 và RV-01…RV-09 đều có hàng với ≥ 1 vị trí được tìm thấy bằng nhãn id trong tài liệu | 26/26 có vị trí |

## 2. Lỗi/thiếu sót phát hiện trong QA v2 và đã sửa

| # | Vấn đề | Sửa |
|---|---|---|
| 1 | TESTING F-12 dùng `end_reason=ERROR` (tên cũ) | → `session_end_reason=ERROR` (RV-03) |
| 2 | TESTING §8.1 ghi V-01…V-23 | → V-01…V-26 |
| 3 | TESTING §12 (FR-19) và §13 ghi F-01…F-18 | → F-01…F-27 |
| 4 | MODULE_SPEC §3 trỏ TESTING §3.2 (không tồn tại) cho chiến lược huấn luyện | → TESTING §7 |
| 5 | `action.conflict_resolution` có ở bảng §6 nhưng thiếu trong `base.yaml` | Thêm `conflict_resolution: priority` vào khối `action` (RV-07) |
| 6 | `simulator.fault_injection.profile` có ở `base.yaml` nhưng thiếu ở bảng §6 | Gộp vào hàng `enabled / profile` |
| 7 | OQ-14 / CHANGELOG / GUIDE mô tả sai "đổi tên `live.advise_limit`" – thực tế khoá config giữ `live.max_matches_advised`, ánh xạ sang `SessionRecord.advise_limit` | Sửa lại 3 chỗ cho khớp CONFIGURATION/DATA_FLOW |
| 8 | CURSOR_GUIDE còn tham chiếu G-01…G-12, S-01…S-14, V-01…V-17, AT-1…AT-6, F-01…F-18, `end_reason` (v1) | Cập nhật toàn bộ (G-01…G-16, S-01…S-14 + S-16…S-22, V-01…V-26, AT-1…AT-7, F-01…F-27) |
| 9 | CHANGELOG ghi "23 module" lẫn app JS | Làm rõ: 23 package backend trong ma trận; `overlay_overwolf`/`dashboard` là app JS ngoài ma trận |

(Các lỗi v1 §2 đã sửa ở v1 vẫn giữ nguyên trong v2.)

## 3. Các quyết định thiết kế cần lưu ý (không phải lỗi)

1. **Chính sách là ràng buộc kiến trúc** (R-01): mặc định `study_only`, mọi tính năng realtime tắt; bật cần profile + cổng OQ-11. Có thể quyết định không phát hành Live Advisor realtime mà dự án vẫn có giá trị (simulator + replay + hậu trận).
2. **Hai ngoại lệ có kiểm soát theo quyết định 15/12/2026**: Overwolf overlay/GEP (qua nền tảng chính thức, cần phê duyệt) và `game_config_tool` (chỉ `WindowMode`, package riêng). Cả hai đều tắt mặc định và có guard/test riêng (G-15/G-16, S-21/S-22). **Điều khoản Overwolf và việc sửa `game.cfg` có phù hợp Riot ToS hay không chưa được kiểm chứng** (OQ-11, OQ-19) – cần chủ dự án xác minh trước khi bật.
3. **Không dùng model/meta/mã của CoachingTFT** (bản quyền) – tự huấn luyện từ dữ liệu công khai (R-10).
4. **Mốc đầu hàng ở Live chỉ là thông báo trung tính** (OQ-09), thuộc nhóm C.
5. **Simulator cấp `GameState` trực tiếp** (OQ-13).
6. Số liệu chỉ tiêu (accuracy, latency, coverage…) là **mặc định `quality.*`** (RV-06), chưa hiệu chỉnh.

## 4. Hạn chế của lần QA này (cần lưu ý)

- Kiểm tra tự động dựa trên khớp định danh/regex và ma trận phụ thuộc khai báo; **không** thay thế review ngữ nghĩa của con người. Nhật ký CHANGELOG §6 chỉ chứa các chỉnh sửa ghi lại ở giai đoạn sau; các chỉnh sửa giai đoạn đầu được tổng hợp ở CHANGELOG §2–§3 theo nhãn id trong tài liệu (có thể thiếu chi tiết từng dòng).
- **Chưa có mã**: import-linter, allowlist, test S-xx mới chỉ được mô tả; chạy lại QA ở P7.
- **Chưa kiểm chứng chính sách Riot/Overwolf** (cố ý; SAFETY §2.3). Các trích dẫn điều khoản trong SAFETY §2.1 cần được chủ dự án mở lại nguồn gốc và ghi ngày vào `docs/policy_review.md`.
- Khả thi kỹ thuật của GEP cho TFT, độ ổn định giữa các mùa, và tỉ lệ nhận diện thực tế **chưa được đo** (OQ-02b, OQ-06).
- Ước lượng kích thước phase (S/M/L) là cảm tính.
