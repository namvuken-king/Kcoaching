# CONFIGURATION – Cấu hình

## 1. Nguyên tắc
1. **Không hardcode**: mọi tham số có thể thay đổi nằm trong YAML; code chỉ có mặc định "an toàn" nhận từ file `config/base.yaml` (không có mặc định ẩn trong code ngoài các hằng an toàn ở §5).
2. **Thứ tự nạp (sau ghi đè trước)**: `config/base.yaml` → `config/<environment>.yaml` → biến môi trường `TFTA__<SECTION>__<KEY>` (vd `TFTA__SESSION__MAX_MATCHES_PER_SESSION=5`) → tham số CLI `--set section.key=value`.
3. **Validate khi khởi động** bằng schema; key lạ bị từ chối; lỗi gom đủ rồi báo một lần (`CFG_INVALID`).
4. Config **bất biến** sau khi nạp; `config_hash` (SHA-256 của config đã giải quyết) ghi vào `SessionRecord` và event `CONFIG_LOADED`.
5. **Hai loại file**: *app config* (tài liệu này, §3–§6) và *scenario file* (chiến lược chơi, §7). Key kiểu `economy.*`, `items.*`, `augments.*`, `board.*` nằm trong **scenario file**, không phải app config. Ngoại lệ có chủ đích: `scenario.surrender_at_stage` nằm trong app config (nguồn duy nhất; scenario file không được khai báo lại).
6. Không có secret trong repo; (hiện không cần secret nào – không gọi dịch vụ ngoài trừ tải catalog tuỳ chọn). **Không telemetry** (R-16): không có key nào bật gửi dữ liệu ra ngoài.
7. **Chỉ tiêu số là mặc định config (RV-06):** các ngưỡng của NFR (coverage, p95, accuracy…) nằm ở `quality.*`; PROJECT_SPEC chỉ tham chiếu tên key, test/CI đọc giá trị từ config.
8. **Đường dẫn tương đối `code/`** (RV-01): `config/`, `data/`, `datasets/`, `logs/`, `results/`, `reports/`, `layouts/`, `scenarios/` nằm dưới `code/`.

## 2. Các môi trường

| Môi trường | File | `adapter.type` | Mục đích | Đặc điểm chính |
|---|---|---|---|---|
| `dev` | `config/dev.yaml` | `simulator` (hoặc `replay`) | Phát triển cục bộ | Log DEBUG, sim tăng tốc ×10, 3 trận |
| `test` | `config/test.yaml` | `simulator` / `replay` | CI, test tự động | Tăng tốc ×100, seed cố định, cho phép `fault_injection`, catalog mini, không hotkey |
| `sim` | `config/sim.yaml` | `simulator` | Phiên 20 trận đầy đủ | Realtime, 20 trận, báo cáo đủ định dạng |
| `live-advisor` | `config/live-advisor.yaml` | `live_advisor` | Quan sát + A/B trên game thật | Read-only cưỡng chế, capture bật, `fault_injection` cấm, không lưu frame mặc định; `policy.profile = personal_local`; **chỉ nhóm A/B** (D-5); mọi cờ nhóm C = false trên live (V-19, G-13) |

**Chính sách theo môi trường (R-01, D-5, quyết định V-20 17/12/2026):** `base` mặc định `study_only` + nhóm C = false. `dev`/`test`/`sim` bật nhóm C cho DecisionPipeline bằng **`riot_approved` + `riot_approval_ref` (nhãn nội bộ offline, KHÔNG phải phê duyệt thật của Riot) + `riot_policy_acknowledged`**. `live-advisor` dùng **`personal_local`** (chỉ A/B); trên live mọi cờ C bị từ chối (V-20/G-13) kể cả khi có `riot_approved`+ref+ack — **không** profile live nào dùng `riot_approved` để bật C.

## 3. `config/base.yaml` (mẫu đầy đủ)

