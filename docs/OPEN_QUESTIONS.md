# OPEN_QUESTIONS – Câu hỏi còn mở / ĐỀ XUẤT – CHỜ XÁC NHẬN (v2)

Trong toàn bộ bộ tài liệu, mọi nội dung chưa được bạn xác nhận đều mang nhãn **ĐỀ XUẤT – CHỜ XÁC NHẬN (OQ-xx)**. Hệ thống được thiết kế để đổi các lựa chọn này **qua config/scenario/catalog**, không cần sửa kiến trúc. Cột "Mặc định đang dùng" là giá trị Cursor sẽ triển khai nếu bạn chưa trả lời.

> **v2 (15/12/2026)**: đã hợp nhất nghiên cứu CoachingTFT (R-01…R-17) và 4 quyết định của bạn ngày 15/12/2026 (xem CHANGELOG_V2.md).  
> **v2.2 (16/12/2026)**: D-5 đóng OQ-11 / OQ-09 / OQ-15 (phạm vi live). **D-6 đã chốt** (cùng ngày): G-17…G-19 / S-23…S-26; `augment_stats_static` nhóm A mặc định tắt (enum P6); `meta_sync` phase static sau P1 / aggregator trước P6. Câu hỏi đã đóng nằm ở §B.

## A. Câu hỏi còn mở

| ID | Câu hỏi | Mặc định đang dùng trong tài liệu | Tác động nếu đổi | Chặn phase |
|---|---|---|---|---|
| OQ-02b | **Overwolf GEP làm StateSource tuỳ chọn** (vẫn chỉ đọc). **Quyết định 15/12/2026: chấp nhận như adapter tuỳ chọn**; còn chờ: điều khoản Overwolf, phê duyệt app, phạm vi sự kiện GEP cho TFT, độ ổn định giữa các mùa. **D-5: không lập kế hoạch bật trong phạm vi dự án hiện tại** | `live.state_source: vision` (mặc định); GEP tắt | Thêm `adapters_gep` + `StateIngest` nếu sau này đổi quyết định | — |
| OQ-03 | **Định dạng kịch bản và chiến lược kinh tế**: YAML? Quy tắc level-up/roll theo stage, mốc lãi, mua tướng khi sàn thiếu, luật gắn item, bán khi bench đầy? | YAML; luật cấu hình được (CONFIGURATION §7); ví dụ chỉ minh hoạ | Nội dung `scenarios/*.yaml` và test bảng | P3 |
| OQ-04 | **Tiêu chí chọn augment**: priority list + tier list + comp-fit (trọng số)? Hay danh sách cố định? Có theo đội hình mục tiêu không? | Điểm = w_priority·priority + w_tier·tier + w_comp·comp_fit | Chỉ `augment_selection` + scenario | P3 |
| OQ-05 | **Báo cáo**: chỉ số và định dạng? | placement, duration, số hành động, lỗi/recovery, accuracy, **timeline theo round (R-13)**, `policy_profile`; JSON + Markdown + HTML | `reporting` | P7 (P2 lưu thô) |
| OQ-06 | **TFT set, độ phân giải client, ngôn ngữ client**; nguồn catalog (Community Dragon / Data Dragon) và điều khoản dùng dữ liệu; `round_schedule`, vòng augment/carousel/item-select, kinh tế của set. **Không dùng meta/model CoachingTFT (bản quyền – quyết định 15/12/2026)** | Chưa xác định; catalog `fixture_mini`; nền chuẩn 1080p + `en_US` làm giá trị mẫu | Catalog, layout profile, dataset, simulator rules | P1 (catalog), P5 |
| OQ-08 | **Phạm vi frontend** và các **chỉ tiêu số**: trần `max_matches_per_session=100`, ngưỡng accuracy, hiệu năng, ≥ 500 frame dataset. Từ v2 các ngưỡng là **mặc định ở `quality.*`** (RV-06), không phải hằng cứng | Theo FR-23/24 và `quality.*` (ĐỀ XUẤT) | Mức công việc P4–P6; tiêu chí nghiệm thu | P4 |
| OQ-10 | **Ai sở hữu `PLACE_UNIT`** (đặt tướng lên sàn)? | Resource Management; trên **simulator** có thể gắn `board_hint` (nhóm C chỉ sim); **Live không có** `board_hint` (D-5 / OQ-15) | Nếu tách `BoardManagement`: thêm module thuần, hợp đồng `ActionIntent` không đổi | P3 |
| OQ-12 | **Công nghệ overlay**: **Quyết định 15/12/2026**: `overlay.backend=window` (mặc định; cửa sổ top-level click-through, Electron/Tauri chọn ở P6) và `overwolf` (tuỳ chọn nền tảng). **D-5: không lập kế hoạch bật Overwolf.** Còn mở: Electron hay Tauri cho backend `window` | `window` | Chỉ frontend/`code/apps/overlay*` | P6 |
| OQ-13 | **Simulator có nên render khung hình** để chạy recognition end-to-end không? | Không; simulator đưa `GameState` trực tiếp (ADR-4) | Thêm việc ở simulator + dataset tổng hợp | P7+ |
| OQ-17 | **`clip_recorder`** (R-13): có chấp nhận ghi clip cục bộ opt-in để làm dataset (che tên, retention, không upload)? | Tắt mặc định; cần `privacy.store_frames=true` | Module phụ; ảnh hưởng retention | P5 |
| OQ-18 | **`window_locator`** (R-15): chỉ 4 hàm đọc (rect, DPI, monitor, borderless?) với allowlist riêng có được duyệt không? | Có (ĐỀ XUẤT) | Allowlist SAFETY §5; chất lượng căn overlay | P6 |
| OQ-19 | **`game_config_tool`** (sửa `game.cfg` để WindowMode borderless – quyết định 15/12/2026 cho phép như tiện ích người dùng kích hoạt): cần **xác minh điều khoản Riot** về sửa tệp cấu hình; nếu không rõ ⇒ người dùng tự đổi borderless trong game | Tắt mặc định (`game_config_tool.enabled=false`); `allowed_keys=[WindowMode]`; chỉ khi game tắt; backup + xác nhận + log + restore | Package riêng, G-16, S-21 | P6 (tuỳ chọn) |

