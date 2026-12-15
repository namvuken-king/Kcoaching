# COACHINGTFT_TEARDOWN – Phân tích kỹ thuật ứng dụng CoachingTFT v1.2.53

> **Mục đích**: học cách một app "trợ lý TFT" thực tế được xây dựng (chức năng + kiến trúc) để thiết kế **Live Advisor** của dự án *TFT Automation* – chế độ **chỉ-đọc**: chụp/nhận diện → module quyết định → gợi ý trên overlay, **người chơi tự thao tác**.
> **Phạm vi**: chỉ nghiên cứu và mô tả. Tài liệu này **không** chứa mã nguồn, model hay dữ liệu của CoachingTFT (chỉ có tên định danh ngắn và vài dòng minh hoạ). Không chạy app, không gọi server của họ, không mở/giải mã model ONNX, không tìm cách vượt qua cơ chế bản quyền/thu phí/chống can thiệp (chỉ ghi nhận là chúng tồn tại).
> **Ngày phân tích**: 15/12/2026 (giờ Asia/Saigon). **Trạng thái**: nghiên cứu – chưa sửa bộ tài liệu chính; mục 9 là *đề xuất* để bạn duyệt.

---

## 0. Tóm tắt điều hành

1. **Là gì**: app Windows viết bằng Electron (+ React renderer), chạy trên nền **Overwolf (ow-electron)**, tiếng Việt, hiển thị overlay gợi ý cho TFT (hạng lõi, đánh dấu cửa hàng, chế tạo trang bị, đội hình ghim, đi chợ, cảnh báo chuỗi thua…). Có hai "edition" trong cùng một code: **overwolf** (dữ liệu trận từ Overwolf GEP, có quảng cáo/Tebex) và **standard** (không cần Overwolf, chỉ đọc màn hình).
2. **Nguồn dữ liệu = lai (hybrid)**: (a) **Overwolf GEP** cho trạng thái có cấu trúc (round/stage, vàng/máu/cấp, cửa hàng, bàn cờ + bench kèm sao và trang bị, carousel, lõi đã chọn, sự kiện round/battle/match); (b) **thị giác máy tính** cho thứ GEP không có: **hàng thẻ lõi** (detector + classifier ONNX), **khay đồ** (template matching), nút reroll/cửa hàng (template matching), và ở edition standard cả đồ trên tướng (tìm thanh máu + template matching).
3. **Vision pipeline** (đã đọc code): capture bằng `desktopCapturer` → `getUserMedia` → `<video>` ẩn (15 fps; 8 fps chế độ máy yếu) → cắt vùng bằng canvas → tensor → **onnxruntime** trong *utility process* (DirectML GPU, fallback CPU). Lõi: detector YOLO-style 1 lớp (640×640 letterbox) tìm 3 thẻ → cắt 224×224 → classifier **472 lớp** → map alias → tên/hạng. Trang bị: **zero-mean NCC** trên mẫu 24×24×3 (thư viện mẫu dựng từ icon, không phải CNN).
4. **Logic gợi ý** phần lớn là **luật cục bộ** trên dữ liệu bảng (tier list, comps, item builds, combat-stats) tải từ server của họ + file JSON đi kèm; AI chat/AI review là server-side (SSE).
5. **Có gửi input vào game không?** **Không tìm thấy bằng chứng.** Không có API gửi phím/chuột, không đọc/ghi bộ nhớ tiến trình, không DLL injection do code của họ thực hiện (overlay injection do **gói overlay của Overwolf** làm). Native API duy nhất chạm cửa sổ game là **đọc** (foreground window/client rect). Có **một** chỗ ghi file của game: nút "chuyển Không viền" sửa `WindowMode` trong `game.cfg` khi game đang tắt (xem §6).
6. **Phát hiện quan trọng nhất cho dự án của bạn – chính sách Riot**: trang chính sách TFT của Riot Developer Relations (cập nhật 07/03/2025, tôi đọc hôm nay) ghi rõ app **không được** đưa ra gợi ý dựa trên **game state hiện tại** / "dynamic, real-time information" / "dictate player decisions", và Overwolf cấm hiển thị win rate/average placement của augment. Thiết kế Live Advisor hiện tại (gợi ý mua/đặt/chọn lõi theo state realtime) **rất có thể nằm ngoài phạm vi được chấp thuận**. Việc CoachingTFT tồn tại **không** chứng minh nó được phép (xem §7, §9 R-01).
7. **Top 5 khuyến nghị** (chi tiết §9): R-01 xử lý rủi ro chính sách bằng *policy profile* + tách tính năng thành tĩnh/hậu trận/realtime; R-02 chốt OQ-02 = vision lai (template/NCC + OCR + detector-classifier nhỏ cho lõi) chứ không cần model lớn; R-03/R-04 layout theo toạ độ chuẩn hoá 1080p + cadence quét theo phase thay vì fps cố định; R-05 thêm margin/second-best/weak + xác nhận nhiều frame ("không đoán"); R-07 overlay là cửa sổ riêng click-through **+ loại overlay khỏi frame capture** (tránh vòng phản hồi) — **không** dùng Overwolf overlay vì mâu thuẫn SAFETY §7.

---

## 1. Nhận dạng ứng dụng

| Mục | Giá trị quan sát được |
|---|---|
| Tên / phiên bản | CoachingTFT 1.2.53 (`coachingtft-desktop`) |
| Runtime | Electron 44.x qua **ow-electron**; `overwolf.packages = ["gep","overlay"]` |
| Renderer (cửa sổ chính) | React 19 (bundle `dist/`, 4 file), phục vụ qua HTTP server cục bộ `127.0.0.1:3967` (cũng nhận callback đăng nhập) |
| Main process | ~70 module JS (~570 KB minified) trong `electron/` – mỗi tính năng một module |
| Inference | `onnxruntime-node` 1.30 (DirectML + CPU), chạy trong `utilityProcess` riêng |
| Model | 3 file ONNX **đã mã hoá lúc lưu trữ** (`*.onnx.bin`, ~8.6–10.6 MB mỗi file). **Tôi không mở/giải mã** → mọi thông tin model trong tài liệu này suy ra từ **code nạp/giải mã output + file class list dạng text**, không từ metadata ONNX |
| Dữ liệu đi kèm | class list (`classes_board.txt` 45 dòng trang bị; `classes_augment_visual.txt` 472 lớp lõi), alias/tên lõi, thư viện mẫu khay đồ (`bench_items.json/.bin` ~440 KB), `combat-stats.json`, dữ liệu riêng Mùa 19 (mở khoá, phần thưởng, trait, emblem) |
| Phân phối | `electron-updater` (feed generic `api.coachingtft.vn/desktop/overwolf`), kiểm tra chữ ký Authenticode + publisher; có biến thể Microsoft Store; có `elevate.exe` |
| Cấu hình người dùng | `desktop-prefs.json`, `hotkeys.json`, `ow-overlay.json`, `pinned-panel.json`, `item-tray.json` (trong userData) |

**Hai edition (cờ `RULES` trong `overwolf.js`)** – điểm rất đáng học về *feature-flag theo kênh phân phối*:

| Cờ | edition **overwolf** | edition **standard** |
|---|---|---|
| nguồn dữ liệu trận | GEP | chỉ màn hình |
| `augmentOverlay` / `liveCraft` | bật | bật |
| `inGameAiChat` | **tắt** | tắt (trong build này) |
| `hudBalanceBar`, `craftTitle` | **tắt** | – (mặc định bật) |
| quảng cáo / thanh toán | bật / Tebex | tắt / web |
| ghi chú trong code | "bản nộp Overwolf không có" một số chức năng khi chạy thử | "chỉ đọc màn hình, không can thiệp vào game — không cần Overwolf" |