```yaml
environment: dev                      # dev | test | sim | live-advisor (file môi trường ghi đè)

adapter:
  type: simulator                     # simulator | replay | live_advisor

policy:                               # R-01: ràng buộc chính sách như ràng buộc kiến trúc (SAFETY §2.2)
  profile: study_only                 # study_only | personal_local | riot_approved
  riot_approval_ref: null             # V-20: với riot_approved trên sim/replay; trên offline là nhãn nội bộ (vd OFFLINE-*-INTERNAL), KHÔNG phải phê duyệt Riot thật
  overwolf_approval_ref: null         # tham chiếu xác nhận ứng dụng Overwolf của dự án đã được duyệt; bắt buộc nếu overlay.backend=overwolf hoặc live.state_source∈{gep,hybrid} (V-24, V-25). Quyết định 15/12/2026

session:
  max_matches_per_session: 20         # bước 1/2; áp dụng cho simulator và replay (live: bỏ qua – RV-04; dùng live.max_matches_advised)
  seed_start: 1                       # seed trận i = seed_start + i - 1
  seeds: null                         # hoặc danh sách rõ ràng, độ dài >= max_matches_per_session
  inter_match_delay_ms: 500

scenario:
  path: scenarios/default.yaml
  surrender_at_stage: "3-5"           # "<stage>-<round>" hoặc null (tắt). Chỉ simulator thực thi.
  strict_catalog_refs: true

timeouts:
  queue_seconds: 30
  load_seconds: 60

monitoring:
  stale_state_seconds: 15
  game_over_confirm_ticks: 2

recovery:
  max_attempts: 3
  transient_retries: 3
  backoff_ms: 200
  max_total_seconds: 60

action:
  max_intents_per_tick: 3
  min_interval_ms: 100
  max_consecutive_rejections: 5
  intent_ttl_ticks: 5
  conflict_resolution: priority      # priority | first_wins (RV-07)

safety:
  emergency_stop_hotkey: "ctrl+shift+f12"
  stop_latency_budget_ms: 500
  live_read_only: true                # hằng an toàn: bắt buộc true khi adapter.type = live_advisor
  enforce_import_scan: true           # quét module đã nạp theo denylist khi khởi động
  input_denylist_file: config/input_injection_denylist.txt
  riot_policy_acknowledged: false     # live_advisor từ chối khi false; chỉ true sau khi policy_review.md có ngày (D-5)

live:
  max_matches_advised: null           # null = không giới hạn (chỉ live_advisor)
  state_source: vision                # vision | gep | hybrid  (R-08, OQ-02b: GEP là adapter tuỳ chọn, chỉ đọc; gep/hybrid cần V-25)
  gep:
    ingest_ws_path: /ws/ingest/gep    # loopback, chỉ nhận từ code/apps/overlay_overwolf
    stale_seconds: 5                  # GEP im lặng quá ngưỡng ⇒ GEP_SOURCE_LOST, hybrid quay về vision

capture:                              # chỉ live_advisor
  backend: mss
  target: window                      # window | monitor (R-03)
  dpi_aware: true                     # R-03
  mode: region                        # region (chỉ vùng cần theo ScanPlan) | full_frame (R-04)
  window_title_pattern: "Teamfight Tactics|League of Legends"   # ĐỀ XUẤT – OQ-06
  queue_size: 4
  resolution: "1920x1080"             # OQ-06 (độ phân giải client dùng để chọn layout; layout lưu ở nền chuẩn 1080p – R-03)
  language: "en_US"                   # OQ-06
  reopen_backoff_ms: 3000             # R-11: mở lại capture khi mất stream
  reopen_log_every: 20                # R-11: log lần 1 rồi mỗi N lần

window_locator:                       # chỉ live_advisor (R-15, ĐỀ XUẤT – OQ-18)
  poll_ms: 1000
  require_borderless: true            # false ⇒ chỉ cảnh báo not_borderless

recognition:                          # replay + live_advisor
  layout_profile: layouts/1920x1080_en_US.yaml     # toạ độ ở nền chuẩn 1080p (R-03)
  layout_normalized_size: "1920x1080"
  ocr_engine: easyocr                 # easyocr | paddleocr | tesseract; chỉ cho vùng số nhỏ (R-02)
  templates_dir: data/templates
  models_dir: data/models
  min_field_confidence: 0.85
  min_margin: 0.15                    # R-05: ĐỀ XUẤT; margin = conf(top1) − conf(top2)
  name_match_threshold: 0.80
  confirm_frames: 2                   # R-05: N frame liên tiếp trước khi đổi GameState
  confirm_frames_core: 2              # thẻ lõi/augment
  max_low_conf_frames: 10
  allow_derived_stage: true           # R-06: suy stage từ cấp khi không đọc được (gắn derived_fields)
  no_valid_state_seconds: 10          # R-11 / F-22: watchdog; chỉ đếm khi session in-game (không QUEUEING/LOADING — dùng timeouts.queue_seconds / load_seconds)
  scan:                               # R-04: cadence theo phase, không fps cố định (ĐỀ XUẤT – hiệu chỉnh bằng benchmark)
    core_cards_ms: 275                # chỉ trong round chọn lõi (theo round_schedule)
    item_tray_ms: 500
    confirm_ms: 100
    relax_ms: 1000                    # giãn sau khi xong
    use_frame_signature: true
    thumbnail_cache: true
  perf:
    auto_low_profile: true            # R-04: tự bật hồ sơ low khi suy luận chậm
    auto_low_median_ms: 300
    auto_low_samples: 8
    idle_release_seconds: 30          # R-11: nhả tài nguyên khi rảnh
  inference:                          # R-11: worker tiến trình riêng
    engine: onnxruntime
    device: cpu                       # cpu | gpu (gpu có fallback cpu)
    cpu_fallback: true
    timeout_ms: 500
    watchdog_ms: 2000
    max_restarts: 3
  anchor:
    learn: true                       # R-03: anchor học được; fallback về mặc định
    store_dir: data/anchors

replay:
  dataset_dir: datasets/replay
  speed: 1.0
  require_labels: true

simulator:
  tick_rate_hz: 10
  clock_mode: realtime                # realtime | accelerated
  speed_multiplier: 1.0               # >= 1; dùng khi accelerated
  bot_count: 7
  queue_ticks: 20
  load_ticks: 30
  planning_seconds: 30
  combat_seconds: 25
  carousel_seconds: 20
  augment_select_seconds: 30
  augment_offer_count: 3
  action_latency_ticks: 1
  combat:
    star_multiplier: [1.0, 1.8, 3.2]          # tham số minh hoạ – hiệu chỉnh theo catalog
    item_bonus_per_item: 0.08
    noise_pct: 0.10
    base_damage_by_stage: { 1: 2, 2: 3, 3: 5, 4: 7, 5: 9 }
  fault_injection:
    enabled: false                    # chỉ được true khi environment = test
    profile: null

advisor:
  targets: [dashboard, overlay]
  suggestion_ttl_ms: 4000
  max_visible: 3
  features:                           # R-01/R-14: cờ theo tính năng, bất biến sau khi nạp; MẶC ĐỊNH TẮT trừ nhóm A/B
    static_reference: true            # nhóm A: tham chiếu tĩnh/trước trận (bảng recipe, danh sách comp từ catalog)
    post_game_report: true            # nhóm B: hậu trận (timeline, báo cáo)
    augment_hint: false               # nhóm C: trên live luôn false (D-5); sim/replay chỉ khi riot_approved+ref+ack (V-20, 17/12/2026)
    shop_marks: false
    item_craft: false
    board_hint: false                 # ĐỀ XUẤT – OQ-15
    economy_hint: false
    carousel: false
    item_select: false
    milestone_notice: false           # Live không có (OQ-09/D-5); surrender_at_stage chỉ simulator

overlay:                              # R-07, R-16 (ĐỀ XUẤT – OQ-12)
  enabled: false
  backend: window                     # window (mặc định; cửa sổ riêng Electron/Tauri) | overwolf (ow-electron/Overwolf SDK chính thức; cần V-24). KHÔNG có backend DLL-injection tự viết
  click_through: true                 # bắt buộc true khi enabled (G-14)
  exclude_from_capture: true          # bắt buộc true khi enabled (G-14)
  anchor_scale: height_1080
  hide_when_covering_selection: true
  context_isolation: true             # R-16
  node_integration: false             # R-16

dashboard:
  push_interval_ms: 200
  min_event_level: INFO

api:
  host: 127.0.0.1
  port: 8000
  allow_remote: false
  allowed_origins: ["http://localhost:5173"]

logging:
  level: INFO
  dir: logs
  rotation_mb: 50
  max_files: 20
  main_log_cap_mb: 100                # R-12: cắt nửa đầu log tổng hợp khi vượt
  console: true
  redact_keys: ["player_name", "summoner_name"]
  max_sink_failures: 5
  health_summary_seconds: 60          # R-12
  payload_sample_allow: ["tick", "phase", "stage", "gold", "level", "feature", "reason_code", "field", "confidence", "margin"]   # R-12
  max_payload_samples_per_match: 50   # R-12
  crash_log: true                     # R-12

reporting:
  formats: [json, md, html]
  output_dir: reports
  results_dir: results

storage:
  write_retries: 3

privacy:
  store_frames: false                 # opt-in (R-13); không telemetry (R-16)
  mask_player_names: true
  retention_days: 30
  recordings_dir: datasets/recordings

game_config_tool:                     # R-15 (quyết định 15/12/2026): tiện ích TÁCH RIÊNG, do người dùng kích hoạt; KHÔNG nằm trong đường live
  enabled: false
  game_dir: null                      # thư mục cài đặt game; bắt buộc khi enabled
  config_file: game.cfg
  allowed_keys: [WindowMode]          # hằng an toàn: chỉ WindowMode (V-26)
  target_window_mode: borderless
  process_names: ["League of Legends.exe", "LeagueClient.exe"]   # ĐỀ XUẤT – xác minh theo bản game; đang chạy ⇒ từ chối
  backup_dir: data/game_cfg_backups
  require_confirmation: true          # bắt buộc true (V-26)

clip_recorder:                        # R-13 (ĐỀ XUẤT – OQ-17); cần privacy.store_frames=true
  enabled: false
  format: png_sequence                # png_sequence | mp4
  max_clip_minutes: 45
  max_disk_mb: 2048

quality:                              # RV-06: chỉ tiêu số của NFR là MẶC ĐỊNH CONFIG (ĐỀ XUẤT – OQ-08), không hằng số trong spec
  coverage_overall: 0.80
  coverage_core: 0.90
  max_file_lines: 400
  sim_tick_p95_ms: 50
  decision_p95_ms: 20
  live_latency_p95_ms: 500
  live_cpu_core_pct: 15
  soak_completion_rate: 0.99
  worker_restart_seconds: 5           # R-11: thời gian tối đa để worker nhận diện khởi động lại
  calibration_error_max: 0.02
  no_guess_min: 0.95
  accuracy:
    stage_round: 0.99
    gold_hp_level: 0.98
    shop_champion: 0.95
    augment_name: 0.95
    board_position: 0.95
    item: 0.90
    phase: 0.98                       # TESTING_PLAN §7 phase accuracy ≥ 98%
    max_weak_rate: 0.10               # R-05: ĐỀ XUẤT

data_catalog:
  tft_set: null                       # BẮT BUỘC đặt (OQ-06), trừ môi trường test dùng catalog mini
  source: local                       # local | community_dragon | data_dragon (ĐỀ XUẤT)
  cache_dir: data/catalog_cache
  version: latest
  alias_file: data/catalog_aliases.yaml   # R-09: alias nhiều biến thể ID/tên
  fail_on_unknown_key: false          # R-09: true ⇒ UNKNOWN_CATALOG_KEY là lỗi (dùng ở test)

# D-6 (đã chốt): meta_sync — mặc định tắt; P1 vẫn fixture_mini; static sync sau P1; aggregator trước P6
meta_sync:
  enabled: false
  schedule: "0 */6 * * *"             # cron-like; không hardcode trong code
  regions: []                         # ví dụ ["kr", "na1"] — điền qua config
  tiers: []                           # ví dụ ["CHALLENGER", "GRANDMASTER"]
  sample_size: 200
  min_games_threshold: 50
  # API key: chỉ TFTA__RIOT__API_KEY (env); không có trong yaml commit
```