## B. Câu hỏi đã đóng ở v2 / v2.1 / v2.2

| ID | Kết luận | Căn cứ |
|---|---|---|
| OQ-01 | **Đã chốt**: Python 3.12 + FastAPI + pydantic v2 (core); React + TypeScript (dashboard/overlay); package `tft_automation`; mã dưới `code/`; `.cursor/` + `.github/` ở gốc repo | R-17; xác nhận chủ dự án khi bắt đầu P0 (v2.1) |
| OQ-02 | **Đã chốt: nhận diện lai theo loại đối tượng** – template+NCC (icon cố định), anchor+classifier ONNX nhỏ (thẻ phức tạp), digit templates/OCR vùng nhỏ (số); engine/classifier cụ thể chọn bằng benchmark. Model **tự huấn luyện**, không dùng model CoachingTFT. Câu hỏi phụ GEP chuyển thành OQ-02b | R-02, R-10, R-11; quyết định 15/12/2026 |
| OQ-07 | **Đã đóng**: không có tài liệu/repo cũ để đối chiếu; bộ tài liệu viết từ bàn giao, không chờ tài liệu cũ nữa. Nếu sau này có, ghi nhận như thay đổi yêu cầu | RV-09 |
| OQ-09 | **Đã đóng (D-5)**: Live **không** có `milestone_notice` (thông báo theo stage đang chơi = realtime). `surrender_at_stage` **chỉ tồn tại ở simulator**. Không khuyến nghị đầu hàng trên live | D-5; 16/12/2026 |
| OQ-11 | **Đã đóng (D-5)**: Live Advisor **chỉ nhóm A** (dữ liệu tĩnh/trước trận, người dùng tự mở) **và B** (ghi trận, phân tích hậu trận). **Không xây nhóm C** (gợi ý realtime theo state) cho live trong phạm vi dự án. Mục tiêu P6 = `personal_local`. Enum `riot_approved` **giữ** trong schema/test P0 nhưng **không** có tính năng nhắm tới và **không** lập kế hoạch xin duyệt. Chủ dự án chịu trách nhiệm kiểm chứng chính sách; Cursor tạo `docs/policy_review.md` dạng **mẫu** (ngày kiểm chứng **để trống**). Điều kiện bật Live: mẫu đã điền ngày + `safety.riot_policy_acknowledged=true`. Guard: mọi cờ C bị chặn trên live **bất kể** profile | D-5; SAFETY §2.2–§2.3; 16/12/2026 |
| OQ-14 | **Đã đóng**: Live không có `max_matches`; khoá `live.max_matches_advised` (`null` mặc định = không giới hạn) → `SessionRecord.advise_limit`. **v2.1**: khi trận thứ N đã `RESULT_RECORDED`, phiên **kết thúc ngay** (`SESSION_END`, `session_end_reason=ADVISE_LIMIT`) — giống `LIMIT_REACHED` ở simulator; **không** có trạng thái "tắt gợi ý nhưng vẫn quan sát" | RV-04, RV-03; quyết định chủ dự án 15/12/2026 (v2.1) |
| OQ-15 | **Đã đóng (D-5)**: `board_hint` / gợi ý carousel / item-select realtime **chỉ chạy trong simulator** (module thuần + EXECUTE). **Không** có trên live | D-5; 16/12/2026 |
| OQ-16 | **Đã đóng**: phân nhóm A / B / C đúng SAFETY §2.2. **Bổ sung D-5**: trên **live** chỉ A/B được xây; cờ C tồn tại trong schema nhưng bị chặn trên live (G-13) và không nằm trong kế hoạch sản phẩm live | R-14; 15/12/2026; D-5 16/12/2026 |

