# PROJECT_OVERVIEW – TFT Automation (v2: kết hợp nghiên cứu CoachingTFT)

> **Phiên bản v2**: bộ tài liệu v1 được hợp nhất với nghiên cứu kiến trúc CoachingTFT (research/COACHINGTFT_TEARDOWN.md; chỉ ý tưởng kiến trúc, không sao chép mã/model/dữ liệu). Danh sách thay đổi: [CHANGELOG_V2.md](CHANGELOG_V2.md). Quyết định người dùng 15/12/2026 được ghi ở CHANGELOG_V2 và SAFETY §7.

> Tài liệu tổng quan. Đọc đầu tiên. Thuật ngữ kỹ thuật giữ nguyên tiếng Anh; mô tả bằng tiếng Việt.
> Quy ước nhãn: nội dung **đã chốt** không có nhãn. Nội dung chưa được người dùng xác nhận mang nhãn **ĐỀ XUẤT – CHỜ XÁC NHẬN (OQ-xx)**, tổng hợp trong [OPEN_QUESTIONS.md](OPEN_QUESTIONS.md).

## 1. Mục tiêu dự án

TFT Automation là hệ thống module hoá nhằm **tự động hoá một quy trình gameplay có cấu trúc rõ ràng** của Teamfight Tactics (TFT) và nghiên cứu **tính khả thi** của việc đó, với mục tiêu ban đầu là mô phỏng một phiên **20 trận** (`max_matches_per_session = 20`, có thể cấu hình).

Dự án có ba chế độ chạy (`adapter.type`), dùng chung một "bộ não quyết định" (decision brain):

| Chế độ | `adapter.type` | Dữ liệu vào | Đầu ra của quyết định | Ai thao tác |
|---|---|---|---|---|
| **Simulator** | `simulator` | Trạng thái có cấu trúc từ simulator TFT-like do dự án tự xây | `ActionIntent` được **thực thi** | Hệ thống (tự động 100%) |
| **Replay** | `replay` | Ảnh/video đã quay từ trận thật (có nhãn) | Intent chỉ được **ghi log/đánh giá**, không thực thi | Không ai (offline) |
| **Live Advisor** | `live_advisor` | Chụp màn hình **chỉ đọc** từ game TFT thật, realtime | Intent hiển thị thành **gợi ý** trên dashboard/overlay | **Con người** thực hiện mọi thao tác |

### Quy tắc cứng (HARD RULE)
Chế độ Live Advisor **không bao giờ gửi bất kỳ input nào** (chuột, bàn phím, đọc/ghi bộ nhớ, can thiệp network) tới game client. Không đọc memory, không thao túng packet, không né anti-cheat, không che giấu bot, không cày tài khoản/phần thưởng. Quy tắc này được **cưỡng chế bằng kiến trúc** (xem [SAFETY_AND_AUTHORIZATION.md](SAFETY_AND_AUTHORIZATION.md)): interface của adapter live **không có phương thức execute**, Action Controller chỉ route intent thực thi tới `SimulatorAdapter`.

**Bổ sung v2 – chính sách là ràng buộc kiến trúc (R-01)**: chính sách TFT của Riot hạn chế gợi ý dựa trên *game state hiện tại*. Vì vậy Live Advisor có `policy_profile` (`study_only` mặc định / `personal_local` / `riot_approved`) và cờ theo tính năng: nhóm **A tĩnh/trước trận** và **B hậu trận** bật sẵn; nhóm **C realtime theo state** (augment, shop, item, board, economy, carousel, item-select, milestone) **mặc định tắt**, chỉ bật khi có xác nhận theo SAFETY §2.

**Quyết định của người dùng 15/12/2026**: (1) overlay/GEP **qua nền tảng Overwolf chính thức** là backend tuỳ chọn (cần phê duyệt + tuân thủ Riot), DLL injection/hook tự viết vẫn cấm; (2) sửa `game.cfg` chỉ qua tiện ích `game_config_tool` do người dùng kích hoạt; (3) không tái sử dụng model/dữ liệu meta của CoachingTFT; (4) Live không gửi input/đọc ghi bộ nhớ; tự động hoá chỉ ở simulator.

## 2. Bối cảnh

- Người dùng đã có hai task trước (bộ đặc tả cho Cursor; quy trình tự động hoá thao tác trong một trận TFT). **OQ-07 đã đóng**: bộ tài liệu v1 là sản phẩm hợp nhất của chúng; v2 kết hợp thêm nghiên cứu CoachingTFT theo yêu cầu "kết hợp tài liệu cũ tạo bộ tài liệu mới có coaching TFT". Các tài liệu cũ (nếu còn) sẽ được so khớp ở phần OPEN_QUESTIONS nếu người dùng gửi.
- Lịch sử quyết định: ban đầu người dùng muốn tự động hoá trực tiếp trên game thật; sau thảo luận đã chốt phương án **hybrid**: tự động hoàn toàn trên simulator, gợi ý realtime (read-only) trên game thật, replay để phát triển/đo nhận diện.

