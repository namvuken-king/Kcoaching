# OPEN_QUESTIONS – Câu hỏi còn mở / ĐỀ XUẤT – CHỜ XÁC NHẬN (v2)

Trong toàn bộ bộ tài liệu, mọi nội dung chưa được bạn xác nhận đều mang nhãn **ĐỀ XUẤT – CHỜ XÁC NHẬN (OQ-xx)**. Hệ thống được thiết kế để đổi các lựa chọn này **qua config/scenario/catalog**, không cần sửa kiến trúc. Cột "Mặc định đang dùng" là giá trị Cursor sẽ triển khai nếu bạn chưa trả lời.

> **v2 (15/12/2026)**: đã hợp nhất nghiên cứu CoachingTFT (R-01…R-17) và 4 quyết định của bạn ngày 15/12/2026 (xem CHANGELOG_V2.md). Câu hỏi đã đóng nằm ở §B.

## A. Câu hỏi còn mở

| ID | Câu hỏi | Mặc định đang dùng trong tài liệu | Tác động nếu đổi | Chặn phase |
|---|---|---|---|---|
| OQ-02b | **Overwolf GEP làm StateSource tuỳ chọn** (vẫn chỉ đọc). **Quyết định 15/12/2026: chấp nhận như adapter tuỳ chọn**; còn chờ: điều khoản Overwolf, phê duyệt app, phạm vi sự kiện GEP cho TFT, độ ổn định giữa các mùa | `live.state_source: vision` (mặc định); `gep` hoặc `hybrid` chỉ khi V-24/V-25 (cần `overwolf_approval_ref`) | Thêm `adapters_gep` + `StateIngest`; hợp đồng `GameState` không đổi | P6 (tuỳ chọn) |
| OQ-03 | **Định dạng kịch bản và chiến lược kinh tế**: YAML? Quy tắc level-up/roll theo stage, mốc lãi, mua tướng khi sàn thiếu, luật gắn item, bán khi bench đầy? | YAML; luật cấu hình được (CONFIGURATION §7); ví dụ chỉ minh hoạ | Nội dung `scenarios/*.yaml` và test bảng | P3 |
| OQ-04 | **Tiêu chí chọn augment**: priority list + tier list + comp-fit (trọng số)? Hay danh sách cố định? Có theo đội hình mục tiêu không? | Điểm = w_priority·priority + w_tier·tier + w_comp·comp_fit | Chỉ `augment_selection` + scenario | P3 |
| OQ-05 | **Báo cáo**: chỉ số và định dạng? | placement, duration, số hành động, lỗi/recovery, accuracy, **timeline theo round (R-13)**, `policy_profile`; JSON + Markdown + HTML | `reporting` | P7 (P2 lưu thô) |
| OQ-06 | **TFT set, độ phân giải client, ngôn ngữ client**; nguồn catalog (Community Dragon / Data Dragon) và điều khoản dùng dữ liệu; `round_schedule`, vòng augment/carousel/item-select, kinh tế của set. **Không dùng meta/model CoachingTFT (bản quyền – quyết định 15/12/2026)** | Chưa xác định; catalog `fixture_mini`; nền chuẩn 1080p + `en_US` làm giá trị mẫu | Catalog, layout profile, dataset, simulator rules | P1 (catalog), P5 |
| OQ-08 | **Phạm vi frontend** và các **chỉ tiêu số**: trần `max_matches_per_session=100`, ngưỡng accuracy, hiệu năng, ≥ 500 frame dataset. Từ v2 các ngưỡng là **mặc định ở `quality.*`** (RV-06), không phải hằng cứng | Theo FR-23/24 và `quality.*` (ĐỀ XUẤT) | Mức công việc P4–P6; tiêu chí nghiệm thu | P4 |
| OQ-09 | **Thông báo mốc `surrender_at_stage` / `milestone_notice` ở Live Advisor** (mở rộng ở v2: thông báo mốc nói chung, không chỉ 3-5). Hiện thực hoá thành **thông báo trung tính**, không khuyến nghị đầu hàng; đầu hàng chỉ có ở simulator (SAFETY §1.2). Bạn đồng ý, hay tắt hẳn? | Thông báo trung tính, thuộc nhóm C (tắt mặc định), tắt được qua scenario | `advisor_output`, `gameplay_scenario` | P6 |
| OQ-10 | **Ai sở hữu `PLACE_UNIT`** (đặt tướng lên sàn)? | Resource Management; `board_hint` thuộc nhóm C | Nếu tách `BoardManagement`: thêm module thuần, hợp đồng `ActionIntent` không đổi | P3 |
| OQ-11 | **Cổng tuân thủ chính sách – BLOCKER của P6**: (a) `safety.riot_policy_acknowledged` + `docs/policy_review.md` ghi ngày kiểm chứng; (b) `policy_profile` ∈ {`study_only` (mặc định), `personal_local`, `riot_approved`}; nhóm C chỉ bật ở `riot_approved`; (c) dùng Overwolf (overlay/GEP) cần thêm `policy.overwolf_approval_ref` (phê duyệt Overwolf + tuân thủ chính sách Riot). Ai chịu trách nhiệm kiểm chứng và xin phê duyệt? | Có đủ (a)(b)(c); chưa có `policy_review.md` ⇒ P6 chỉ chạy trên replay | Bước vận hành trước khi chạy live; có thể quyết định không phát hành Live Advisor realtime | P6 |
| OQ-12 | **Công nghệ overlay**: **Quyết định 15/12/2026**: `overlay.backend=window` (mặc định; cửa sổ top-level click-through, Electron/Tauri chọn ở P6) và `overwolf` (tuỳ chọn, chỉ qua nền tảng chính thức; hook/DLL tự viết vẫn CẤM). Còn mở: Electron hay Tauri cho backend `window`; có thật sự cần backend `overwolf` không | `window` | Chỉ frontend/`code/apps/overlay*` | P6 |
| OQ-13 | **Simulator có nên render khung hình** để chạy recognition end-to-end không? | Không; simulator đưa `GameState` trực tiếp (ADR-4) | Thêm việc ở simulator + dataset tổng hợp | P7+ |
| OQ-15 | **Chủ sở hữu carousel / item-select / `board_hint`**: có gán `PICK_CAROUSEL`, `PICK_ITEM_CHOICE` cho Item Management và `PLACE_UNIT`→`board_hint` cho Resource Management (nhóm C) không? | Có (ĐỀ XUẤT), tắt mặc định | Chỉ phân công module thuần; hợp đồng không đổi | P3 |
| OQ-17 | **`clip_recorder`** (R-13): có chấp nhận ghi clip cục bộ opt-in để làm dataset (che tên, retention, không upload)? | Tắt mặc định; cần `privacy.store_frames=true` | Module phụ; ảnh hưởng retention | P5 |
| OQ-18 | **`window_locator`** (R-15): chỉ 4 hàm đọc (rect, DPI, monitor, borderless?) với allowlist riêng có được duyệt không? | Có (ĐỀ XUẤT) | Allowlist SAFETY §5; chất lượng căn overlay | P6 |
| OQ-19 | **`game_config_tool`** (sửa `game.cfg` để WindowMode borderless – quyết định 15/12/2026 cho phép như tiện ích người dùng kích hoạt): cần **xác minh điều khoản Riot** về sửa tệp cấu hình; nếu không rõ ⇒ người dùng tự đổi borderless trong game | Tắt mặc định (`game_config_tool.enabled=false`); `allowed_keys=[WindowMode]`; chỉ khi game tắt; backup + xác nhận + log + restore | Package riêng, G-16, S-21 | P6 (tuỳ chọn) |

