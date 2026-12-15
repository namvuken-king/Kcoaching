# policy_review – Mẫu cổng tuân thủ chính sách (OQ-11 / D-5)

> Mẫu nội bộ. **Không phải tư vấn pháp lý.** Chủ dự án tự điền ngày kiểm chứng và tên người xác nhận trước khi đặt `safety.riot_policy_acknowledged: true`. Khi chính sách Riot/Overwolf mâu thuẫn tài liệu dự án, **chính sách nhà phát hành thắng**.

## 1. Trách nhiệm

| Vai trò | Người / phạm vi |
|---|---|
| Kiểm chứng chính sách Riot hiện hành | **Chủ dự án** |
| Điền ngày vào tệp này trước khi bật Live | Chủ dự án |
| Xin duyệt Overwolf / nhóm C | **Không lập kế hoạch** trong phạm vi dự án (D-5): Live chỉ A/B |

**Người kiểm chứng:** _______________________  
**Ngày kiểm chứng (để trống cho tới khi đọc xong nguồn):** ______________

## 2. Nguồn chính sách (điền/xác nhận khi kiểm chứng)

| Nguồn | URL | Ghi chú trang | Đã đọc? |
|---|---|---|---|
| Riot Developer – TFT docs | https://developer.riotgames.com/docs/tft | Data Dragon / API / chính sách TFT — **bản hiện hành** | [ ] |
| Riot Developer Relations – Teamfight Tactics | https://support-developer.riotgames.com/hc/en-us/articles/22698732381587-Teamfight-Tactics | Trang từng ghi Updated 07/03/2025 — **xác minh lại** | [ ] |
| Overwolf – TFT Game Compliance Guidelines | https://overwolf.github.io/start/game-compliance/teamfight-tactics | Tham chiếu; dự án **không** bật backend Overwolf | [ ] |
| Vanguard FAQ for Third Party Applications | https://www.riotgames.com/en/DevRel/vanguard-faq | Không đọc bộ nhớ / không injection tự viết | [ ] |

## 3. Phạm vi Live đã chốt (D-5, 16/12/2026)

| Mục | Quyết định |
|---|---|
| Profile mục tiêu P6 | `personal_local` |
| Nhóm A (`static_reference`) | Được phép (dữ liệu tĩnh/trước trận, người dùng tự mở) |
| Nhóm B (`post_game_report`) | Được phép (ghi trận, phân tích hậu trận) |
| Nhóm C (8 cờ realtime theo state) | **Không xây cho Live** trong phạm vi dự án |
| `riot_approved` | Enum giữ trong schema/test; **không** có tính năng nhắm tới; **không** kế hoạch xin duyệt |
| Overwolf / GEP | Tắt; không `overwolf_approval_ref` |
| Hard rules | Live không chuột/phím; không đọc/ghi bộ nhớ; không DLL/hook tự viết; không scouting |

Điều kiện bật Live sau khi điền §1: `docs/policy_review.md` có **ngày kiểm chứng** + `safety.riot_policy_acknowledged: true`.

## 4. Bảng tính năng → nhóm

| Feature | Nhóm | Live (P6) | Simulator / replay |
|---|---|---|---|
| `static_reference` | A | được phép | n/a / tham chiếu |
| `augment_stats_static` | A (D-6 đã chốt) | **mặc định tắt**; enum/schema ở P6; chỉ bật khi §6 có ngày | n/a / cùng ràng buộc nếu bật |
| `post_game_report` | B | được phép | n/a / báo cáo |
| `augment_hint` | C | **không** (không xây trên live) | quyết định sim / SUGGEST trên replay nếu bật |
| `shop_marks` | C | **không** | như trên |
| `item_craft` | C | **không** | như trên |
| `board_hint` | C | **không** | chỉ simulator (OQ-15) |
| `economy_hint` | C | **không** | như trên |
| `carousel` | C | **không** | chỉ simulator (OQ-15) |
| `item_select` | C | **không** | chỉ simulator (OQ-15) |
| `milestone_notice` | C | **không** (OQ-09) | sim: `surrender_at_stage` chỉ simulator |

Guard: mọi cờ nhóm C bị **chặn trên live** bất kể `policy.profile` (G-13 / D-5).

## 5. Checklist SAFETY §7 (điền khi triển khai P6)

### 7.1 Overlay `window`
- [ ] Click-through, exclude-from-capture, contextIsolation, không nodeIntegration
- [ ] Banner chỉ-đọc + `policy_profile`
- [ ] Không hook / không input vào game

### 7.2 Overwolf / GEP
- [x] Không dùng trong phạm vi dự án (D-5)

### 7.3 `game_config_tool`
- [ ] Giữ tắt cho tới OQ-19; không nạp vào tiến trình phiên (G-16)

## 6. Vùng cần kiểm chứng trước khi bật (D-6 – đã chốt)

### 6.1 `augment_stats_static` (nhóm A, mặc định tắt; enum/schema P6)
Trước khi đặt cờ này = true, xác nhận với chính sách hiện hành:
- [ ] Chỉ số liệu meta **tĩnh** đã khoá trước trận (`avg_placement`, `top4_rate`, `pick_rate`)
- [ ] **Không** xếp hạng theo bàn cờ / state hiện tại; **không** nhãn "nên chọn"
- [ ] Thứ tự hiển thị = thứ tự lõi trong game
- [ ] **Không** hiện tỉ lệ thắng Legend / lõi Legend
- [ ] Chỉ hiện khi màn chọn lõi; không scouting đối thủ

**Ngày kiểm chứng tính năng này (để trống):** ______________  
**Người xác nhận:** _______________________

### 6.2 Luật §2.1 bổ sung (G-17…G-19 / S-23…S-25 – đã chốt; guard+test ở P6)
- [ ] Không Legend win rate ở bất kỳ UI/report nào (G-17 / S-23)
- [ ] Trong trận (+ loading): không theo dõi/hiển thị board/lõi/thống kê đối thủ; không dự đoán nước đi (G-18 / S-24)
- [ ] Không MMR/ELO; không nhận diện người chơi bị ẩn (G-19 / S-25)