## 4. Ghi đè theo môi trường

```yaml
# config/dev.yaml
environment: dev
logging: { level: DEBUG }
session: { max_matches_per_session: 3 }
simulator: { clock_mode: accelerated, speed_multiplier: 10 }
```
```yaml
# config/test.yaml
environment: test
logging: { level: DEBUG, console: false, dir: .tmp/test-logs }
session: { max_matches_per_session: 3, seed_start: 1000 }
safety: { emergency_stop_hotkey: null, stop_latency_budget_ms: 500 }
simulator:
  clock_mode: accelerated
  speed_multiplier: 100
  fault_injection: { enabled: true }
data_catalog: { source: local, tft_set: "fixture_mini" }
policy: { profile: study_only }
reporting: { output_dir: .tmp/test-reports, results_dir: .tmp/test-results }
```
```yaml
# config/sim.yaml
environment: sim
adapter: { type: simulator }
session: { max_matches_per_session: 20 }
simulator: { clock_mode: realtime }
scenario: { surrender_at_stage: "3-5" }
# V-20 (17/12/2026): sim/replay needs riot_approved + ref + ack to enable group C.
# riot_approval_ref = INTERNAL offline label — NOT a real Riot approval. Live never uses this path for C.
policy:
  profile: riot_approved
  riot_approval_ref: OFFLINE-SIM-INTERNAL
safety: { riot_policy_acknowledged: true }
advisor:
  features:
    augment_hint: true
    shop_marks: true
    item_craft: true
    board_hint: true
    economy_hint: true
    carousel: true
    item_select: true
    milestone_notice: true
```
```yaml
# config/live-advisor.yaml
environment: live-advisor
adapter: { type: live_advisor }
safety:
  live_read_only: true
  enforce_import_scan: true
  stop_latency_budget_ms: 1000
  riot_policy_acknowledged: false   # người dùng tự đặt true SAU KHI đã kiểm chứng chính sách Riot hiện hành
policy: { profile: personal_local }       # mục tiêu P6 (D-5); mọi cờ C = false trên live (V-19, G-13)
advisor: { features: { static_reference: true, post_game_report: true } }
overlay: { enabled: false }
privacy: { store_frames: false }
logging: { level: INFO }
simulator: { fault_injection: { enabled: false } }
```