> Ý nghĩa: cùng một code nhưng **tập tính năng bị cắt theo kênh/chính sách**. Đây là mẫu tốt cho "policy profile" của bạn (R-01).

---

## 2. Danh mục tính năng (người dùng thấy gì, khi nào)

| # | Tính năng (module) | Người dùng thấy | Khi nào | Dữ liệu vào |
|---|---|---|---|---|
| 1 | **Overlay hạng lõi** (`augment-overlay`) | Huy hiệu hạng (S/A/B/C…) dưới từng thẻ lõi; "chưa nhận chắc" nếu độ tin cậy thấp; có thể xếp hạng *theo đội hình đang ghim* | Vòng chọn lõi (theo bảng stage 2-1, 3-2, 4-2 + khi thấy hàng thẻ); tự ẩn sau khi chọn | Vision (detector+classifier) + tier list từ server |
| 2 | **Gợi ý cửa hàng** (`shop-overlay`, `shop-locator`) | Đánh dấu ô cửa hàng: tướng lên sao, thuộc đội hình giai đoạn 2, tướng 3–4 vàng, tướng địch 3 sao… | Từ round có cửa hàng; ẩn khi chọn lõi/carousel/đang xem bàn người khác | GEP `shop_pieces` + `board/bench`; template match nút reroll để biết cửa hàng đang hiện |
| 3 | **Carousel** (`carousel-overlay`) | Chấm điểm/hạng từng tướng-trang bị đang quay; cờ "lên sao", "chủ lực" | Vòng carousel (tối đa ~90 s) | GEP `carousel_pieces` + đội hình ghim |
| 4 | **Chọn đồ** (`item-select-overlay`) | Huy hiệu hạng trang bị + tướng phù hợp trên màn chọn đồ | Khi GEP phát `item_select`; đóng khi `picked_item` | GEP + tier list trang bị |
| 5 | **Khay đồ / chế tạo** (`item-tray`, `bench-items`, `bench-suggest`; phím Alt+W) | Danh sách "ghép ngay được", "còn thiếu 1 mảnh", "trùng hiệu ứng", ✓ đã xong | Trong trận, theo khay đồ đọc từ màn hình | Vision (template NCC) + đội hình ghim |
| 6 | **Bảng ghim đội hình** (`pinned-panel`; Alt+Q) | Chọn/ghim comp, xem formation, tìm kiếm, comp "gợi ý" tự suy ra từ bàn cờ | Trước & trong trận | API comps + GEP/vision board |
| 7 | **Hướng dẫn sớm** (`early-guide`) | Gợi ý formation sớm theo đồ đang có | Trước mốc 3-2 | item builds + khay đồ |
| 8 | **Flex mode** (`flex-mode`) | Gợi ý đổi bài theo đồ/lõi/kinh tế ("rich", vàng tới cấp 9) | Từ 3-2 | GEP `me` (vàng, cấp) + item tier list |
| 9 | **Collab comp** (`collab-comp`) | Kế hoạch theo cấp (level/roll/econ/hold) cho comp đặc thù Mùa 19 | Theo stage | dữ liệu Mùa 19 + combat-stats |
| 10 | **Thanh cân bằng** (`balance-overlay`, `team-balance`) | Thanh ước lượng tank/damage của đội | Trong trận (tắt ở edition Overwolf) | combat-stats + đội hình |
| 11 | **Cảnh báo chuỗi thua** (`streak-alert`) | Thông báo ngắn | Mốc 2-6 khi thua ≥4 | GEP `round_outcome` |
| 12 | **Quà/mở khoá/Hyperpop/True Damage** (`reward-`, `unlock-`, `hyperpop-`, `bling-reader`) | Icon + bảng quà theo cơ chế Mùa 19 | Theo cơ chế set | dữ liệu set + OCR Windows (Bling) |
| 13 | **Chat AI trong trận** (`ai-chat-overlay`; Alt+A) | Hộp hỏi nhanh | *Tắt trong build này* (`RULES.inGameAiChat`); prompt nêu rõ **"app không đọc dữ liệu trận"** | server SSE |
| 14 | **Ghi hình + dòng thời gian + review sau trận** (`match-recorder`, `match-timeline`, `match-milestones`, `match-report`, `match-review`) | Video MP4 (ghi từ chính luồng capture), mốc từng round, báo cáo, AI review | Sau trận | GEP events + hạng (từ lịch sử Riot do người dùng/IPC cấp) |
| 15 | Tiện ích | Nhắc phím tắt, kiểu overlay (cỡ/độ mờ), tự thu nhỏ cửa sổ chính khi có 2 màn hình, chế độ máy yếu, Discord presence, đăng nhập/gói thành viên (tier: Free → Thách Đấu) | – | – |

**Hành vi UI chung**: overlay là cửa sổ trong suốt, `alwaysOnTop "screen-saver"`, **click-through** (`setIgnoreMouseEvents(true)`) trừ các panel tương tác; vị trí tính theo tỉ lệ `chiều cao/1080` và neo vào **tâm ngang** màn hình; tự **ẩn panel** khi đang chọn lõi/carousel để không che thẻ; phím tắt qua `globalShortcut` (đăng ký lắng nghe, người dùng đổi được).

---

## 3. Kiến trúc

### 3.1 Sơ đồ tổng quan

```mermaid
flowchart LR
  subgraph Game["TFT client (app không gửi input)"]
    GW["Cửa sổ game"]
  end
  subgraph OW["Overwolf packages (bên thứ ba)"]
    GEP["GEP: sự kiện/info trận"]
    OVL["overlay: vẽ cửa sổ lên game"]
  end
  subgraph Main["Electron main process"]
    ST["screen-stream + game-area + game-focus"]
    DET["onnx-detector → ort-process (utilityProcess)"]
    BI["bench-items / board-items / shop-locator"]
    OWM["overwolf.js: chuẩn hoá GEP → state"]
    PH["game-phase / stage-memory"]
    SUG["bench-suggest / shop / carousel / flex / early-guide / team-balance"]
    WIN["ow-overlay + từng overlay window"]
    NET["API client: comps, tier list, AI, ping"]
    LOG["app-log, health-log, ram-log"]
  end
  subgraph UI["Renderer React (cửa sổ chính)"]
    R["Settings / pinned comps / history"]
  end
  GW -- pixels --> ST --> DET --> SUG
  ST --> BI --> SUG
  GW -- events --> GEP --> OWM --> PH --> SUG
  NET --> SUG
  SUG --> WIN --> OVL --> GW
  Main <-->|"IPC desktop:*"| UI
```

### 3.2 Module main-process theo trách nhiệm