## 3. Quy trình nghiệp vụ (9 bước – giữ nguyên)

| # | Bước | Module chính | Chi tiết |
|---|---|---|---|
| 1 | Khởi tạo phiên | Session Manager, Safety Guard, Config | [GAMEPLAY_WORKFLOW](GAMEPLAY_WORKFLOW.md) §1 |
| 2 | Tham gia trận | Session Manager, GameAdapter | §2 |
| 3 | Nhận diện trạng thái trận | Game State Recognition | §3 |
| 4 | Thao tác trang bị | Item Management → Action Controller | §4 |
| 5 | Sử dụng vàng theo kịch bản | Resource Management, Gameplay Scenario | §5 |
| 6 | Nhận diện và chọn lõi nâng cấp (augment) | Game State Recognition, Augment Selection | §6 |
| 7 | Theo dõi trạng thái trận | Session Manager, Game State Recognition | §7 |
| 8 | Kết thúc phiên | Session Manager | §8 |
| 9 | Ghi nhận kết quả, xuất báo cáo | Reporting, Logging | §9 |

## 4. Chín module (giữ nguyên) và thành phần bổ sung

**Chín module đã chốt:** Game State Recognition, Gameplay Scenario, Action Controller, Item Management, Resource Management, Augment Selection, Session Manager, Logging, Reporting.

**Thành phần bổ sung (đã xác nhận trong MODULE_SPECIFICATION §1, trừ các mục còn nhãn ĐỀ XUẤT):**

| Thành phần | Lý do cần |
|---|---|
| Safety Guard | Giới hạn số lần chạy, STOP khẩn cấp, chặn theo môi trường – yêu cầu thiết kế đã chốt cần một chủ sở hữu duy nhất |
| Config | "Không hardcode", cấu hình theo môi trường |
| Data Catalog | Danh sách champion/item/augment/trait theo từng TFT set |
| GameAdapter (SimulatorAdapter, ReplayAdapter, LiveAdvisorAdapter) | Tách nguồn dữ liệu/đích thực thi khỏi logic quyết định |
| Simulator (engine) | Môi trường chạy tự động hoá 20 trận |
| Dashboard/Overlay (frontend) | Bàn giao yêu cầu "tách frontend/backend" |
| API (backend gateway) | Cầu nối REST/WebSocket giữa frontend và Session Manager |
| `window_locator` (R-15), `clip_recorder` (R-13) | **ĐỀ XUẤT – CHỜ XÁC NHẬN (OQ-18, OQ-17)** — xác định client rect/DPI chỉ đọc; ghi clip opt-in cục bộ để tạo dataset |
| `adapters_gep` + `overlay_overwolf` (R-07, R-08; tuỳ chọn) | **ĐỀ XUẤT – CHỜ XÁC NHẬN (OQ-02b, OQ-12)** — StateSource GEP chỉ đọc và overlay Overwolf chính thức – cần phê duyệt |
| `game_config_tool` (R-15; tuỳ chọn) | **ĐỀ XUẤT – CHỜ XÁC NHẬN (OQ-19)** — tiện ích tách riêng đặt borderless trong `game.cfg` khi game tắt |

## 5. Kiến trúc tóm tắt

```mermaid
flowchart LR
  subgraph FE[Frontend]
    DASH[Dashboard / Overlay]
  end
  subgraph BE[Backend]
    API[API gateway]
    SM[Session Manager + State Machine]
    GS[Gameplay Scenario]
    GSR[Game State Recognition]
    DEC[Item / Resource / Augment - pure decisions]
    AC[Action Controller]
    SG[Safety Guard + FeaturePolicy]
    LOG[Logging]
    REP[Reporting]
  end
  subgraph AD[GameAdapter backends]
    SIM[SimulatorAdapter - executes]
    RPL[ReplayAdapter - read-only]
    LIVE[LiveAdvisorAdapter - read-only]
    GEP[GepStateSource - optional, read-only]
  end
  DASH <-->|REST + WebSocket| API
  API --> SM
  SM --> GS
  SM --> GSR
  SM --> DEC
  SM --> AC
  AC -->|execute| SIM
  AC -->|suggest| DASH
  GSR -.frames.-> RPL
  GSR -.frames.-> LIVE
  SM --> REP
  SG -.guards.-> SM
  SG -.guards.-> AC
```