## 5. Quy tắc validate chéo (cross-key) và hằng an toàn

| # | Quy tắc | Lỗi |
|---|---|---|
| V-01 | `adapter.type = live_advisor` ⇒ `environment = live-advisor` **và** `safety.live_read_only = true` **và** `enforce_import_scan = true` (không thể tắt) | `SAFETY_VIOLATION` |
| V-02 | `environment = sim` ⇒ `adapter.type = simulator` | `CFG_INVALID` |
| V-03 | `adapter.type = live_advisor` chỉ hợp lệ khi `environment = live-advisor` (không cho dev/test/sim) | `CFG_INVALID` |
| V-04 | `simulator.fault_injection.enabled = true` ⇒ `environment = test` | `SAFETY_VIOLATION` |
| V-05 | `1 ≤ session.max_matches_per_session ≤ 100` (trần 100: ĐỀ XUẤT, OQ-08). Ở `live_advisor` khoá này bị bỏ qua (cảnh báo nếu khác mặc định) | `CFG_INVALID` |
| V-06 | `session.seeds` khác null ⇒ `len ≥ max_matches_per_session` | `CFG_INVALID` |
| V-07 | `scenario.surrender_at_stage` khớp `^[1-9][0-9]*-[1-9][0-9]*$` hoặc null; mốc phải tồn tại trong `round_schedule` của catalog | `CFG_INVALID` |
| V-08 | `safety.stop_latency_budget_ms ∈ [100, 1000]` | `CFG_INVALID` |
| V-09 | `environment ∈ {sim, live-advisor}` ⇒ `safety.emergency_stop_hotkey` khác rỗng | `CFG_INVALID` |
| V-10 | `api.host` phải là loopback trừ khi `api.allow_remote = true` | `CFG_INVALID` |
| V-11 | `privacy.store_frames = true` ⇒ `privacy.retention_days ≥ 1` | `CFG_INVALID` |
| V-12 | `simulator.clock_mode = accelerated` ⇒ `speed_multiplier ≥ 1` | `CFG_INVALID` |
| V-13 | `recovery.max_total_seconds ≥ recovery.backoff_ms/1000 × recovery.transient_retries` | `CFG_INVALID` |
| V-14 | `data_catalog.tft_set` khác null (trừ `environment = test`) | `CFG_INVALID` |
| V-15 | `recognition.layout_profile` tồn tại và khớp `capture.resolution`/`language` khi `adapter.type ≠ simulator` | `CFG_INVALID` |
| V-16 | Key không có trong schema | `CFG_INVALID` |
| V-17 | `adapter.type = live_advisor` ⇒ `safety.riot_policy_acknowledged = true` (sau khi `policy_review.md` có ngày; chỉ xác nhận đã đọc, không thay thế tuân thủ) | `SAFETY_VIOLATION` |
| V-18 | `policy.profile = study_only` ⇒ `adapter.type ≠ live_advisor` (R-01) | `SAFETY_VIOLATION` |
| V-19 | `policy.profile = personal_local` ⇒ **mọi** cờ realtime (`augment_hint, shop_marks, item_craft, board_hint, economy_hint, carousel, item_select, milestone_notice`) = false (R-01, R-14) | `SAFETY_VIOLATION` |
| V-20 | Cờ nhóm C = true: trên **`live_advisor` luôn từ chối** (D-5), bất kể profile/ref/ack. Trên **simulator/replay**: cần `riot_approved` + `riot_approval_ref` ≠ null + `riot_policy_acknowledged` (quyết định 17/12/2026; ref offline = nhãn nội bộ, không phải duyệt Riot thật) | `SAFETY_VIOLATION` |
| V-21 | `overlay.enabled = true` ⇒ `click_through = true`, `exclude_from_capture = true`, `context_isolation = true`, `node_integration = false` (R-07, R-16; guard G-14) | `SAFETY_VIOLATION` |
| V-22 | `clip_recorder.enabled = true` ⇒ `privacy.store_frames = true` (R-13) | `CFG_INVALID` |
| V-23 | `recognition.inference.device = gpu` ⇒ `cpu_fallback = true`; `timeout_ms < watchdog_ms`; `scan.*_ms > 0` (R-04, R-11) | `CFG_INVALID` |
| V-24 | `overlay.backend = overwolf` ⇒ `overlay.enabled = true`, `policy.profile ∈ {personal_local, riot_approved}`, `policy.overwolf_approval_ref ≠ null`, `safety.riot_policy_acknowledged = true` (quyết định 15/12/2026; SAFETY §7.2) | `SAFETY_VIOLATION` |
| V-25 | `live.state_source ∈ {gep, hybrid}` ⇒ `adapter.type = live_advisor` và cùng điều kiện như V-24 (GEP vẫn chỉ đọc) | `SAFETY_VIOLATION` |
| V-26 | `game_config_tool.enabled = true` ⇒ `game_dir ≠ null`, `backup_dir ≠ null`, `require_confirmation = true`, `allowed_keys = [WindowMode]` (không thể mở rộng bằng config); `adapter.type = live_advisor` không được đồng thời tải tiện ích (G-16) | `SAFETY_VIOLATION` |