| Nhóm | Module tiêu biểu | Trách nhiệm |
|---|---|---|
| Khởi động & vòng đời | `boot`, `main` (~1.5k dòng sau format, điều phối: nạp module, IPC, cửa sổ, tray) | Composition root thực dụng; khởi tạo tuần tự, mỗi bước bọc try/log ("khởi tạo nhận diện", "khay đồ", "chat AI"…) |
| Nguồn dữ liệu GEP | `overwolf` | Đăng ký game ID (3 ID: TFT/PBE…), bật feature `match_info, bench, board, store, carousel`, chuẩn hoá thành state (`inMatch`, `board`, `held`, `lineup`…), **watchdog**: GEP im lặng → xin lại feature tối đa 3 lần (mỗi 45 s), round "đứng" 150 s → xin lại; phát hiện game chạy quyền admin → yêu cầu relaunch quyền admin |
| Capture & hình học | `screen-stream`, `capture-reader`, `game-area`, `game-focus`, `game-config`, `screen-scale`, `second-screen` | Luồng video màn hình → cắt vùng; tính vùng client của game (windowed/borderless/multi-monitor, DPI); đọc foreground window; phát hiện tiến trình game |
| Nhận diện | `onnx-detector`, `ort-process`, `model-store`, `bench-items`, `board-items`, `shop-locator`, `bling-reader` (+ `ocr-windows.ps1`) | Xem §4 |
| Trạng thái pha | `game-phase`, `stage-memory`, `match-timeline` | Suy ra "đang chọn lõi/carousel/xem bàn người khác", stage tối thiểu theo cấp |
| Logic gợi ý | `bench-suggest`, `shop-overlay`, `carousel-overlay`, `item-select-overlay`, `flex-mode`, `early-guide`, `collab-comp`, `team-balance`, `streak-alert` | Xem §5 |
| Cửa sổ/overlay | `ow-overlay` (+ `overlay-style`, `hud-layout`, `icon-drag`, `hotkeys`, `hotkey-reminder`) | Tạo cửa sổ qua gói overlay của Overwolf (`registerGames`, `requestGameInjection`, passthrough), hoặc cửa sổ Electron thường ở edition standard |
| Bảo vệ vùng capture | `capture-guard` | Ẩn *chính overlay của app* khỏi ảnh chụp ở vùng thẻ lõi để classifier không "nhìn thấy" overlay của mình (xem R-07) |
| Dịch vụ từ xa | `ai-stream`, `usage-ping`, `feature-gate`, `checkout-window`, `ad-identity`, `updater`, `update-signature`, `external-links`, `discord-presence` | Gọi API, SSE, ping sử dụng (installId + version + inMatch), phân quyền theo gói, thanh toán, quảng cáo (edition Overwolf), cập nhật |
| Quản lý tài nguyên | `perf-mode`, `idle-release`, `ram-log`, `health-log` | Hồ sơ hiệu năng normal/low; **tự chuyển máy yếu** khi trung vị suy luận lõi >300 ms (8 mẫu); nhả model/capture khi rảnh |
| Ghi hình/review | `match-recorder`, `mp4-append`, `mp4-finalize`, `match-review`, `match-report`, `match-milestones` | Ghi MP4 từ chính luồng capture, dựng timeline, báo cáo |
| Nhật ký | `app-log`, `overlay-log` | Xem 3.5 |

### 3.3 Renderer & IPC
- Renderer cửa sổ chính là SPA React; giao tiếp qua `contextBridge.exposeInMainWorld("desktopApi")` → ~88 kênh `desktop:*` (`ipcMain.handle/on`), ví dụ `desktop:overlay-start/stop/status`, `desktop:bench-set`, `desktop:panel-set-comp`, `desktop:hotkeys-set`, `desktop:update-check`, `desktop:detect` (chẩn đoán model).
- Các overlay window dùng `nodeIntegration:true, contextIsolation:false` và IPC nội bộ riêng (`stream:*`, `carousel:drag-start`, `tray:render`…). *Không nên bắt chước* cấu hình này cho overlay của bạn (R-16).

### 3.4 Cấu hình, cập nhật
- Prefs JSON phẳng trong userData; cờ môi trường chỉ cho dev (`COACHINGTFT_ORT_PROVIDER`, `TFT_MODEL_DIR`, `COACHINGTFT_EDITION`…).
- Cập nhật: `electron-updater` generic feed; có vẻ có cơ chế yêu cầu phiên bản tối thiểu (suy từ tên hàm, chưa xác minh), có nút hoãn, kiểm tra **chữ ký Authenticode + publisher** trước khi cài; gói Overwolf (gep/overlay) tự cập nhật qua Overwolf, app có watchdog 90 s "chưa gói nào sẵn sàng → relaunch package manager".

### 3.5 Logging & chẩn đoán
- `main.log` trong userData, thêm dòng ISO-time, **cắt nửa đầu khi >512 KB**; crash handler (uncaughtException, child-process-gone kèm RAM trống).
- Log GEP: lần đầu thấy mỗi `feature/key` (chỉ độ dài), **mẫu payload đã lọc** (chỉ cho qua giá trị khớp regex an toàn, còn lại thay bằng "…"), tối đa 300 dòng "đo thường"/trận; **báo cáo sức khoẻ mỗi 5 phút** ("round 12 s trước (n), cửa hàng chưa có…").
- Có nút "đọc báo cáo log" cho người dùng gửi hỗ trợ.

### 3.6 Dịch vụ từ xa (chỉ liệt kê tên miền/đường dẫn quan sát được trong code; **không gọi**)
| Domain | Dùng cho |
|---|---|
| `api.coachingtft.vn` | REST `/api/public/tft/{comps, comp-tierlist-items, augment-tier-list, augment-comps, item-tier-list, champion-tier-list, champions, items, special-items, balance-changes, comp-update-history, recommend, champion-item-builds}`; `/api/public/ai/chat/stream` & `ai/match-review/stream` (SSE); `/api/public/desktop/ping`; `/api/public/app-features/me`; `/api/auth/login`, `/api/membership*`, `/api/wallet*`, `/api/notifications*`, `tebex/return`, `feedback` |
| `coachingtft.vn` / `www.coachingtft.vn` | ảnh icon (`/tft/set18/items/…`, `/champions/set19/…webp`), `/du-lieu/set19-phan-thuong.json`, trang tải app |
| `electron-updates.overwolf.com` | feed cập nhật kênh Overwolf |
| `raw.communitydragon.org` | ảnh/dữ liệu (renderer) |
| `wsrv.nl`, `cdn.dak.gg`, `tftplus.org` | proxy ảnh / ảnh phần thưởng (trang gợi ý web trong renderer) |
| `aka.ms`, YouTube, Discord | liên kết hỗ trợ/cộng đồng |

---

## 4. Thu thập dữ liệu: GEP vs. màn hình

### 4.1 Bảng nguồn theo từng thông tin

