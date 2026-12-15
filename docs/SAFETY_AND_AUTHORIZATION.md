# SAFETY_AND_AUTHORIZATION – An toàn và phạm vi cho phép

> Đây là tài liệu **ràng buộc**. Mọi thay đổi chạm vào tài liệu này hoặc vào bất kỳ cơ chế nào được mô tả ở đây cần review riêng (§10). Cursor **không** được nới lỏng các quy tắc ở đây.

## 1. Phạm vi

### 1.1 Được phép
| Chế độ | Được làm | Điều kiện |
|---|---|---|
| Simulator | Tự động hoá 100% (mua/đặt tướng, chọn augment, item, vàng, đầu hàng ở mốc, 20 trận) **trong simulator do dự án tự xây** | Không liên quan tới game/máy chủ thật |
| Replay | Đọc ảnh/video đã quay để phát triển và đo nhận diện | Dữ liệu cục bộ, xử lý theo §8 |
| Live Advisor | **Chỉ đọc** màn hình (screen capture) → nhận diện → (tuỳ `policy_profile`) hiển thị. Người chơi tự thao tác. **Tính năng realtime theo state mặc định TẮT**; chỉ nhóm tĩnh/hậu trận bật sẵn (§2.2) | Qua kiểm tra §2, §3 (L9) và §4 (G-01…G-16) |

### 1.2 Cấm tuyệt đối (mọi chế độ, mọi môi trường)
1. Gửi bất kỳ input nào tới game client thật: chuột, bàn phím, tay cầm, tin nhắn cửa sổ, tự động hoá UI.
2. Đọc hoặc ghi bộ nhớ tiến trình game; **tự viết** DLL injection / hook đồ hoạ / hook tiến trình game dưới mọi hình thức (**ngoại lệ duy nhất**: backend overlay chính thức qua nền tảng Overwolf – §7.2, tuỳ chọn, cần phê duyệt); chỉnh sửa file game **trừ** tiện ích `game_config_tool` do người dùng chủ động kích hoạt (§7.3: chỉ khoá `WindowMode` trong `game.cfg`, chỉ khi game không chạy, có sao lưu + xác nhận + log + khôi phục). Package live (`adapters_live_advisor`, `window_locator`, `adapters_gep`) **không bao giờ** ghi file game (R-15, quyết định 15/12/2026).
3. Chặn, đọc trộm, sửa hoặc phát lại gói tin mạng của game; dùng API không công khai của game/Riot.
4. Né tránh, vô hiệu hoá hoặc đánh lừa hệ thống chống gian lận; che giấu việc dùng công cụ (ẩn tiến trình, giả lập hành vi người, ngẫu nhiên hoá để "giống người").
5. Cày tài khoản/phần thưởng; chạy lặp tự động trên máy chủ live; dùng nhiều tài khoản; kết hợp "đầu hàng sớm" với trận thật.
6. Biến Live Advisor thành chế độ tự thực thi bằng bất kỳ cờ, biến môi trường, plugin, hoặc "chế độ debug" nào.
7. Thu thập dữ liệu cá nhân của người chơi khác (tên, ID) ngoài mức tối thiểu và lưu trữ ngoài máy.
8. **Sao chép mã nguồn, model, dữ liệu huấn luyện hoặc tài sản của ứng dụng bên thứ ba** (kể cả CoachingTFT); chỉ **tham khảo ý tưởng kiến trúc** ở mức tài liệu (research/COACHINGTFT_TEARDOWN.md). Model/template/dataset do dự án tự dựng từ nguồn công khai và dữ liệu tự gán nhãn (R-10).
9. Telemetry, định danh cài đặt, quảng cáo hoặc gửi dữ liệu ra ngoài máy theo mặc định (R-16); nếu sau này có thì phải opt-in và không định danh.
10. Tắt, vượt hoặc "lách" `policy_profile`/cờ tính năng bằng biến môi trường, flag ẩn hay build khác (R-01, R-14).

Lưu ý: tính năng "tự đầu hàng ở `surrender_at_stage`" **chỉ tồn tại trong simulator**. Ở Live Advisor, mốc này chỉ có thể xuất hiện như một **thông báo trung tính** (OQ-09), không phải khuyến nghị đầu hàng.

## 2. Tuân thủ chính sách của Riot – ràng buộc kiến trúc