Chi tiết: [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md).

## 6. Nguyên tắc thiết kế (đã chốt)

1. Không dồn mọi chức năng vào một file; mỗi module một package, giới hạn kích thước file (NFR-01).
2. Tách rõ frontend / backend / module xử lý.
3. State machine kiểm soát trạng thái phiên.
4. Có xử lý lỗi và phục hồi (RECOVERING → quay lại hoặc ERROR).
5. Logging chi tiết (JSONL có cấu trúc).
6. Cấu hình riêng cho từng môi trường (dev / test / sim / live-advisor).
7. Có giới hạn số lần chạy (`max_matches_per_session`).
8. Có STOP khẩn cấp.
9. Có unit test và integration test.
10. Không hardcode thông số có thể cấu hình.
11. Item/Resource/Augment là module **quyết định thuần** (pure); Action Controller là **nơi duy nhất** thực thi/route.

## 7. Phạm vi

**Trong phạm vi**
- Simulator TFT-like offline đủ luật để chạy 9 bước; chiến đấu được **đơn giản hoá** (định nghĩa ở [SYSTEM_ARCHITECTURE §7](SYSTEM_ARCHITECTURE.md)).
- Replay + bộ dữ liệu có nhãn + đo độ chính xác nhận diện.
- Live Advisor read-only: quan sát/ghi timeline/báo cáo hậu trận; gợi ý realtime **chỉ khi** `policy_profile` cho phép; overlay `window` (mặc định) hoặc Overwolf chính thức (tuỳ chọn).
- Nhận diện lai (template/NCC + classifier nhỏ ONNX + OCR vùng số) chạy ở tiến trình riêng; Data Catalog giàu theo set; giao diện tiếng Việt.
- Báo cáo JSON + Markdown/HTML (OQ-05).

**Ngoài phạm vi (cấm)**
- Gửi input tới game client thật; đọc bộ nhớ; chặn/sửa gói tin; né anti-cheat; che giấu bot; DLL injection/hook tự viết; telemetry; sao chép model/dữ liệu của bên thứ ba.
- Cày tài khoản/phần thưởng; chạy hàng loạt trên server live.
- Tính năng mới chưa được xác nhận (xem nhãn "ĐỀ XUẤT" ở từng tài liệu).

## 8. Đối tượng đọc và cách dùng bộ tài liệu

| Người đọc | Đọc theo thứ tự |
|---|---|
| Chủ dự án | PROJECT_OVERVIEW → OPEN_QUESTIONS → ROADMAP |
| Cursor (AI coding agent) | README → CURSOR_IMPLEMENTATION_GUIDE → tài liệu của phase đang làm (MODULE_SPECIFICATION, DATA_FLOW, CONFIGURATION) → TESTING_PLAN |
| Reviewer an toàn | SAFETY_AND_AUTHORIZATION → TESTING_PLAN §10 |

## 9. Thuật ngữ

| Thuật ngữ | Nghĩa |
|---|---|
| Augment (lõi nâng cấp) | Lựa chọn nâng cấp được đưa ra ở một số vòng cố định |
| Stage/Round (vd "3-5") | Giai đoạn–vòng trong trận TFT |
| GameState | Đối tượng trạng thái chuẩn hoá của trận ở một thời điểm |
| ActionIntent | "Ý định hành động" do module quyết định tạo ra, chưa thực thi |
| Suggestion | `ActionIntent` được chuyển thành gợi ý hiển thị (không thực thi) |
| GameAdapter | Interface nguồn dữ liệu/đích thực thi, có 3 backend |
| Tick | Đơn vị thời gian rời rạc của simulator |
| STOP | Tín hiệu dừng khẩn cấp, ưu tiên cao nhất |

## 10. Giả định và ràng buộc
- Tên TFT set, độ phân giải client, ngôn ngữ client **chưa xác định** (OQ-06); mọi thứ phụ thuộc set nằm trong Data Catalog và config, không nằm trong code.
- Tuân thủ chính sách ứng dụng bên thứ ba của Riot là **yêu cầu cần kiểm chứng** với tài liệu Riot đang công bố tại thời điểm triển khai. v2 trích dẫn diễn giải ngắn từ các trang công khai (SAFETY §2.1, trang Riot ghi cập nhật 07/03/2025) — **chủ dự án phải xác minh lại bản hiện hành**; OQ-11 là blocker của P6.
- Ngăn xếp: khuyến nghị **Python core + React** giữ nguyên; TypeScript toàn stack khả thi cho nhận diện dựa model nhỏ (R-17) — OQ-01: khuyến nghị đã gửi, chờ xác nhận cuối.