| Thông tin | edition Overwolf | edition standard | Ghi chú |
|---|---|---|---|
| Có đang trong trận / bắt đầu / kết thúc | GEP `match_start`, `match_end`, `match_state`, `match_id` | tiến trình game (`tasklist`: TFTClient-Win64-Shipping / League of Legends) + foreground window | |
| Stage-round ("3-2"), loại round (PvE/PvP/Augment/Carousel) | GEP `round_type` | suy luận từ vision (thấy hàng thẻ lõi/cửa hàng) | `game-phase` có đường dự phòng khi GEP không báo "round chọn lõi" |
| Vàng / máu / cấp / XP | GEP `me` | **không dùng** (prompt AI nói rõ không đọc) | `stage-memory` dùng *cấp* để suy ra stage tối thiểu (cấp 5→stage 2, 6→3, 8→4) |
| Cửa hàng (5 ô) | GEP `shop_pieces` | – | vị trí ô tính từ hằng số layout |
| Bàn cờ & bench: tướng, sao, **trang bị đang đeo**, vị trí | GEP `board_pieces`, `bench_pieces` | vision: tìm **thanh máu xanh** của tướng mình (run màu 25–110 px, cao 2–7 px) rồi template-match 3 ô đồ dưới thanh máu | Round 1-1 (kỳ ngộ) có dữ liệu bàn/bench chưa phải của người chơi → code giữ lại tới 1-2 |
| **Khay đồ** (10 ô) | *Không có trong GEP* → vision | vision | code ghi chú rõ: "Overwolf không cung cấp dữ liệu khay đồ" |
| **Hàng thẻ lõi (3 thẻ)** | vision | vision | detector + classifier (§4.3) |
| Lõi đã chọn | GEP `picked_augment` / `me` (đếm số lõi để biết "chọn xong") | – | dùng để hiện lại panel |
| Carousel | GEP `carousel_pieces` | – | |
| Chọn đồ (armory…) | GEP `item_select`, `picked_item` | – | có chống "dữ liệu cũ gửi lại khi mở app giữa trận" |
| Kết quả round, battle start/end | GEP `round_outcome`, `round_end`, `battle_*` | – | |
| Đang xem bàn người khác | GEP `board_spectate` | – | để ẩn khay đồ |
| Hạng cuối trận | lịch sử Riot (cấp qua IPC `recorder-riot`) hoặc suy luận từ GEP | – | |

> **GEP features thực tế được bật**: `["match_info","bench","board","store","carousel"]` (giao với danh sách GEP báo cho game). Tài liệu Overwolf liệt kê thêm `me`, `roster`, `live_client_data`, `augments`… (xem docs Overwolf – tôi đã đối chiếu bảng key công khai).

### 4.2 Capture
- **Cách chụp**: cửa sổ ẩn 16×16 gọi `navigator.mediaDevices.getUserMedia` với `chromeMediaSource:"desktop"` (nguồn từ `desktopCapturer`, **màn hình chính**, độ phân giải = `size × scaleFactor`), vẽ `<video>` lên canvas để `drawImage(sx,sy,sw,sh → dw,dh)` + `getImageData` → buffer RGBA gửi về main qua IPC. Cũng có `grabBand` (lấy 1 dải rộng rồi cắt nhiều ô — giảm số lần đọc pixel) và `grabPng`.
- **Tần suất luồng**: `captureFps` **15** (chế độ máy yếu **8**). Quét không chạy full-frame liên tục mà theo **từng detector có nhịp riêng** (bảng dưới).
- **Hình học**: `game-area` phân biệt toàn màn hình / cửa sổ (windowed, borderless) / màn hình phụ, tính `origin` + `pixels` + `bounds`; toạ độ layout là **hằng số ở nền 1080p**, nhân `height/1080`, neo **tâm ngang**; cửa sổ game lấy qua một tiến trình PowerShell **chỉ đọc** (`GetForegroundWindow`, `GetClientRect`, `ClientToScreen`, kèm DPI-aware), poll 250 ms.
- **Vòng phản hồi (self-capture)**: `capture-guard` ẩn overlay của chính app khỏi ảnh chụp ở vùng thẻ (`setContentProtection` hoặc API tương đương của gói overlay) để classifier không đọc nhầm overlay.

| Detector / tác vụ | Nhịp quét (normal / low) | Điều kiện kích hoạt |
|---|---|---|
| Lõi (detector+classifier) | poll 300 ms; nhanh 250 ms; xác nhận 75 ms; yên lặng 1200 ms / (500, 400, 140, 2000) | khi **round chọn lõi** (bảng stage `2-1, 3-2, 4-2`; thêm `1-4, 3-1, 4-1` – vai trò chưa rõ, có vẻ là round liền kề) hoặc thấy hàng thẻ; sau khi chọn xong → giãn 1 s |
| Khay đồ | 500 ms, xác nhận 150 ms / (900, 250) | khi trong trận và khay đồ đang hiển thị (ẩn khi xem bàn người khác) |
| Đồ trên tướng (standard) | rảnh 1000 ms; **burst** 250 ms trong 3 s sau thay đổi; xác nhận 150 ms | |
| Nút reroll / cửa hàng | 400 ms, tối đa 60 s | để biết "hết hàng thẻ lõi, đã thấy cửa hàng" → hiện lại panel |
| Foreground window | 250 ms | luôn |

### 4.3 Pipeline nhận diện lõi (đã đọc code; không mở model)

```mermaid
flowchart TD
  A[Frame 15fps] --> B["Cắt dải trung tâm: rộng ±0.56H, cao 28%→52% H"]
  B --> C{Đã biết 3 anchor thẻ?}
  C -- chưa --> D["Letterbox 640×640 (pad 114/255) → detector 1 lớp 'augment' (conf 0.35, NMS IoU 0.45)"]
  C -- rồi --> E["Fixed-slot: 3 ô ở tâm ±0.372H, cy 0.376H, size 0.151H"]
  D --> F["Cắt từng thẻ → 224×224 RGB"]
  E --> F
  F --> G{Cache thumbnail giống thẻ trước?}
  G -- có --> I["Dùng lại kết quả"]
  G -- không --> H["Classifier 472 lớp → top1/top2 + prob"]
  H --> J{prob ≥ 0.5?}
  J -- không --> K["weak: 'chưa nhận chắc' – không gán hạng"]
  J -- có --> L["alias → tên/ID chuẩn → tra hạng"]
  I --> L
```

Chi tiết quan trọng cho thiết kế:
- **Detector** (`tft_augment_det`): 1 lớp. Output đọc theo layout kiểu YOLOv8 `[1, 4+nc, N]` (4 kênh box cx,cy,w,h + điểm theo lớp, **không có objectness**); code **kiểm tra `kênh == 4 + số lớp`** và ném lỗi nếu lệch ("lệch model/class") → *kiểm tra hợp đồng model–class lúc chạy*. Vùng lớn hơn 640 được **tile** (chồng lấn 96 px); NMS theo lớp.
- **Classifier** (`tft_augment_cls`): input 224×224, output vector xác suất, lấy **top-1 và top-2**; ngưỡng `0.5` → `weak`; `second`/`secondScore` được giữ để debug.
- **Tên → ID**: file alias map nhiều biến thể ID của cùng một lõi (`DA_18_X`, `TFT9_Augment_X`, `TFT_Augment_X`…) và file tên (VI + EN). Lớp **không thuộc set hiện tại** (`augment_old_season`) → coi là "chưa nhận chắc" thay vì đoán.
- **Chạy suy luận**: `utilityProcess` (`ort-process`) tách khỏi main; provider `dml` (GPU) cho detector, **classifier ép CPU**; có watchdog "dựng/chạy thử trên GPU bị treo/văng" → ghi nhớ `cpuOnly` và fallback; `enableMemPattern:false`, `sequential` cho DirectML. Timings từng bước (grab/det/crops/cls) được log.
- **Chống chạy thừa**: `frameSig` (băm khung) để bỏ qua frame y hệt; cache phân loại theo **thumbnail 8×8 trung bình màu** + vị trí cx (TTL ngắn).
- **Tự giảm tải**: trung vị 8 lần suy luận >300 ms → bật hồ sơ máy yếu ("quét thưa hơn, không lưu ảnh chụp").
- **Model "board"** (`tft_board_yolo`, 45 lớp *trang bị* thành phần/hoàn chỉnh): được nạp khi khởi động và truy cập được qua IPC chẩn đoán `desktop:detect`; **tôi không thấy** luồng sản xuất nào dùng nó cho gợi ý (luồng đồ-trên-tướng dùng thanh máu + template). *Không chắc* — có thể là di sản/dev.