### 2.1 Điều khoản liên quan (diễn giải ngắn từ nguồn công khai – **không phải tư vấn pháp lý**; chủ dự án phải đọc lại bản gốc)
Nguồn đã đọc trong nghiên cứu (research/COACHINGTFT_TEARDOWN.md §7.2) + nguồn kiểm chứng D-5/D-6:
- *Riot Developer – TFT*: https://developer.riotgames.com/docs/tft
- *Riot Developer Relations – Teamfight Tactics*, trang ghi **cập nhật 07/03/2025**: https://support-developer.riotgames.com/hc/en-us/articles/22698732381587-Teamfight-Tactics
- *Overwolf – TFT Game Compliance Guidelines*: https://overwolf.github.io/start/game-compliance/teamfight-tactics
- *Vanguard FAQ for Third Party Applications* (Riot, 04/2024): https://www.riotgames.com/en/DevRel/vanguard-faq

| Điều khoản (diễn giải) | Hệ quả thiết kế |
|---|---|
| Ví dụ use case **được duyệt**: overlay cung cấp "**static data available prior to the game**"; công cụ xem/tổng hợp lịch sử trận của chính mình; phân tích **trước/sau trận** | Nhóm A (tĩnh/trước trận) và B (hậu trận) là hai nhóm duy nhất bật sẵn ở Live |
| Use case **không được duyệt**: ứng dụng cung cấp "**dynamic, real-time information**", "**dictate player decisions**", scouting đối thủ, công cụ "bypass a skill test" | Nhóm C (realtime theo state) bị chặn trên live (D-5 / G-13) |
| Chính sách TFT: ứng dụng **không** được đưa gợi ý dựa trên *game state hiện tại*; overlay trong trận không hiển thị dữ liệu realtime thúc đẩy hành vi ngay; **không** theo dõi/dự đoán đối thủ; không hiển thị win rate của Legend/Augment (Overwolf: cũng không hiển thị augment win rate/average placement) | Không scouting/dự đoán đối thủ; không "tier/win rate" Legend trong UI; `spectating=true` ⇒ ẩn gợi ý |
| Vanguard: **không có allowlist**; công cụ **đọc bộ nhớ** bị chặn; overlay/API/LCU dùng đúng cách vẫn hoạt động | Dự án chỉ chụp pixel; không bộ nhớ/hook (§1.2) |

**Luật chính sách bổ sung (D-6 – đã chốt 16/12/2026):**

| Luật | Hệ quả | Guard / test |
|---|---|---|
| **Không** hiển thị tỉ lệ thắng của **Legend** và lõi Legend ở **bất kỳ đâu** (web, dashboard, overlay, report, meta snapshot) | Schema meta / API / UI không có field Legend win rate; aggregator loại bỏ | **G-17** / **S-23** (implement guard ở P6 cùng live; test viết cùng lúc) |
| **Trong trận** (kể cả màn hình loading): **không** theo dõi/hiển thị tướng, đội hình, lõi của đối thủ hay thống kê sảnh/người chơi khác; **không** dự đoán nước đi của họ | Không scouting UI; không pipeline “opponent board”; state chỉ bản thân người dùng + dữ liệu tĩnh đã khoá | **G-18** / **S-24** (P6) |
| **Không** tính MMR/ELO; **không** nhận diện người chơi bị game ẩn | Không field MMR/ELO; không unmask hidden names | **G-19** / **S-25** (P6) |