## Ghi chú về các điểm đã chốt (không còn là câu hỏi)
- 9 bước nghiệp vụ, 9 module lõi, nguyên tắc thiết kế, mục tiêu 20 trận, **môi trường hybrid** (simulator tự động hoàn toàn + replay + live advisor chỉ-đọc), quy tắc cứng "Live không gửi input, không đọc/ghi bộ nhớ", mô hình "decision brain dùng chung" là **đã chốt**.
- **Quyết định người dùng 15/12/2026**: (1) overlay injection chỉ qua nền tảng Overwolf chính thức, tuỳ chọn, cần phê duyệt; DLL injection/hook tự viết vẫn cấm; GEP chấp nhận như StateSource tuỳ chọn chỉ đọc. (2) `game.cfg` chỉnh qua tiện ích riêng `game_config_tool` (chỉ khi game tắt, sao lưu, xác nhận, log, restore). (3) Không dùng model/meta của CoachingTFT. (4) Live không gửi chuột/phím và không đọc/ghi bộ nhớ; tự động hoá chỉ ở simulator.
- **Quyết định D-5 (16/12/2026)**: Live chỉ A/B; không xây C trên live; P6 = `personal_local`; không plan `riot_approved` / Overwolf cho sản phẩm live hiện tại.
- **Quyết định D-6 (16/12/2026)**: meta từ Riot (Data Dragon + TFT API); luật không Legend WR / không scouting trong trận / không MMR → **G-17…G-19** + **S-23…S-25** (guard+test ở P6); **S-26** chốt cho `meta_sync`; `augment_stats_static` nhóm A mặc định tắt (enum/schema P6, chỉ bật khi `policy_review` §6 có ngày); phase: static sync **ngay sau P1**, aggregator **trước P6**, overlay A ở **P6**.
- **v2.1 – ADVISE_LIMIT**: Live + `advise_limit` đạt sau trận N → `SESSION_END` ngay với `session_end_reason=ADVISE_LIMIT` (DATA_FLOW §2.4, ARCH §5.1).
- Tech stack triển khai (chốt khi bắt đầu P0): Python 3.12 + FastAPI + pydantic v2; React + TypeScript; package `tft_automation`; mã dưới `code/`; `.cursor/rules/` và `.github/workflows/` ở gốc repo.
- Thành phần đã xác nhận: Safety Guard, Config, Data Catalog, GameAdapter, Simulator, API, Dashboard/Overlay (xem PROJECT_OVERVIEW §4, MODULE_SPEC §1). Còn ĐỀ XUẤT: `window_locator`, `clip_recorder`, `adapters_gep`, `overlay_overwolf`, `game_config_tool`.