### 4.4 Template matching cho khay đồ & đồ trên tướng
- **Khay đồ**: dải cạnh trái (nền 1080p: x 0–72, y 240–820), **10 ô** kích thước 46 px, bước 54 px; có dò cột lệch ±vài px; mỗi ô lấy ô vuông **32×32, cắt viền 4 → lõi 24×24×3**, chuẩn hoá **zero-mean/unit-norm** rồi tích vô hướng với thư viện mẫu (= **NCC**). Ngưỡng nhận ~**0.88** *và* cách top-2 một khoảng (margin), cần **xác nhận nhiều lần liên tiếp**; mẫu "bỏ qua" (vật không phải trang bị) lưu riêng.
- **Thư viện mẫu**: dựng offline bằng script (metadata ghi `build_bench_templates.py` + `add_bench_set19.py` bổ sung 23 mẫu Mùa 19; nguồn ảnh không nêu rõ), phát hành dạng `json + bin`; có bước **prune mẫu mùa cũ**; danh sách "bỏ qua" cắt từ ảnh game thật.
- **Đồ trên tướng (standard)**: tìm thanh máu theo màu (G ≥140, G−R ≥70, G−B ≥70) → từ góc thanh máu suy ra 3 ô đồ (24 px, bước 26) → cùng bộ NCC.
- **Nút reroll**: NCC trên ảnh xám 0.5× so với một mẫu cố định, quét lệch ngang −170…+70 px (ngưỡng 0.6).
- **Số/chữ**: chỉ dùng OCR Windows (`Windows.Media.Ocr` qua PowerShell, một tiến trình giữ stdin/stdout) cho bộ đếm đặc thù set (Bling). Không OCR vàng/máu (lấy từ GEP).

---

## 5. Logic quyết định/gợi ý

| Gợi ý | Cách tính (quan sát) | Dữ liệu |
|---|---|---|
| Hạng lõi | tra **tier list** (S/A/B/C/…) theo tên đã chuẩn hoá; ưu tiên **hạng theo comp đang ghim** (bị khoá theo gói); thử thêm hậu tố cấp I/II/III; không có → "chưa xếp hạng" | server `augment-tier-list`, `augment-comps` + file tên |
| Chế tạo trang bị | **luật cục bộ thuần**: từ comp ghim lấy danh sách đồ hoàn chỉnh/chủ lực → so với số mảnh đang có (đếm component, xử lý cặp trùng) → trạng thái `done / craft / part / need / dup`; sắp theo vai trò (chủ lực > chống chịu > phụ); **nhóm hiệu ứng trùng** (sunder/shred/wound) để không gợi ý 2 món cùng loại; ưu tiên "đồ có hiệu ứng" khi giai đoạn muộn | comps + khay đồ |
| Cửa hàng | đánh dấu ô nếu tướng thuộc "danh sách giai đoạn" của đội hình (stage 2, 3–4 vàng, 3 sao) hoặc **lên sao** (có ≥2 bản 1★/2★ trên bàn+bench); bộ nhớ stage từ cấp | GEP + comps |
| Carousel | điểm = trọng số tier × (chủ lực / trong comp / phụ) + điểm lên sao (bench vs board) + tier trang bị trong ô; sắp theo tier → điểm → giá → số đồ | GEP + comps + item tier |
| Flex | % phù hợp của các bài có thể chuyển theo đồ đang có + lõi + kinh tế (vàng, "goldTo9", "rich") | item tier list, builds |
| Cân bằng đội | **mô hình HP hiệu dụng × DPS** từ chỉ số cơ bản + trang bị (`combat-stats.json`) → tỉ lệ tank/damage | file cục bộ |
| Cảnh báo chuỗi thua | luật ngưỡng (2-6, ≥4 thua) | GEP |
| AI chat / AI review | **server** (LLM, SSE). Chat chỉ nhận comp ghim + đồ khay + lõi trên màn hình, *cố ý không gửi vàng/máu/cấp* | server |

> Kết luận: phần "thông minh" thật sự nằm ở **dữ liệu meta từ server** (tier list, comps). Client chủ yếu là **bộ quy tắc xác định** + hiển thị → dễ test, phù hợp mô hình "Decision modules là hàm thuần" của bạn.

---

## 6. Có gửi input vào game không? – Bằng chứng

**Kết luận: không thấy dấu hiệu gửi input hay đọc/ghi bộ nhớ.**

Đã kiểm tra (toàn bộ `electron/*.js`, `dist/`, `node_modules` của asar):
- Không có: `SendInput`, `mouse_event`, `keybd_event`, `SetCursorPos`, `SendKeys`, `PostMessage`, `SetForegroundWindow`, `SetWindowsHookEx`, `GetAsyncKeyState`, `ReadProcessMemory`/`WriteProcessMemory`/`OpenProcess`, `robotjs`, `nut-js`, `uiohook`, `ffi/koffi`, `AutoHotkey`, `webContents.sendInputEvent` (các lần khớp tìm kiếm đều là chuỗi vô hại như `parentPort.postMessage` hay "…OpenProcess…" trong thư viện).
- **Tiến trình con** chỉ có: (1) PowerShell đọc foreground window/client rect; (2) PowerShell chạy `Windows.Media.Ocr`; (3) `tasklist`; (4) `whoami /groups` và `Start-Process -Verb RunAs` để relaunch quyền admin; (5) PowerShell `Get-AuthenticodeSignature` kiểm tra bản cập nhật.
- Phím tắt (Alt+C/Q/W/A/E) chỉ **đăng ký lắng nghe** (`globalShortcut`) để mở/đóng overlay – không phát phím.
- Overlay edition Overwolf **chặn input của người dùng khi cần click** (sự kiện `game-input-interception-changed: canInterceptInput/exclusive`) – tức *nhận* input của người chơi cho UI của overlay, không *tạo* input.

**Hai điểm cần nêu để công bằng**:
1. **Injection**: gói **overlay của Overwolf** *tiêm* vào tiến trình game để vẽ (`requestGameInjection`, `inject()`, `game-injected`). Việc này do Overwolf thực hiện (nền tảng được Riot cho phép), không phải code CoachingTFT – nhưng với tiêu chí của **SAFETY §7** ("không dùng hook đồ hoạ/DLL injection") thì đây **là** injection.
2. **Ghi file của game**: nút "Chuyển Không viền" sửa dòng `WindowMode` trong `game.cfg` (có sao lưu `.bak`, chỉ khi game đang tắt). Không phải input, nhưng là *ghi vào thư mục game* – dự án của bạn nên **không làm** (R-15).

---

## 7. Quan sát về tuân thủ (compliance)