**Hằng an toàn (không phải config, nằm trong `shared`, không có cách ghi đè):** `DRIVE_ENABLED_LIVE = false`, `LIVE_HAS_EXECUTE = false`. Test (TESTING_PLAN §10) khẳng định các hằng này và rằng không có key config nào thay đổi chúng.

## 6. Tham chiếu key đầy đủ (app config)

| Key | Kiểu | Mặc định | Validate / ghi chú |
|---|---|---|---|
| `environment` | enum | `dev` | dev/test/sim/live-advisor |
| `adapter.type` | enum | `simulator` | V-01..03 |
| `session.max_matches_per_session` | int | **20** | 1..100 (V-05) |
| `session.seed_start` | int | 1 | ≥ 0 |
| `session.seeds` | int[]\|null | null | V-06 |
| `session.inter_match_delay_ms` | int | 500 | ≥ 0 |
| `scenario.path` | path | `scenarios/default.yaml` | tồn tại, hợp lệ schema |
| `scenario.surrender_at_stage` | string\|null | **"3-5"** | V-07 |
| `scenario.strict_catalog_refs` | bool | true | id không có trong catalog → lỗi |
| `timeouts.queue_seconds` | int | 30 | > 0 |
| `timeouts.load_seconds` | int | 60 | > 0 |
| `monitoring.stale_state_seconds` | int | 15 | > 0 |
| `monitoring.game_over_confirm_ticks` | int | 2 | ≥ 1 |
| `recovery.max_attempts` | int | 3 | ≥ 0 (0 = không phục hồi) |
| `recovery.transient_retries` | int | 3 | ≥ 0 |
| `recovery.backoff_ms` | int | 200 | ≥ 0 |
| `recovery.max_total_seconds` | int | 60 | V-13 |
| `action.max_intents_per_tick` | int | 3 | ≥ 1 |
| `action.min_interval_ms` | int | 100 | ≥ 0 |
| `action.max_consecutive_rejections` | int | 5 | ≥ 1 |
| `action.intent_ttl_ticks` | int | 5 | ≥ 1 |
| `safety.emergency_stop_hotkey` | string\|null | `ctrl+shift+f12` | V-09; cú pháp tổ hợp phím |
| `safety.stop_latency_budget_ms` | int | 500 | V-08 |
| `safety.live_read_only` | bool | true | V-01 |
| `safety.enforce_import_scan` | bool | true | V-01 |
| `safety.riot_policy_acknowledged` | bool | false | V-17 (OQ-11) |
| `safety.input_denylist_file` | path | `config/input_injection_denylist.txt` | tồn tại; nội dung SAFETY §5 |
| `live.max_matches_advised` | int\|null | null | ≥ 1 nếu có; chỉ live |
| `capture.backend` | enum | `mss` | chỉ-đọc |
| `capture.window_title_pattern` | regex | xem §3 | biên dịch được |
| `capture.target` | enum | `window` | window/monitor (R-03) |
| `capture.dpi_aware` | bool | true | R-03 |
| `capture.mode` | enum | `region` | region/full_frame (R-04) |
| `capture.reopen_backoff_ms` / `reopen_log_every` | int | 3000 / 20 | ≥ 0 / ≥ 1 (R-11) |
| `window_locator.poll_ms` | int | 1000 | ≥ 200 (R-15) |
| `window_locator.require_borderless` | bool | true | R-15 |
| `capture.queue_size` | int | 4 | ≥ 1 |
| `capture.resolution` | string | `1920x1080` | `WxH` |
| `capture.language` | string | `en_US` | locale |
| `recognition.layout_profile` | path | xem §3 | V-15 |
| `recognition.ocr_engine` | enum | `easyocr` | easyocr/paddleocr/tesseract |
| `recognition.templates_dir` | path | `data/templates` | tồn tại |
| `recognition.layout_normalized_size` | string | `1920x1080` | `WxH` (R-03) |
| `recognition.models_dir` | path | `data/models` | model_contract.json phải hợp lệ (R-05) |
| `recognition.min_field_confidence` | float | 0.85 | 0..1 |
| `recognition.min_margin` | float | 0.15 | 0..1 (R-05; ĐỀ XUẤT) |
| `recognition.confirm_frames_core` | int | 2 | ≥ 1 |
| `recognition.allow_derived_stage` | bool | true | R-06 |
| `recognition.no_valid_state_seconds` | int | 10 | > 0 (R-11 / F-22); không áp dụng ở QUEUEING/LOADING |
| `quality.accuracy.phase` | float | 0.98 | 0..1; ngưỡng phase (TESTING_PLAN §7) |
| `recognition.scan.core_cards_ms` / `item_tray_ms` / `confirm_ms` / `relax_ms` | int | 275 / 500 / 100 / 1000 | V-23 (R-04; ĐỀ XUẤT) |
| `recognition.scan.use_frame_signature` / `thumbnail_cache` | bool | true | R-04 |
| `recognition.perf.auto_low_profile` / `auto_low_median_ms` / `auto_low_samples` / `idle_release_seconds` | bool/int | true / 300 / 8 / 30 | R-04, R-11 |
| `recognition.inference.engine` / `device` / `cpu_fallback` | enum/enum/bool | onnxruntime / cpu / true | V-23 (R-11) |
| `recognition.inference.timeout_ms` / `watchdog_ms` / `max_restarts` | int | 500 / 2000 / 3 | V-23 |
| `recognition.anchor.learn` / `store_dir` | bool/path | true / `data/anchors` | R-03 |
| `recognition.name_match_threshold` | float | 0.80 | 0..1 |
| `recognition.confirm_frames` | int | 2 | ≥ 1 |
| `recognition.max_low_conf_frames` | int | 10 | ≥ 1 |
| `replay.dataset_dir` | path | `datasets/replay` | |
| `replay.speed` | float | 1.0 | > 0 |
| `replay.require_labels` | bool | true | |
| `replay.playback` | enum | `frames` | `frames` (FrameObservation) or `labeled_state` (ground-truth playback for tests) |
| `simulator.tick_rate_hz` | int | 10 | 1..60 |
| `simulator.clock_mode` | enum | `realtime` | V-12 |
| `simulator.speed_multiplier` | float | 1.0 | V-12 |
| `simulator.bot_count` | int | 7 | `= 7` trừ khi catalog quy định khác |
| `simulator.queue_ticks` / `load_ticks` | int | 20 / 30 | ≥ 0 |
| `simulator.planning_seconds` / `combat_seconds` / `carousel_seconds` / `augment_select_seconds` | int | 30 / 25 / 20 / 30 | > 0 |
| `simulator.augment_offer_count` | int | 3 | 1..4 |
| `simulator.action_latency_ticks` | int | 1 | ≥ 0 |
| `simulator.combat.*` | object | xem §3 | hệ số > 0 |
| `simulator.fault_injection.enabled` / `profile` | bool / string\|null | false / null | V-04; `profile` = tên kịch bản lỗi (chỉ test) |
| `advisor.targets` | enum[] | [dashboard, overlay] | tập con {log, dashboard, overlay} |
| `advisor.suggestion_ttl_ms` | int | 4000 | ≥ 500 |
| `advisor.max_visible` | int | 3 | 1..8 |
| `advisor.features.static_reference` / `post_game_report` | bool | true | nhóm A/B (R-01) |
| `advisor.features.augment_stats_static` | bool | **false** | **D-6 đã chốt** nhóm A; enum/schema thêm ở **P6**; chỉ bật khi `policy_review` §6 có ngày; meta tĩnh đã khoá; không Legend WR |
| `advisor.features.{augment_hint, shop_marks, item_craft, board_hint, economy_hint, carousel, item_select, milestone_notice}` | bool | **false** | trên live luôn false (D-5); V-19/V-20/G-13 |
| `meta_sync.enabled` | bool | false | D-6 đã chốt; tắt = không gọi Riot API / Data Dragon sync |
| `meta_sync.schedule` / `regions` / `tiers` / `sample_size` / `min_games_threshold` | — | xem mẫu §3 | không hardcode; key API chỉ env `TFTA__RIOT__API_KEY` |
| `policy.profile` | enum | `study_only` | V-18…V-20 (R-01) |
| `policy.riot_approval_ref` | string\|null | null | V-20 |
| `overlay.enabled` | bool | false | V-21 |
| `overlay.backend` | enum | `window` | window/overwolf; overwolf ⇒ V-24 |
| `policy.overwolf_approval_ref` | string\|null | null | V-24, V-25 |
| `live.state_source` | enum | `vision` | vision/gep/hybrid; gep/hybrid ⇒ V-25 |
| `live.gep.ingest_ws_path` / `stale_seconds` | string/int | `/ws/ingest/gep` / 5 | loopback |
| `game_config_tool.enabled` | bool | false | V-26 |
| `game_config_tool.game_dir` / `config_file` / `backup_dir` | path | null / `game.cfg` / `data/game_cfg_backups` | V-26 |
| `game_config_tool.allowed_keys` / `target_window_mode` | enum[]/enum | [WindowMode] / borderless | hằng an toàn |
| `game_config_tool.process_names` / `require_confirmation` | string[]/bool | xem §3 / true | V-26 |
| `overlay.click_through` / `exclude_from_capture` / `context_isolation` | bool | true | V-21 (R-07, R-16) |
| `overlay.node_integration` | bool | false | V-21 |
| `overlay.anchor_scale` / `hide_when_covering_selection` | enum/bool | `height_1080` / true | R-07 |
| `dashboard.push_interval_ms` | int | 200 | ≥ 50 |
| `dashboard.min_event_level` | enum | INFO | DEBUG..ERROR |
| `api.host` / `api.port` | string / int | `127.0.0.1` / 8000 | V-10 |
| `api.allow_remote` | bool | false | |
| `api.allowed_origins` | string[] | localhost | |
| `logging.level` | enum | INFO | DEBUG..ERROR |
| `logging.dir` | path | `logs` | |
| `logging.rotation_mb` / `max_files` | int | 50 / 20 | ≥ 1 |
| `logging.console` | bool | true | |
| `logging.redact_keys` | string[] | [player_name, summoner_name] | |
| `logging.max_sink_failures` | int | 5 | ≥ 1 |
| `logging.main_log_cap_mb` | int | 100 | ≥ rotation_mb (R-12) |
| `logging.health_summary_seconds` | int | 60 | ≥ 5 (R-12) |
| `logging.payload_sample_allow` | string[] | xem §3 | R-12 |
| `logging.max_payload_samples_per_match` | int | 50 | ≥ 0 |
| `logging.crash_log` | bool | true | R-12 |
| `reporting.formats` | enum[] | [json, md, html] | |
| `reporting.output_dir` / `results_dir` | path | `reports` / `results` | |
| `storage.write_retries` | int | 3 | ≥ 0 |
| `privacy.store_frames` | bool | false | V-11 |
| `privacy.mask_player_names` | bool | true | |
| `privacy.retention_days` | int | 30 | ≥ 0 |
| `privacy.recordings_dir` | path | `datasets/recordings` | |
| `data_catalog.tft_set` | string | null | V-14 (OQ-06) |
| `data_catalog.source` | enum | `local` | local/community_dragon/data_dragon |
| `data_catalog.cache_dir` | path | `data/catalog_cache` | |
| `data_catalog.version` | string | `latest` | |
| `data_catalog.alias_file` | path | `data/catalog_aliases.yaml` | R-09 |
| `data_catalog.fail_on_unknown_key` | bool | false | R-09 |
| `clip_recorder.enabled` | bool | false | V-22 (R-13) |
| `clip_recorder.format` / `max_clip_minutes` / `max_disk_mb` | enum/int/int | png_sequence / 45 / 2048 | R-13 |
| `quality.*` | object | xem §3 | RV-06: chỉ tiêu NFR (coverage, p95, accuracy…); test/CI đọc từ đây |
| `action.conflict_resolution` | enum | `priority` | priority/first_wins (RV-07) |
| `live.max_matches_advised` | int\|null | null | ≥ 1 nếu có; chỉ live; → `SessionRecord.advise_limit` (RV-04) |

