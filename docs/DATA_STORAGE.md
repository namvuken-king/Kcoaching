# DATA_STORAGE – Lưu trữ catalog và meta (D-6)

> D-6 đã chốt 16/12/2026. Bổ sung DATA_FLOW §4. **Không** commit API key. **Không** dùng meta/model CoachingTFT.

## 1. Nguyên tắc

| Nguyên tắc | Chi tiết |
|---|---|
| Cục bộ | Catalog + meta snapshot chỉ trên máy người dùng; không telemetry |
| Versioned | Mỗi patch/set có thư mục riêng; bản cũ giữ cho replay đối chiếu |
| Fail-safe | Sync lỗi → giữ bản đang dùng + log; không xoá catalog đang chạy |
| Live lock | Khi trận bắt đầu, Live Advisor **khoá** snapshot meta; không cập nhật giữa trận |
| Ẩn danh | Aggregator không lưu/hiển thị theo người chơi cụ thể |
| Cấm field | Không có Legend win rate / lõi Legend; không MMR/ELO (G-17, G-19) |

## 2. Đường dẫn (tương đối `code/`)

| Dữ liệu | Đường dẫn mặc định | Ghi chú |
|---|---|---|
| Catalog local / fixture | `tests/fixtures/…`, `data/catalog_cache/<tft_set>/` | P1 = `fixture_mini` |
| Catalog theo patch | `data/catalog_cache/<tft_set>/<patch>/` | Static sync Data Dragon (sau P1) |
| Ảnh / icon đã chuẩn hoá | `data/catalog_cache/<tft_set>/<patch>/assets/` | Sau Set 19.1: không giả định spritesheet |
| Meta snapshot | `data/meta_snapshots/<patch>/stats.json` | avg placement, top4, pick rate |
| Manifest sync | `data/catalog_cache/.../manifest.json` | schema version parser, nguồn, thời điểm sync |

## 3. Static sync (Data Dragon) — phase: ngay sau P1

1. Đọc `versions.json` theo `meta_sync.schedule` + lúc khởi động (nếu `enabled`).
2. Patch mới → tải dữ liệu TFT công khai; parser **có version** + schema validate.
3. Chuẩn hoá vào Data Catalog; gắn patch/set; giữ bản cũ.
4. **Set 19.1+**: đọc lại tài liệu Riot trước khi thiết kế parser (bỏ spritesheet, đổi tên file/định danh/schema).
5. Lỗi → không ghi đè catalog đang dùng; phát log/`META_SYNC_FAILED`.

## 4. Meta aggregator (Riot TFT API) — phase: trước P6

1. `tft-league-v1` → danh sách người chơi cao cấp theo `regions`/`tiers`.
2. `tft-match-v1` → trận gần đây tới `sample_size`, lọc `min_games_threshold`.
3. Tổng hợp ẩn danh theo patch; loại Legend WR.
4. Key: chỉ `TFTA__RIOT__API_KEY` (env); HTTPS; rate limit + backoff + cache; chạy nền.
5. Không hardcode regions/tiers/sample trong code.

## 5. Live Advisor (P6)

- Nạp snapshot đã khoá tại `MATCH_START` / vào `LOADING`.
- Trong trận: đọc snapshot khoá; **cấm** gọi sync/aggregator trên hot path.
- Overlay `augment_stats_static` (enum/schema P6; mặc định tắt; chỉ bật khi `policy_review` §6 có ngày) chỉ đọc snapshot khoá.
- Kiểm chứng: **S-26** (key không log; snapshot bất biến; sync lỗi giữ catalog).