### 7.1 Trong code CoachingTFT
- Dùng **Overwolf** (nền tảng overlay/telemetry được Riot chấp nhận cho LoL/TFT) cho edition chính; đăng ký đúng ID game TFT (3 ID, gồm PBE); xử lý "game chạy admin thì Overwolf không đọc được".
- Có **tách edition** để *cắt tính năng theo kênh*: ở edition Overwolf tắt chat AI trong trận, thanh cân bằng HUD, tiêu đề chế tạo; chuỗi giao diện ghi "bản nộp Overwolf không có" chức năng bật lại khi chạy thử. (Lý do cắt **không** được nêu trong code → chỉ suy đoán là do chính sách kênh.)
- Prompt AI chat tuyên bố rõ **không đọc dữ liệu trận** (vàng/máu/cấp/vòng) – một lựa chọn thiết kế có chủ ý.
- Edition standard tự mô tả: "chỉ đọc màn hình, không can thiệp vào game".
- **Không** có đoạn nào trích chính sách Riot/Vanguard trong code.
- Telemetry: ping định kỳ (~3 phút, có jitter) gửi `installId` (UUID), `version`, `edition`, `inMatch`; có quảng cáo + định danh quảng cáo ở edition Overwolf. (*Bài học quyền riêng tư – NFR-10.*)
- Các thành phần **thương mại hoá / bảo vệ** tồn tại (gói thành viên theo tier, feature gate theo gói, cửa sổ thanh toán, chặn khởi động khi có cờ debug, kiểm tra chữ ký bản cập nhật, mã hoá model lúc lưu trữ, bảo vệ vùng capture). Tôi chỉ ghi nhận sự tồn tại; không phân tích cách vô hiệu hoá.

### 7.2 Chính sách công khai (đã đọc hôm nay – cần bạn xác minh lại trước khi dùng)
Nguồn: *Riot Developer Relations – Teamfight Tactics* (cập nhật 07/03/2025): https://support-developer.riotgames.com/hc/en-us/articles/22698732381587-Teamfight-Tactics ; *Overwolf – TFT Game Compliance Guidelines*: https://overwolf.github.io/start/game-compliance/teamfight-tactics ; *Vanguard FAQ for Third Party Applications* (Riot, 04/2024): https://www.riotgames.com/en/DevRel/vanguard-faq .

Điểm liên quan trực tiếp (diễn giải ngắn, **không phải tư vấn pháp lý**):
- Ví dụ use case **được duyệt**: "game overlays that provide **static data available prior to the game**", công cụ xem/tổng hợp lịch sử trận của chính mình; khuyến khích **phân tích trước/sau trận**.
- Use case **không được duyệt**: "apps that provide **dynamic, real-time information**", "apps that **dictate player decisions**", scouting đối thủ, và công cụ "bypass a skill test".
- Chính sách TFT chung: **không** được đưa gợi ý dựa trên *game state hiện tại* ("An app cannot make suggestions based on the player's current game state"); overlay trong trận không được có dữ liệu realtime làm thay đổi hành vi ngay ("go here now"); **không** theo dõi/dự đoán đối thủ; không hiển thị win rate của Legend/Augment (Overwolf thêm: không hiển thị **augment win rate** và **average placement**).
- Vanguard: không có allowlist; công cụ **đọc bộ nhớ** bị chặn; overlay/API/LCU dùng đúng cách vẫn hoạt động.

**Đối chiếu**: các tính năng thời gian thực của CoachingTFT (hạng lõi trên thẻ đang hiện, đánh dấu cửa hàng, gợi ý chế tạo/đổi bài theo bench & vàng hiện tại) gần với vùng mà các điều khoản trên nói tới. Tôi **không biết** trạng thái đăng ký/duyệt của họ với Riot, cũng không biết "tier" của họ được tính từ dữ liệu nào (server, không thấy được). Vì vậy **sự phổ biến của CoachingTFT không phải bằng chứng "được phép"**. Còn **kiến trúc** của họ vẫn là tham khảo kỹ thuật hữu ích.

---

## 8. Bảng ánh xạ: thành phần CoachingTFT → module của TFT Automation

| Thành phần CoachingTFT | Module / thành phần của bạn | Mức tương đồng & khác biệt |
|---|---|---|
| `screen-stream`, `capture-reader`, `game-area`, `game-focus` | **LiveAdvisorAdapter** (+ `window_locator` đề xuất) | Bạn dùng `mss` chụp theo vùng; cần thêm lớp xác định client rect/DPI/multi-monitor (R-03, R-15) |
| `overwolf.js` (GEP → state) | *(không có tương đương)* → có thể là một `StateSource` tuỳ chọn cạnh Game State Recognition | Bạn chọn vision thuần; GEP chỉ là tham chiếu schema (R-08) |
| `onnx-detector`, `ort-process`, `bench-items`, `board-items`, `shop-locator`, `bling-reader` | **Game State Recognition** (`LayoutProfile`, `ItemReader`, `AugmentReader`, `ShopReader`, `NumberReader`) | Khớp ý tưởng Reader-theo-vùng; cần bổ sung margin/weak/xác nhận nhiều frame (R-05) |
| `game-phase`, `stage-memory`, `match-timeline` | **Session Manager** (state machine observe) + phần suy luận stage của Recognition | Của họ là máy trạng thái *ngầm* trong nhiều module; của bạn tường minh hơn (tốt) |
| `bench-suggest` (đồ), `flex-mode`/`early-guide` (bài, kinh tế), shop marks | **Item Management**, **Resource Management** (PURE) | Họ cũng là hàm gần thuần trên dữ liệu bảng → ánh xạ tốt |
| Hạng lõi trong `augment-overlay` | **Augment Selection** (PURE) | Họ: tra bảng tier + comp; bạn: điểm = w·priority+w·tier+w·comp (OQ-04) |
| `carousel-overlay`, `item-select-overlay` | Augment/Item/Resource (các "ý định gợi ý" khác) → **AdvisorOutput** | Bạn chưa có use case carousel/item-select; thêm vào `round_schedule` nếu muốn |
| `ow-overlay` + các overlay window, `overlay-style`, `hud-layout` | **Dashboard/Overlay**, `advisor_output` sink `overlay` | Họ: Overwolf overlay; bạn: cửa sổ riêng click-through (OQ-12) |
| `hotkeys` | STOP hotkey listener (`api/hotkey_listener`) | Cùng nguyên tắc "đăng ký lắng nghe" |
| `app-log`, `health-log`, `ram-log`, `overlay-log` | **Logging** (`app_logging`) | Học: cắt log, sample payload có lọc, health summary (R-12) |
| `match-recorder`, `match-timeline`, `match-milestones`, `match-report`, `match-review` | **Reporting**, ReplayAdapter dataset | Học: timeline theo round + ghi clip cho dataset (R-13) |
| `perf-mode`, `idle-release` | NFR hiệu năng, `config` (profile) | R-04, R-11 |
| `RULES` (edition), `feature-gate` (gói) | **Safety Guard** + `config` `policy_profile` | Dùng cơ chế tương tự nhưng cho **chính sách**, không cho thương mại (R-01, R-14) |
| `updater`, `update-signature` | (ngoài phạm vi; ROADMAP P7+) | – |
| API `comps/tier-list/builds` + JSON đi kèm | **Data Catalog** (`data_catalog`) | Họ lấy meta từ server riêng; bạn dùng Community Dragon + tệp scenario (R-09) |
| `ai-stream`, `ai-chat` | *(ngoài phạm vi)* | Không khuyến nghị cho Live |
| *(không có)* | **Action Controller** (EXECUTE) | CoachingTFT **không** thực thi hành động nào – đúng chế độ `SUGGEST_ONLY` của bạn |
| *(không có)* | **Gameplay Scenario** | Họ không có kịch bản; "comp ghim" đóng vai trò gần nhất |
| *(không có)* | **Session Manager** giới hạn lượt / STOP | Không cần cho một trợ lý passive; bạn vẫn giữ theo OQ-14 |

---

## 9. Khuyến nghị cho bộ tài liệu (chỉ đề xuất – chưa sửa tài liệu)