## 7. Scenario file (ĐỀ XUẤT – YAML, OQ-03)

Schema kiểm bằng pydantic/JSON Schema. Giá trị bên dưới là **ví dụ minh hoạ** cho cấu trúc, **không phải chiến lược đã được xác nhận**; số liệu phải hiệu chỉnh theo TFT set (OQ-06).

```yaml
# scenarios/default.yaml
scenario_id: default-sim-v1
tft_set: fixture_mini                  # phải khớp data_catalog.tft_set
description: Mẫu kịch bản kinh tế + đội hình cho simulator

target_units:                          # champion_id theo ưu tiên (Resource, Augment comp-fit)
  - champ_a
  - champ_b
  - champ_c

economy:
  min_gold_reserve: 10
  interest_breakpoints: [10, 20, 30, 40, 50]
  level_up_rules:                      # BUY_XP khi stage >= key và gold >= gold_min
    - { from_stage: "2-1", target_level: 4, gold_min: 20 }
    - { from_stage: "3-1", target_level: 6, gold_min: 30 }
    - { from_stage: "3-2", target_level: 7, gold_min: 30 }
  roll_rules:
    - { from_stage: "2-1", to_stage: "3-5", roll_if_gold_above: 50, keep_at_least: 50 }
  sell_when_bench_full: true
  fill_board_fallback: cheapest        # cheapest | none  (ĐỀ XUẤT – OQ-03)

board:
  placement_priority: [carry, tank, support]
  formation: { tank: [A1, A2, A3, A4, A5, A6, A7], carry: [D2, D3, D5, D6], support: [C1, C7] }
  fill_max_actions_per_round: 6

items:
  priority: [champ_a, champ_b]         # ưu tiên nhận item
  max_per_unit: 3
  recipes_wanted: [item_x, item_y]
  hold_components: true
  carousel_priority: [component_for_recipes_wanted, target_unit]   # PICK_CAROUSEL (ĐỀ XUẤT – OQ-15)
  choice_priority: [item_x, item_y]                               # PICK_ITEM_CHOICE (ĐỀ XUẤT – OQ-15)

augments:
  priority_list: [aug_econ_1, aug_combat_2, aug_trait_3]
  tier_scores: { silver: 1.0, gold: 2.0, prismatic: 3.0 }   # tên tier lấy từ catalog
  weights: { priority: 0.5, tier: 0.3, comp_fit: 0.2 }
  tie_break: lowest_index

intent_priority:                       # tuỳ chọn; ghi đè mặc định ở DATA_FLOW §2.2 – dùng để giải xung đột trong Action Controller (RV-07)
  SURRENDER: 100
  SELECT_AUGMENT: 90
  PICK_CAROUSEL: 60
  PICK_ITEM_CHOICE: 60
```
Validate: `champ_*`, `item_*`, `aug_*` phải có trong catalog (`scenario.strict_catalog_refs`); stage dạng `"<n>-<n>"` tồn tại trong `round_schedule`; `weights` tổng = 1.0 ± 0.001; `formation` chỉ dùng ô hợp lệ (A–D × 1–7), không trùng ô; scenario file **không** được có key `surrender_at_stage` (V: nguồn duy nhất ở app config).

## 8. Layout profile (nhận diện)
`layouts/<WxH>_<locale>.yaml` khai báo toạ độ của từng vùng đọc (gold, hp, shop[0..4], bench, board, augment[0..2], carousel, item_choice, stage...) **ở nền chuẩn 1080p** (R-03): runtime nhân `height/1080`, neo tâm ngang (thẻ lõi ±0.37·H quanh tâm), DPI-aware; kèm danh sách template, cadence mặc định theo detector (trong `recognition.scan.*` có thể ghi đè). Anchor học được ở `data/anchors/` ghi đè giá trị mặc định khi hợp lệ, có thể xoá để quay về mặc định. Thêm độ phân giải/ngôn ngữ mới = thêm file, không sửa code (OQ-06).

## 9. Danh sách kiểm tra khi thêm key mới
1. Thêm vào schema + `base.yaml` + bảng §6. 2. Thêm test validate (hợp lệ/không hợp lệ). 3. Nếu ảnh hưởng an toàn → thêm quy tắc V-xx + test SAFETY. 4. Cập nhật MODULE_SPECIFICATION của module sở hữu.