## B. Câu hỏi đã đóng ở v2 / v2.1

| ID | Kết luận | Căn cứ |
|---|---|---|
| OQ-01 | **Đã chốt**: Python 3.12 + FastAPI + pydantic v2 (core); React + TypeScript (dashboard/overlay); package `tft_automation`; mã dưới `code/`; `.cursor/` + `.github/` ở gốc repo | R-17; xác nhận chủ dự án khi bắt đầu P0 (v2.1) |
| OQ-02 | **Đã chốt: nhận diện lai theo loại đối tượng** – template+NCC (icon cố định), anchor+classifier ONNX nhỏ (thẻ phức tạp), digit templates/OCR vùng nhỏ (số); engine/classifier cụ thể chọn bằng benchmark. Model **tự huấn luyện**, không dùng model CoachingTFT. Câu hỏi phụ GEP chuyển thành OQ-02b | R-02, R-10, R-11; quyết định 15/12/2026 |
| OQ-07 | **Đã đóng**: không có tài liệu/repo cũ để đối chiếu; bộ tài liệu viết từ bàn giao, không chờ tài liệu cũ nữa. Nếu sau này có, ghi nhận như thay đổi yêu cầu | RV-09 |
| OQ-14 | **Đã đóng**: Live không có `max_matches`; khoá `live.max_matches_advised` (`null` mặc định = không giới hạn) → `SessionRecord.advise_limit`. **v2.1**: khi trận thứ N đã `RESULT_RECORDED`, phiên **kết thúc ngay** (`SESSION_END`, `session_end_reason=ADVISE_LIMIT`) — giống `LIMIT_REACHED` ở simulator; **không** có trạng thái "tắt gợi ý nhưng vẫn quan sát" | RV-04, RV-03; quyết định chủ dự án 15/12/2026 (v2.1) |
| OQ-16 | **Đã đóng**: phân nhóm A (`static_reference`) / B (`post_game_report`) / C (8 cờ realtime) đúng SAFETY §2.2; B bật được ở `personal_local`; C chỉ ở `riot_approved` | R-14; quyết định chủ dự án 15/12/2026 (v2.1) |