Mức ưu tiên: **P0** = nên quyết trước khi viết code Live; **P1** = trước P5/P6; **P2** = tuỳ chọn.

| ID | Ưu tiên | Đề xuất | Tài liệu / mục / OQ |
|---|---|---|---|
| **R-01** | **P0** | **Xử lý rủi ro chính sách như một ràng buộc kiến trúc**: (a) thêm vào SAFETY §2 các điều khoản đã trích ở §7.2 và ngày kiểm chứng; (b) thêm khái niệm **`policy_profile`** (`study_only` = replay/simulator + hậu trận; `personal_local` = chỉ trên máy cá nhân, tắt gợi ý theo state realtime; `riot_approved` = chỉ bật khi có xác nhận bằng văn bản) và cờ theo tính năng: `advisor.features.{augment_hint, shop_marks, item_craft, carousel, economy_hint}` mặc định **tắt**; (c) tách tính năng Live thành 3 nhóm: *tĩnh/trước trận* (comp guide, bảng recipe), *hậu trận* (timeline, báo cáo), *realtime theo state* (cần duyệt); (d) nâng **OQ-11** từ "cổng vận hành" thành **blocker của P6** và mở rộng **OQ-09** (không chỉ 3-5) | SAFETY §2, §4 (thêm G-13: `policy_profile` khớp cờ tính năng), PROJECT_SPEC, CONFIGURATION §3/§5, OPEN_QUESTIONS OQ-09/OQ-11 |
| **R-02** | P0 | **Chốt OQ-02**: nhận diện lai theo loại đối tượng – *icon cố định* (khay đồ, ô trang bị, nút reroll) → **template + NCC** trên mẫu dựng từ catalog; *thẻ lõi* (nhiều lớp, art phức tạp) → detector nhỏ **hoặc** vị trí cố định (anchor) + **classifier** nhỏ; *số* (vàng/máu/cấp/stage) → **OCR chuyên dụng cho vùng nhỏ** hoặc template chữ số; *không* cần một detector lớn cho toàn màn hình. Giữ nguyên "CNN nhỏ khi cần" nhưng ghi tiêu chí chuyển (accuracy template < ngưỡng NFR-05) | OPEN_QUESTIONS OQ-02; SYSTEM_ARCHITECTURE §10; MODULE_SPECIFICATION §3 |
| **R-03** | P1 | **LayoutProfile theo toạ độ chuẩn hoá**: lưu rect ở nền 1080p, nhân `height/1080`, neo tâm ngang (thẻ lõi: ±0.37H quanh tâm); hỗ trợ `windowed/borderless/multi-monitor`, DPI-aware; cho phép **anchor học được** (từ lần detect đầu) và fallback về mặc định; thêm khoá `capture.target: window|monitor`, `capture.dpi_aware` | MODULE_SPEC §3 (LayoutProfile), CONFIGURATION §6, §8 (V-15) |
| **R-04** | P1 | **Cadence quét theo phase, không fps cố định**: thay `capture.fps: 2` bằng *profile* quét theo detector (lõi ~250–300 ms **chỉ trong round chọn lõi**; khay đồ ~500 ms; xác nhận 75–150 ms; giãn 1 s sau khi xong); capture theo **vùng cần** (`mss` region) thay vì full frame; thêm `frame_signature` để bỏ qua frame giống nhau và cache phân loại theo thumbnail. Thêm hồ sơ `low` tự bật khi trung vị suy luận > ngưỡng (họ: 300 ms/8 mẫu) | CONFIGURATION §3, §6 (`capture.*`, `recognition.*`); SYSTEM_ARCH §9; NFR-04/14 (OQ-08) |
| **R-05** | **P0** | **"Không đoán" cụ thể hoá**: mỗi trường nhận diện trả `{value, confidence, second_best, margin, weak}`; `weak` ⇒ `null` + nhãn "chưa nhận chắc" (UI), **không** gán hạng/gợi ý; yêu cầu **xác nhận N frame liên tiếp** trước khi đổi `GameState`; lớp nằm ngoài catalog của set hiện tại ("old-season") ⇒ weak. Thêm khoá `recognition.min_margin` và kiểm tra hợp đồng model–class lúc nạp (số kênh output = 4 + số lớp) | DATA_FLOW §2.1 (`confidence` → mở rộng), MODULE_SPEC §3, TESTING_PLAN (test "không đoán") |
| **R-06** | P1 | **Máy trạng thái pha + suy luận stage dự phòng**: khi không đọc được stage, suy tối thiểu từ **cấp** (5→stage 2, 6→3, 8→4) như một *fallback có gắn cờ*; gating detector theo `round_schedule` của catalog (round chọn lõi/carousel là **dữ liệu theo set**, không hardcode `2-1/3-2/4-2`); ẩn gợi ý khi "xem bàn người khác"; bỏ qua dữ liệu "cũ" khi bắt đầu giữa trận; round 1-1 có dữ liệu giả | GAMEPLAY_WORKFLOW §3, §7, §10 (bảng lỗi); MODULE_SPEC §3; OQ-06 |
| **R-07** | **P0** | **Overlay (OQ-12)**: cửa sổ **top-level riêng**, trong suốt, always-on-top, **click-through**, định vị theo `height/1080` neo tâm; yêu cầu người chơi dùng **borderless windowed**; hạ/ẩn overlay khi che thẻ đang chọn; **loại overlay khỏi frame capture** (`setContentProtection`/WDA_EXCLUDEFROMCAPTURE) hoặc chỉ vẽ ngoài vùng cần đọc — nếu không sẽ có vòng phản hồi (classifier đọc overlay của chính mình). Thêm mục này vào checklist S-15 và một test "overlay không xuất hiện trong frame" | OQ-12; SAFETY §7; SYSTEM_ARCH §10 (Overlay); TESTING_PLAN |
| **R-08** | P1 | **Overwolf GEP – không áp dụng làm nguồn mặc định**; ghi thành lựa chọn có phân tích: *ưu* trạng thái có cấu trúc, chính xác (round, vàng/máu/cấp, shop, board+bench+đồ, carousel…), ít tải CPU; *nhược* cần tài khoản/đăng ký Overwolf + ow-electron, cần **Riot approval**, GEP chỉ cho *một phần* (không có khay đồ, không có thẻ lõi đang hiện), và **gói overlay của Overwolf tiêm vào game ⇒ mâu thuẫn SAFETY §7 mục 1**. Đề xuất: giữ vision; thêm sub-question **OQ-02b** ("có cho phép `StateSource=GEP` như adapter tuỳ chọn không?"); dùng **schema GEP công khai** làm tham chiếu đặt tên trường `GameState` và định dạng nhãn replay | OQ-02 (+OQ-02b mới), SYSTEM_ARCH §4 (GameAdapter), DATA_FLOW §2.1, SAFETY §7 |
| **R-09** | P1 | **Nội dung Data Catalog (OQ-06)**: champions, items (+ **công thức component→completed**, **nhóm hiệu ứng trùng**, emblem/radiant), augments (ID + **alias nhiều biến thể ID** + tên VI/EN), traits, `round_schedule` (round chọn lõi/carousel), `economy_rules`, chỉ số chiến đấu cơ bản; **version theo set** + danh sách "lớp mùa cũ"; log sự kiện `UNKNOWN_CATALOG_KEY` khi gặp tên chưa có; thư viện mẫu sinh bằng script từ icon catalog (có bước prune theo set) | MODULE_SPEC §11.3; OQ-06; CONFIGURATION (`data_catalog.*`); ROADMAP P1 |
| **R-10** | P1 | **Training/dữ liệu (TESTING_PLAN, OQ-08)**: bước 1 không train (template+NCC từ icon catalog + augmentation); bước 2 *chỉ khi* accuracy thấp mới train classifier nhỏ (vd. 224×224, nhiều lớp) trên **crop thẻ lõi tự gán nhãn** (từ replay/video tự quay) + **lớp "không rõ"**; detector chỉ cần nếu không dùng anchor cố định; **retrain/regen theo set**; xuất ONNX, chạy bằng onnxruntime CPU (GPU tuỳ chọn có fallback); báo cáo top-1, margin, tỉ lệ weak, latency p50/p95 theo độ phân giải. **Không dùng lại model của bên thứ ba** | TESTING_PLAN (dataset, benchmark), OPEN_QUESTIONS OQ-08, ROADMAP P5 |
| **R-11** | P1 | **Độ bền vận hành**: chạy suy luận **ở tiến trình tách riêng** có timeout/watchdog (treo/văng ⇒ khởi động lại, fallback CPU); capture stream tự mở lại có backoff (3 s) và log thưa (lần 1, mỗi 20 lần); `no_valid_state_watchdog` (không có state hợp lệ trong X giây ⇒ cảnh báo/ẩn gợi ý); nhả tài nguyên khi rảnh | SYSTEM_ARCH §8, §9; GAMEPLAY_WORKFLOW §10 |
| **R-12** | P1 | **Logging**: file xoay vòng theo kích thước, handler crash + child-process-gone, **health summary định kỳ** (mỗi trường cập nhật lần cuối khi nào/bao nhiêu lần), **sample payload có lọc** (allowlist regex, giá trị khác ⇒ "…"), tối đa N dòng/trận; thêm EventType `HEALTH_SUMMARY`, `UNKNOWN_CATALOG_KEY`, `RECOGNITION_STALE` | MODULE_SPEC §10.1; DATA_FLOW §3 (EventType), SAFETY §8 (NFR-10) |
| **R-13** | P2 | **Reporting/timeline**: ghi mốc theo round (kết quả round, lên cấp, lõi đã chọn) từ state quan sát; clip ghi hình **opt-in, chỉ lưu cục bộ** để làm dataset replay; ưu tiên nhóm "hậu trận" (phù hợp chính sách hơn) | MODULE_SPEC §10.2; OQ-05; SAFETY §8 |
| **R-14** | P1 | **Feature flags theo "edition" → `policy_profile`**: bảng cờ bất biến sau khi nạp, có test liệt kê mọi tổ hợp; `bootstrap` không dựng sink/feature bị tắt (học cách `RULES` cắt tính năng theo kênh) | CONFIGURATION §5 (thêm V-xx), MODULE_SPEC §11.9, SAFETY §3 (thêm lớp L9) |
| **R-15** | P1 | **Window locator an toàn**: tách package `window_locator` ngoài allowlist của `adapters_live_advisor`, chỉ cho phép *đọc* `GetForegroundWindow/GetClientRect/ClientToScreen/GetWindowThreadProcessId`; **cấm** spawn shell/PowerShell trong package live; **cấm ghi vào thư mục cài đặt game** (kể cả sửa `game.cfg`) – hướng dẫn người chơi tự đổi sang borderless | SAFETY §5 (allowlist/denylist), §7; MODULE_SPEC §11.6 |
| **R-16** | P2 | **Bảo mật UI overlay**: `contextIsolation:true`, `nodeIntegration:false`, preload tối thiểu; API server chỉ `127.0.0.1` (đã có G-11); không telemetry mặc định (nếu có: opt-in, không định danh) | SYSTEM_ARCH §11; SAFETY §8 |
| **R-17** | P2 | **Tín hiệu cho OQ-01**: pipeline này chạy hoàn toàn trên Node/Electron + onnxruntime-node + canvas, nên **TypeScript toàn stack khả thi** cho nhận diện *dựa model/NCC đơn giản*; nhưng template matching/OCR nặng và công cụ gán nhãn vẫn thuận Python. Giữ khuyến nghị Python core; nếu chọn NestJS thì dùng onnxruntime-node + worker thread/utilityProcess, không dùng tesseract.js cho đường nóng | OQ-01; SYSTEM_ARCH §10 |