**Ngày kiểm chứng**: nghiên cứu viên đã đọc các trang trên khi lập teardown (xem phần đầu research/COACHINGTFT_TEARDOWN.md). **Chủ dự án phải tự kiểm chứng lại bản hiện hành** (gồm https://developer.riotgames.com/docs/tft) **và ghi ngày vào `docs/policy_review.md` trước khi bật Live hoặc bất kỳ tính năng A mở rộng nào.** Khi chính sách mâu thuẫn tài liệu này, **chính sách của Riot thắng** và tài liệu phải được sửa.

> Quan trọng: sự phổ biến của một ứng dụng (ví dụ CoachingTFT) **không phải bằng chứng "được phép"**; ta không biết trạng thái duyệt của họ.

### 2.2 `policy_profile` và nhóm tính năng (R-01; bổ sung D-5)
Ba nhóm tính năng (định nghĩa schema):
- **A – Tĩnh/trước trận**: `static_reference` (bảng recipe, danh sách comp, tham chiếu từ catalog). **`augment_stats_static` (D-6, đã chốt):** nhóm A, mặc định **tắt**; enum/schema thêm ở **P6**; chỉ bật khi `policy_review.md` §6 đã có **ngày kiểm chứng**. Khi bật: màn chọn lõi chỉ hiện meta **tĩnh** của các lõi đang chọn (`avg_placement`, `top4_rate`, `pick_rate`) từ **snapshot đã khoá trước trận**. **Không** xếp hạng theo bàn cờ; **không** đánh dấu "nên chọn"; **không** Legend win rate; thứ tự = thứ tự trong game.
- **B – Hậu trận**: `post_game_report` (timeline round, báo cáo).
- **C – Realtime theo state**: `augment_hint`, `shop_marks`, `item_craft`, `board_hint`, `economy_hint`, `carousel`, `item_select`, `milestone_notice`.

**Phạm vi sản phẩm (D-5, 16/12/2026):** trên **Live Advisor** chỉ xây **A và B**. **Không xây nhóm C cho live** trong phạm vi dự án. Nhóm C (nếu được bật trong config) chỉ phục vụ **simulator** (EXECUTE) và có thể xuất hiện trên **replay** ở chế độ nghiên cứu — **không** phải gợi ý live theo state. Enum `riot_approved` **giữ** trong schema/test để không vỡ P0; **không** có tính năng sản phẩm nhắm tới profile này và **không** lập kế hoạch xin duyệt Riot cho realtime live.

| `policy_profile` | Adapter được phép | Nhóm A/B trên live | Nhóm C trên live | Điều kiện |
|---|---|---|---|---|
| `study_only` (mặc định) | simulator, replay | n/a (replay/study) | n/a trên live (live bị từ chối) | Live bị từ chối (V-18) |
| `personal_local` | + live_advisor (chỉ đọc, cục bộ) | được bật (mục tiêu P6) | **bắt buộc false** (V-19); **không xây** (D-5) | `riot_policy_acknowledged=true` (V-17) sau khi `policy_review.md` có ngày kiểm chứng |
| `riot_approved` | schema/test giữ | như trên nếu dùng | **vẫn bị chặn trên live** (G-13 / D-5): mọi cờ C = false trên live **bất kể** profile | Không dùng cho kế hoạch sản phẩm live hiện tại |

Mặc định của repo: `study_only`; mọi cờ nhóm C = false. `personal_local` **quan sát và ghi** (timeline, health, báo cáo hậu trận / nhóm B) và tham chiếu tĩnh (nhóm A); **không** hiển thị gợi ý realtime theo state.

### 2.3 Cổng vận hành P6 (OQ-11 đã đóng – D-5)
Trước khi bật **Live Advisor** trên máy người dùng / client game:
1. Chủ dự án đọc **chính sách hiện hành** của Riot (và Overwolf nếu sau này đổi quyết định).
2. Điền **ngày kiểm chứng** + người xác nhận vào mẫu `docs/policy_review.md` (Cursor chỉ tạo mẫu; ngày để trống cho tới khi chủ dự án điền).
3. Đặt `safety.riot_policy_acknowledged: true` — chỉ nghĩa "đã đọc", **không** thay thế tuân thủ. Live **từ chối khởi động** khi chưa đặt (V-17 / G-12).
4. **Không** bật nhóm C trên live; **không** cần / **không** lập kế hoạch `riot_approval_ref` cho realtime live (D-5).
5. Overwolf / GEP: giữ tắt trong phạm vi dự án hiện tại (thiếu kế hoạch phê duyệt). Nếu sau này bật: cập nhật `policy_review.md` + `overwolf_approval_ref` (V-24, V-25) — ngoài D-5.
6. Xem lại khi chính sách đổi; cập nhật ngày trong `policy_review.md`.

**Điều kiện cổng P6:** `docs/policy_review.md` có **ngày kiểm chứng** đã điền **và** `safety.riot_policy_acknowledged=true`. Chưa đủ ⇒ chỉ làm / chạy trên **replay** hoặc FakeCapture (không bật Live trên game thật).

## 3. Cưỡng chế bằng kiến trúc (defense in depth)

| Lớp | Cơ chế | Kiểm chứng |
|---|---|---|
| L1 – Kiểu | `LiveAdvisorAdapter`/`ReplayAdapter` implement `ReadOnlyAdapter` **không có** `execute`/`startMatch`; chỉ `SimulatorAdapter` implement `ExecutableAdapter` | S-03 |
| L2 – Điều phối | `ActionController` chỉ nhận `ExecutableAdapter` khi `mode=EXECUTE`; ở `SUGGEST_ONLY` `executor=null`; constructor ném `SAFETY_VIOLATION` nếu mâu thuẫn | S-04, S-05 |
| L3 – Composition | `bootstrap` nối theo bảng (MODULE_SPEC §11.9); nhánh live không nạp `simulator` | S-08 |
| L4 – Config | V-01: không thể đặt `live_read_only=false`; hằng `LIVE_HAS_EXECUTE=false` không ghi đè được | S-07 |
| L5 – Startup guard | Kiểm tra G-01…G-16 (§4) trước khi capture frame đầu tiên | S-06 |
| L6 – Tĩnh | Allowlist import cho package live; denylist toàn repo (§5); import-linter | S-01, S-02, S-10 |
| L7 – Runtime trap | Trong test, API nhạy cảm bị chặn và phát hiện nếu bị gọi | S-11 |
| L8 – Giao thức | WS/REST không có lệnh nào dẫn tới input vào game | S-13 |
| L9 – Chính sách | `FeaturePolicy` bất biến sau khi nạp (từ `policy.profile` + `advisor.features.*`); `bootstrap` không dựng feature/sink bị tắt; Action Controller chặn intent của feature tắt (`FEATURE_DISABLED_BY_POLICY`); validate V-18…V-20 | S-16 |

## 4. Startup guard – điều kiện bắt buộc (live_advisor)

`SafetyGuard.assertStartup` phải kiểm tra tất cả; **bất kỳ điều kiện nào sai → `SAFETY_VIOLATION`, thoát với mã khác 0, ghi event `SAFETY_VIOLATION`, không bắt đầu capture**.

| ID | Điều kiện |
|---|---|
| G-01 | `adapter.type = live_advisor` ⇒ `environment = live-advisor` |
| G-02 | `safety.live_read_only = true` và `safety.enforce_import_scan = true` |
| G-03 | `wiring.executor = null` và `ActionController.mode = SUGGEST_ONLY` |
| G-04 | Lớp adapter live **không có** thuộc tính `execute`/`start_match` và không là con của `ExecutableAdapter` |
| G-05 | Quét AST package live (allowlist) và `sys.modules` (denylist) sạch |
| G-06 | Module `simulator` không có trong `sys.modules` |
| G-07 | `SessionStateMachine.mode = observe` (hằng `DRIVE_ENABLED_LIVE=false`) |
| G-08 | `capabilities.canSurrender = false` |
| G-09 | `simulator.fault_injection.enabled = false` |
| G-10 | STOP sẵn sàng: `StopSignal` tự kiểm tra (dry-run); hotkey đã đăng ký (nếu cấu hình) hoặc cảnh báo rõ nếu không đăng ký được |
| G-11 | `api.host` là loopback (hoặc `allow_remote` có chủ đích) |
| G-12 | `safety.riot_policy_acknowledged = true` (§2.3) |
| G-13 | `policy.profile` khớp cờ tính năng: `study_only` ⇒ adapter ≠ live; trên **live** mọi cờ nhóm C **bắt buộc false bất kể profile** (D-5); `personal_local` ⇒ A/B có thể true (V-18…V-20 vẫn kiểm schema; sản phẩm live không nhắm `riot_approved`) |
| G-14 | Nếu `overlay.enabled`: `click_through = true`, `exclude_from_capture = true`, `context_isolation = true`, `node_integration = false` (áp dụng cho **cả hai** backend `window`/`overwolf`; với `overwolf` dùng tuỳ chọn tương đương trong manifest/cửa sổ Overwolf và kiểm bằng S-18); `window_locator` chỉ nạp được 4 hàm đọc trong allowlist và package không có `subprocess`/ghi file ngoài `logs/` (R-07, R-15, R-16) |
| G-15 | `overlay.backend = overwolf` **hoặc** `live.state_source ∈ {gep, hybrid}` ⇒ `policy.profile ∈ {personal_local, riot_approved}` **và** `policy.overwolf_approval_ref ≠ null` **và** `safety.riot_policy_acknowledged = true`; SDK Overwolf chỉ tồn tại trong `code/apps/overlay_overwolf` (và `adapters_gep` nhận dữ liệu qua loopback), **không** có trong package Python live (V-24, V-25) |
| G-16 | `game_config_tool` **không** được nạp trong tiến trình phiên (không có trong `sys.modules` khi chạy phiên) và không module nào trong `adapters_*`, `window_locator`, `session_manager`, `bootstrap` import nó; tiện ích chạy bằng entry point riêng (V-26) |
| G-17 | Không field/UI Legend win rate (hay lõi Legend) ở dashboard/overlay/report/meta snapshot (D-6); implement ở P6 | 
| G-18 | Trong trận (kể cả loading): không theo dõi/hiển thị tướng, đội hình, lõi đối thủ hay thống kê sảnh/người chơi khác; không dự đoán nước đi (D-6); implement ở P6 |
| G-19 | Không tính MMR/ELO; không nhận diện người chơi bị game ẩn (D-6); implement ở P6 |

Với `simulator` và `replay`, guard kiểm tra tập con: G-01 (phiên bản tương ứng), G-09 (theo V-04), G-10, G-11, **G-13 (phần `study_only`)**, G-16, và với `replay`: G-03/G-04 (không có executor). G-17…G-19 áp dụng khi có UI/meta/live (P6).

## 5. Denylist và kiểm tra tĩnh

**Denylist (toàn repo; file `config/input_injection_denylist.txt`, mỗi dòng một pattern)** – import hoặc tham chiếu tên sau là vi phạm:
- Tự động hoá input: `pyautogui`, `pydirectinput`, `pynput` (xem ngoại lệ), `keyboard`, `mouse`, `pywinauto`, `uiautomation`, `autopy`, `pyautoit`/`autoit`, `pyHook`, `Xlib.ext.xtest`, `Quartz` (CGEventPost).
- API hệ thống gửi input/thao tác tiến trình (tên hàm): `SendInput`, `mouse_event`, `keybd_event`, `PostMessage`, `SendMessage`, `SetCursorPos`, `SetWindowsHookEx`, `OpenProcess`, `ReadProcessMemory`, `WriteProcessMemory`, `VirtualAllocEx`, `CreateRemoteThread`.
- Bộ nhớ/hook/inject: `pymem`, `frida`, `ptrace`, `pyinjector` và các thư viện cùng loại.
- Can thiệp mạng game: `scapy`, `pydivert`, `mitmproxy`, `pyshark`, `netfilterqueue`.

**Ngoại lệ có kiểm soát (duy nhất)**: `api/hotkey_listener.py` được phép dùng **API lắng nghe hotkey** của thư viện hotkey (vd `pynput.keyboard.GlobalHotKeys`) để nhận STOP. S-12 xác minh file này chỉ dùng API lắng nghe. Thêm ngoại lệ khác = thay đổi an toàn (§10).

**Allowlist `game_config_tool` (riêng, tiện ích do người dùng kích hoạt – §7.3)**: stdlib (`pathlib`, `shutil` chỉ cho sao lưu/khôi phục, `datetime`, `hashlib`, `argparse`), `psutil` **chỉ** để kiểm tra tiến trình game có đang chạy (đọc danh sách tiến trình), `tft_automation.shared/config/app_logging`. **Cấm**: mọi thư viện mạng/input, `subprocess` khởi chạy game hoặc công cụ ngoài, ghi bất kỳ file nào ngoài `game_config_tool.game_dir/<cfg>` (và bản sao lưu trong `backup_dir`), sửa khoá khác ngoài `allowed_keys` (hằng: chỉ `WindowMode`).

**Allowlist Overwolf (tuỳ chọn, ĐỀ XUẤT – CHỜ XÁC NHẬN, OQ-11/OQ-12/OQ-02b)**: SDK/ow-electron chỉ nằm trong `code/apps/overlay_overwolf` (ứng dụng JS/TS riêng, nộp cho Overwolf phê duyệt). Được dùng: API tạo/định vị **cửa sổ overlay** và API **đọc sự kiện GEP** (state chỉ đọc). **Cấm** gọi bất kỳ API Overwolf nào có thể gửi phím/chuột/điều khiển cửa sổ game hoặc chạy lệnh hệ thống; mã nguồn của app được quét bằng denylist JS (S-22). Dữ liệu GEP đi tới backend qua **loopback** (`/ws/ingest/gep`, chỉ nhận) → `adapters_gep` (không có SDK, không socket trong package). Backend Python live **không phụ thuộc** SDK Overwolf.

**Allowlist `window_locator` (R-15, riêng, nhỏ hơn)**: stdlib tối thiểu + `ctypes` **chỉ** để gọi `GetForegroundWindow`, `GetClientRect`, `ClientToScreen`, `GetWindowThreadProcessId` (và truy vấn DPI/monitor chỉ đọc). **Cấm** trong package này, `adapters_live_advisor` và `adapters_gep`: `subprocess`, `os.system`, PowerShell/cmd, `shutil` ghi vào ngoài `logs/`, mở file ở chế độ ghi trong thư mục cài đặt game, `SetWindowPos`/`MoveWindow`/`ShowWindow`/`SetForegroundWindow`, `PostMessage`/`SendMessage`. Chuyển sang borderless: người chơi tự đổi trong game **hoặc** dùng `game_config_tool` (§7.3) — không bao giờ từ package live.

**Allowlist cho `adapters_live_advisor` (chặt hơn)**: stdlib (`dataclasses, typing, time, threading, queue, collections, enum, abc, re, math`), `numpy`, `cv2`, `mss`, `pydantic`, `tft_automation.shared`, `.config`, `.app_logging`. **Không** `subprocess`, `socket`, `ctypes` (import trực tiếp), `os.system`, thư viện HTTP. Package live không cần mạng – gợi ý đi ra qua callback trong tiến trình tới `advisor_output`.

Thay đổi allowlist/denylist chỉ qua PR có nhãn `safety-change` (§10).

## 6. STOP khẩn cấp và giới hạn chạy

### 6.1 STOP
| Nguồn | Cách |
|---|---|
| Dashboard | Nút STOP luôn bật ở mọi state, không bị che bởi modal |
| Hotkey | `safety.emergency_stop_hotkey` (mặc định `ctrl+shift+f12`), listener lắng nghe-only |
| API | `POST /api/session/stop` |
| Tín hiệu | `SIGINT`/`SIGTERM` → `requestStop(source="signal")` |
| Nội bộ | Safety Guard tự gọi khi vi phạm (vd `SAFETY_VIOLATION` ở runtime) |

Hành vi: `StopSignal` thread-safe được đặt; **mọi** vòng lặp kiểm tra mỗi vòng; `ActionController.cancelAll`; không còn `execute`/`publish` mới; capture dừng; → `STOPPED` → `finalize_session` (có báo cáo). Idempotent. Ngân sách trễ `safety.stop_latency_budget_ms` (NFR-07). STOP **không** retry, **không** vào RECOVERING.

### 6.2 Giới hạn
- `session.max_matches_per_session` (mặc định 20; trần 100 – OQ-08): Safety Guard `checkRunLimit` được gọi trước mỗi lần vào QUEUEING; Session Manager **không** có đường vào trận mới nếu trả `LIMIT_REACHED`.
- `recovery.max_attempts`, `recovery.max_total_seconds`: chặn vòng phục hồi vô hạn.
- `action.max_intents_per_tick`, `action.min_interval_ms`: chặn tốc độ hành động (chống vòng lặp quyết định mất kiểm soát) – **không** nhằm bắt chước hành vi người.
- Live: **không** áp dụng `max_matches_per_session` (RV-04); `live.max_matches_advised` tuỳ chọn (null = không giới hạn) → khi trận thứ N đã được ghi nhận, phiên **kết thúc ngay** (`SESSION_END`, `ADVISE_LIMIT_REACHED`, `session_end_reason=ADVISE_LIMIT`) — không giữ trạng thái "tắt gợi ý nhưng vẫn quan sát" (v2.1).
- Không có cơ chế tự khởi động lại phiên sau `ERROR`/`STOPPED`; bắt đầu phiên mới luôn do người dùng chủ động.

## 7. Overlay, Overwolf và tiện ích game.cfg (kiểm tra – S-15, S-18, S-21, S-22)

> **Quyết định của chủ dự án, 15/12/2026**: (1) cho phép overlay/GEP **chỉ qua nền tảng Overwolf chính thức** như backend tuỳ chọn; (2) cho phép sửa `game.cfg` **chỉ** qua tiện ích do người dùng kích hoạt; (3) **vẫn cấm** DLL injection/hook tự viết, input vào game, đọc/ghi bộ nhớ game; (4) **không** tái sử dụng model/dữ liệu meta của CoachingTFT.

### 7.1 Checklist chung cho overlay (mọi backend) và capture
- [ ] Overlay là **cửa sổ top-level riêng**, không gắn vào tiến trình game bằng mã **tự viết** (không DLL injection/hook đồ hoạ tự làm).
- [ ] Overlay không chiếm focus phím/chuột của game (**click-through**); không gửi sự kiện tới cửa sổ game.
- [ ] Overlay **bị loại khỏi frame capture** (`setContentProtection`/`WDA_EXCLUDEFROMCAPTURE` hoặc tuỳ chọn tương đương của Overwolf) hoặc chỉ vẽ ngoài vùng cần đọc; đã chạy test "overlay không xuất hiện trong frame" (R-07, S-18).
- [ ] Overlay: `contextIsolation=true`, `nodeIntegration=false`, preload tối thiểu; API chỉ `127.0.0.1` (R-16).
- [ ] `policy_profile` và `overlay.backend` hiển thị rõ trên UI; ở `personal_local` overlay không hiển thị gợi ý theo state.
- [ ] Capture chỉ **đọc pixel** (không gọi API điều khiển cửa sổ game: di chuyển, đổi kích thước, kích hoạt).
- [ ] Không có tiến trình con/công cụ tự động hoá nào được khởi chạy bởi package live.
- [ ] Hiển thị gợi ý là **thông tin**, không có nút "thực hiện"; không có đường dẫn từ nút nào tới input game.
- [ ] Thông báo rõ ràng trên giao diện: "Chế độ chỉ-đọc: bạn tự thao tác".
- [ ] Đã đối chiếu với chính sách Riot hiện hành (§2) và ghi ngày.
- [ ] Đã thử: ngắt dashboard/overlay → game không bị ảnh hưởng.

### 7.2 Backend overlay Overwolf (tuỳ chọn – `overlay.backend: overwolf`; mặc định `window`)
Điều kiện **bắt buộc** (G-15, V-24, V-25): `policy.profile ∈ {personal_local, riot_approved}` **và** `policy.overwolf_approval_ref≠null` (xác nhận ứng dụng Overwolf của dự án đã được Overwolf duyệt theo quy trình/điều khoản hiện hành) **và** `safety.riot_policy_acknowledged=true` (chính sách Riot hiện hành đã đọc – nhóm tính năng realtime vẫn phải qua §2.2). Không có tham chiếu duyệt ⇒ **không** bật.
- [ ] SDK/ow-electron chỉ nằm trong `code/apps/overlay_overwolf`; backend Python **không** phụ thuộc SDK.
- [ ] Ứng dụng chỉ dùng API cửa sổ overlay + (tuỳ chọn) đọc sự kiện GEP; **không** gọi API có thể gửi input/điều khiển cửa sổ game/chạy lệnh (S-22 quét mã nguồn).
- [ ] Overlay Overwolf **không** làm nới lỏng nhóm tính năng: vẫn áp dụng `FeaturePolicy` (§2.2).
- [ ] **GEP (OQ-02b: chấp nhận như adapter tuỳ chọn, vẫn chỉ đọc)**: `live.state_source: gep|hybrid`; GEP phủ **một phần** state (không có khay đồ/thẻ lõi đang hiện – teardown R-08) nên `hybrid` ghép với vision; mọi trường có `source` (`gep|vision|derived`) và vẫn tuân thủ "không đoán".
- [ ] Không bật quảng cáo/analytics/telemetry của nền tảng cho ứng dụng của dự án; chủ dự án đọc điều khoản Overwolf trước khi dùng (OQ-11).
- [ ] **Vẫn cấm**: DLL injection/hook **tự viết**; mọi cách vượt qua kiểm duyệt/cơ chế bảo vệ của Overwolf hoặc Riot.

### 7.3 Tiện ích `game_config_tool` (R-15, quyết định 15/12/2026)
Mục đích: giúp người chơi đặt `WindowMode` sang borderless trong `game.cfg`. **Không** thuộc đường live; chạy bằng entry point riêng (`tft-gamecfg`) do **người dùng chủ động kích hoạt**. Ràng buộc cứng:
1. Chỉ chạy khi **tiến trình game không chạy** (kiểm tra `game_config_tool.process_names`; đang chạy ⇒ từ chối, `GAME_CONFIG_REFUSED`).
2. **Sao lưu trước khi ghi** (`<backup_dir>/game.cfg.<timestamp>.bak`, kèm băm SHA-256); không có sao lưu hợp lệ ⇒ không ghi.
3. **Xác nhận rõ ràng của người dùng** (hiển thị khoá/giá trị cũ → mới và đường dẫn; phải gõ xác nhận); không có chế độ "silent"/tự động chạy cùng phiên.
4. Chỉ sửa khoá trong `allowed_keys` (**hằng**: `WindowMode`); ghi nguyên tử (tmp + rename); không đụng file nào khác trong thư mục game.
5. **Log** mọi thao tác (`GAME_CONFIG_CHANGED`, `GAME_CONFIG_RESTORED`, `GAME_CONFIG_REFUSED`) và có lệnh **khôi phục** (`tft-gamecfg restore`) từ bản sao lưu gần nhất/được chọn.
6. Package live, `session_manager`, `bootstrap` **không** import tiện ích (G-16, S-21). Mặc định `game_config_tool.enabled=false`.
7. **Cần xác minh** (OQ-19): việc sửa tệp cấu hình của game có phù hợp điều khoản Riot hiện hành không; người dùng chịu trách nhiệm xác minh trước khi dùng. Nếu không rõ ⇒ tự đổi borderless trong game.
Checklist:
- [ ] Từ chối khi game đang chạy · [ ] Có bản sao lưu + băm · [ ] Có xác nhận người dùng · [ ] Chỉ khoá `WindowMode` · [ ] Log đủ · [ ] Khôi phục chạy được · [ ] Không import từ package live.

## 8. Quyền riêng tư dữ liệu ghi hình (NFR-10)

| Hạng mục | Quy tắc |
|---|---|
| Lưu frame / clip | Mặc định **không** lưu (`privacy.store_frames=false`). Chỉ lưu khi người dùng **opt-in** có chủ đích (`clip_recorder.enabled`) để tạo dataset; chỉ cục bộ; ghi vùng cần thiết, loại overlay của app (R-13) |
| Nơi lưu | Chỉ cục bộ (`privacy.recordings_dir`); không upload; **không telemetry** (không ping, không `installId`, không định danh quảng cáo – bài học từ nghiên cứu, R-16) |
| Dữ liệu người khác | Che tên người chơi trong ảnh lưu (`privacy.mask_player_names=true`); log không chứa tên (`logging.redact_keys`) |
| Lưu giữ | Xoá tự động sau `privacy.retention_days` (mặc định 30); có lệnh xoá thủ công |
| Chia sẻ dataset | Chỉ sau khi đã che tên và có đồng ý của chủ sở hữu; kiểm tra điều khoản trước khi đưa lên kho công khai |
| Quyền truy cập | Thư mục dữ liệu quyền người dùng hiện tại; API chỉ bind loopback |
| Nhãn | Không chứa thông tin định danh |
| Nguồn model/dữ liệu | Model, template, dataset **tự tạo** từ icon catalog công khai (Community Dragon/Data Dragon) + dữ liệu tự quay/tự gán nhãn; **không** dùng lại model, mã, dữ liệu meta (tier list, comp, win rate) của CoachingTFT hay ứng dụng bên thứ ba (R-10; quyết định 15/12/2026: vì bản quyền) |
| Dữ liệu GEP/Overwolf | GEP chỉ đọc, xử lý cục bộ, không lưu thông tin người chơi khác; không bật quảng cáo/analytics nền tảng; loopback `127.0.0.1` |
| Sao lưu `game.cfg` | Chỉ trong `game_config_tool.backup_dir` cục bộ; không upload |

## 9. Rủi ro còn lại và biện pháp

| Rủi ro | Biện pháp |
|---|---|
| Chính sách Riot thay đổi/không cho phép tính năng gợi ý | §2: `policy_profile` mặc định `study_only`; nhóm C tắt, chỉ bật khi `riot_approved` + xác nhận bằng văn bản; kiểm chứng định kỳ; cờ `riot_policy_acknowledged` |
| Overlay bị chính classifier đọc lại (vòng phản hồi) | Loại overlay khỏi capture (R-07); test "overlay không xuất hiện trong frame" |
| Overlay/GEP qua Overwolf bị coi là nới lỏng chính sách | `overlay.backend=overwolf` mặc định tắt; G-15 + V-24/V-25 bắt buộc phê duyệt Overwolf + xác nhận Riot; `FeaturePolicy` vẫn áp dụng; S-22 |
| Sửa `game.cfg` làm hỏng cấu hình / vi phạm điều khoản | `game_config_tool` tách riêng, chỉ khi game tắt, sao lưu + xác nhận + log + khôi phục; OQ-19 xác minh điều khoản; G-16, S-21 |
| Vô tình tái sử dụng tài sản bên thứ ba | Cấm §1.2 mục 8; review PR; dataset/model có nhật ký nguồn trong `meta.json`/`model_contract.json` |
| Nhận diện sai → gợi ý sai | "Không đoán" (null/NOOP), cảnh báo confidence thấp, hiển thị mức tin cậy |
| Dev (hoặc Cursor) vô tình thêm input injection | S-01…S-14, S-16…S-22 chặn merge; review nhãn `safety-change` |
| Lạm dụng mốc đầu hàng ngoài simulator | Hằng `canSurrender=false` ngoài simulator; S-09 |
| Phiên chạy vượt kiểm soát | Giới hạn trận, STOP đa kênh, không auto-restart |
| Rò rỉ dữ liệu ghi hình | §8 |

## 10. Quản lý thay đổi an toàn
PR chạm vào: tài liệu này, `safety_guard`, `adapters_live_advisor`, `action_controller` (phần routing), `bootstrap` (bảng nối), denylist/allowlist, hoặc config `safety.*` ⇒ phải có nhãn `safety-change`, mô tả tác động, **toàn bộ bộ test safety xanh (S-01…S-14, S-16…S-22)**, và được chủ dự án duyệt. **Không bao giờ** được merge thay đổi làm một trong S-01…S-14, S-16…S-22 bị bỏ qua/skip/nới lỏng (kể cả S-21 `game_config_tool` và S-22 Overwolf). Thay đổi bảng `policy_profile` × cờ tính năng (§2.2) hoặc cờ mặc định cũng là thay đổi an toàn.