## Ghi chú về các điểm đã chốt (không còn là câu hỏi)
- 9 bước nghiệp vụ, 9 module lõi, nguyên tắc thiết kế, mục tiêu 20 trận, **môi trường hybrid** (simulator tự động hoàn toàn + replay + live advisor chỉ-đọc), quy tắc cứng "Live không gửi input, không đọc/ghi bộ nhớ", mô hình "decision brain dùng chung" là **đã chốt**.
- **Quyết định người dùng 15/12/2026**: (1) overlay injection chỉ qua nền tảng Overwolf chính thức, tuỳ chọn, cần phê duyệt; DLL injection/hook tự viết vẫn cấm; GEP chấp nhận như StateSource tuỳ chọn chỉ đọc. (2) `game.cfg` chỉnh qua tiện ích riêng `game_config_tool` (chỉ khi game tắt, sao lưu, xác nhận, log, restore). (3) Không dùng model/meta của CoachingTFT. (4) Live không gửi chuột/phím và không đọc/ghi bộ nhớ; tự động hoá chỉ ở simulator.
- **v2.1 – ADVISE_LIMIT**: Live + `advise_limit` đạt sau trận N → `SESSION_END` ngay với `session_end_reason=ADVISE_LIMIT` (DATA_FLOW §2.4, ARCH §5.1).
- Tech stack triển khai (chốt khi bắt đầu P0): Python 3.12 + FastAPI + pydantic v2; React + TypeScript; package `tft_automation`; mã dưới `code/`; `.cursor/rules/` và `.github/workflows/` ở gốc repo.
- Thành phần đã xác nhận: Safety Guard, Config, Data Catalog, GameAdapter, Simulator, API, Dashboard/Overlay (xem PROJECT_OVERVIEW §4, MODULE_SPEC §1). Còn ĐỀ XUẤT: `window_locator`, `clip_recorder`, `adapters_gep`, `overlay_overwolf`, `game_config_tool`.