**Gợi ý thứ tự**: R-01 → R-07 → R-05 → R-02 (trước P5/P6), rồi R-03/04/06/09/10 trong P1–P5, R-11/12/14/15 trong P6.

---

## 10. Hạn chế & mức chắc chắn

| Mục | Mức chắc chắn | Ghi chú |
|---|---|---|
| Danh sách module, IPC, tính năng, hằng số layout/nhịp quét | **Cao** | đọc trực tiếp code (đã format để đọc; không sao chép vào dự án) |
| Cấu trúc pipeline lõi/khay đồ (kích thước, ngưỡng, NCC) | **Cao** (code) – **Trung bình** (độ chính xác thực tế: chưa chạy app) | |
| Metadata ONNX (input/output shape, opset…) | **Không có** | model được mã hoá lúc lưu trữ; tôi không mở/giải mã theo ranh giới nghiên cứu. Shape suy ra từ code (640×640 / 224×224 / `4+nc`) |
| Model "board" 45 lớp có dùng trong gợi ý không | **Thấp** | chỉ thấy nạp + IPC chẩn đoán |
| Logic tier/comps/AI phía server | **Không quan sát được** | chỉ biết endpoint và dạng dữ liệu client dùng |
| Vai trò của các mốc "1-4/3-1/4-1" trong gating lõi; cơ chế "bắt buộc cập nhật" | **Thấp** | suy từ hằng số/tên hàm minified |
| Overlay của edition standard (có dùng gói Overwolf hay BrowserWindow thường) | **Trung bình** | suy từ `isOverwolf` trong `ow-overlay` |
| Chính sách Riot/Overwolf | **Trung bình** | đọc bản công khai ngày 15/12/2026 (trang Riot ghi cập nhật 07/03/2025); có thể đã đổi; diễn giải của tôi không phải tư vấn pháp lý; trạng thái phê duyệt của CoachingTFT **không biết** |
| Có "input" ẩn trong thư viện native của Overwolf | **Không kiểm tra được** | các gói `gep`/`overlay` nằm ngoài asar (do Overwolf cấp lúc chạy) |

---

## Phụ lục A – Từ vựng

- **GEP**: Overwolf Game Events Provider – API sự kiện/thông tin trận có cấu trúc.
- **NCC**: normalized cross-correlation (ở đây: tích vô hướng sau khi trừ trung bình & chuẩn hoá).
- **Letterbox**: resize giữ tỉ lệ + đệm viền tới ô vuông (ở đây 640×640, đệm 114/255).
- **Anchor**: toạ độ tham chiếu của từng thẻ lõi (mặc định hoặc học từ lần detect).
- **Weak**: kết quả dưới ngưỡng tin cậy – hiển thị "chưa nhận chắc", không gán hạng.

## Phụ lục B – Cách tái hiện phân tích (không cần chạy app)
Các file nguồn được đọc từ bản đã giải nén cục bộ (`asar/electron/*.js`, `dist/`, `resources/models/*.txt|json`). Không có file nào của CoachingTFT được sao chép vào thư mục dự án hoặc tài liệu này.
