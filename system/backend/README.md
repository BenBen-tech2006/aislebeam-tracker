# AisleBeam backend MEC (W5)

Máy chủ biên của AisleBeam 5G: nhận dữ liệu từ 30 AGV, gNB và 3 nút beam qua MQTT, ghép thành một bản ghi cho từng xe, tính KPI, bắn cảnh báo, lưu vào TimescaleDB và mở API lịch sử. Mọi định dạng theo hợp đồng v1 ở [`../contracts/`](../contracts/README.md).

```
 W4 giả lập / agent AGV ─┐                       ┌─► wh1/agv/{id}/fused  2 Hz ─► dashboard W6, app 3D W7
 exporter gNB (W3) ──────┼─► Mosquitto ─► ingest ┼─► wh1/kpi 1 Hz (retain)
 MCU nút (W2) ───────────┘   1883 / ws 9001      ├─► wh1/alarm (bật/tắt)
                                                 └─► TimescaleDB ◄── API REST :8080 (lịch sử, phát lại, CSV)
```

## Chạy

Cần Docker + Docker Compose v2.

```bash
cd system/backend
docker compose up -d --build              # broker + DB + ingest + API
docker compose --profile fake up -d       # thêm publisher giả 30 AGV (lặp kịch bản 6 cảnh báo mỗi 120 s)
docker compose logs -f ingest             # mỗi 10 s in số bản tin, số mất, trễ p99
docker compose down                       # dừng (thêm -v để xoá cả dữ liệu DB)
```

Nguồn dữ liệu thật hơn là giả lập W4 (`system/sim-agv/`, PR 4): `python -m aislesim run --broker localhost:1883 --scenario scenarios/demo.json` (đừng bật `--emit-fused`, để fused/kpi/alarm do W5 phát). W4 phát song song `wh1` và `wh1-bare`; ingest xử lý cả hai gốc.

| Cổng | Dịch vụ |
|---|---|
| 1883 | MQTT (W4, exporter gNB, MCU) |
| 9001 | MQTT-over-WebSocket (dashboard, app 3D): `ws://<máy MEC>:9001` |
| 8080 | API REST, tài liệu tương tác ở `/docs` |
| 5432 | PostgreSQL/TimescaleDB, user `mec`, mật khẩu `mec` (đổi bằng biến `PG_PASSWORD`) |

Đổi cổng bằng biến môi trường `MQTT_PORT`, `WS_PORT`, `API_PORT`, `PG_PORT` (hoặc file `.env` cạnh `docker-compose.yml`).

Sửa `../contracts/config/registry.json` (nếu không có thì dùng `registry.example.json`) hoặc `alarm-rules.json` rồi `docker compose restart ingest`, không cần build lại. Ingest kiểm hai file này bằng schema lúc khởi động và từ chối chạy nếu sai.

Mạng có proxy chặn TLS (như container cloud): build image bằng `docker build --secret id=ca,src=<ca.crt> -f backend/ingest/Dockerfile -t aislebeam-mec:latest ..` rồi `docker compose up -d`.

## Chạy trên Windows (Docker Desktop, máy 16 GB)

Đã đo trên máy 16 GB, tải 30 AGV × 10 Hz: cả stack dùng khoảng 150–250 MB RAM (DB ~150 MB, ingest ~30 MB, API ~40 MB, broker <10 MB), ingest ~15 % một nhân CPU. DB đã được giới hạn còn 1 GB cho bộ đệm (`DB_MEMORY`, mặc định `1GB`), nên máy 16 GB chạy thoải mái cùng trình duyệt và dashboard.

1. Cài [Docker Desktop](https://www.docker.com/products/docker-desktop/) (chọn backend WSL 2), mở nó lên và chờ biểu tượng cá voi báo "running".
2. (Nên làm) Giới hạn RAM cho WSL để Docker không ăn quá nửa máy: tạo file `%UserProfile%\.wslconfig` với nội dung dưới, rồi chạy `wsl --shutdown` và mở lại Docker Desktop.
   ```ini
   [wsl2]
   memory=6GB
   processors=4
   ```
3. Mở PowerShell trong thư mục repo:
   ```powershell
   cd system\backend
   docker compose up -d --build                     # lần đầu mất vài phút để tải image
   docker compose ps                                # 4 dịch vụ phải "running"/"healthy"
   docker compose --profile fake up -d              # thêm 30 AGV giả để xem dữ liệu chạy
   start http://localhost:8080/docs                 # mở API trên trình duyệt
   ```
4. Kiểm thử nghiệm thu chạy luôn trong Docker, không cần cài Python trên Windows. Tắt publisher giả trước (`docker compose stop fakepub`) vì hai nguồn cùng tên xe sẽ làm sai phép đếm:
   ```powershell
   docker compose --profile test run --rm e2e                                   # 60 s, kịch bản 6 cảnh báo
   docker compose --profile test run --rm e2e --duration 3600 --scenario loop --report /reports/e2e-1h.md
   type reports\e2e-1h.md
   ```
   Chạy trong container còn có lợi là đồng hồ của bộ kiểm thử và ingest là một (đồng hồ WSL hay lệch với Windows sau khi máy ngủ, làm số đo trễ sai).
5. Trong bài 1 giờ, cắm sạc và tắt chế độ ngủ (Settings → System → Power → Screen and sleep: Never), nếu không máy ngủ giữa chừng sẽ làm bài kiểm thử trượt.
6. Dừng: `docker compose down` (giữ dữ liệu) hoặc `docker compose down -v` (xoá cả DB).

Ổ đĩa: telemetry thô khoảng 200 MB mỗi giờ chạy 30 xe, giữ 24 h nên chạy liên tục cả ngày chiếm tối đa ~5 GB rồi tự xoá dần; fused 1 s được nén sau 1 ngày. Chạy demo vài giờ thì không đáng kể.

Nếu clone repo bằng Git for Windows, file `.gitattributes` trong thư mục này giữ xuống dòng kiểu LF cho cấu hình Mosquitto và SQL, nên không cần chỉnh `core.autocrlf`.

## Ingest làm gì

Một luồng xử lý duy nhất (không khoá) nhận bản tin từ hàng đợi paho, kiểm schema W0 (bản tin sai bị bỏ và đếm vào `rx_invalid`), cập nhật trạng thái sống, và cứ đúng biên 0.5 s của đồng hồ thì chạy một nhịp fuse. Luồng ghi DB gom dòng và `COPY` mỗi 0.25 s; DB mất kết nối thì giữ dòng trong RAM và ghi lại khi có lại.

Ghép khoá theo mục 3 của hợp đồng: `imsi → agv_id` từ registry, `rnti → imsi` từ topic retain `ran/{cell}/ue_map` (bản mới thay hẳn bản cũ), `(node, ssb_idx) → beam_idx` khi gNB không báo beam. Telemetry mang IMSI khác registry thì đếm `imsi_mismatch`. `seq` nhảy cóc thì đếm `seq_gaps`/`seq_lost`.

Bản fused của mỗi xe dùng số đo mới nhất của từng nguồn kèm `age_ms` (độ cũ). Xe không gửi gì ≥ 3 s, hoặc broker phát LWT, thì `state = OFFLINE`. Số liệu RAN cũ hơn 10 s thì để `null`. Xe im lặng quá 10 phút thì thôi phát fused.

KPI (`wh1/kpi`) tính trên cửa sổ trượt 10 s (lấy `win_s` của luật KPI_DL): DL phân vị 5% gộp mẫu 1 s của mọi xe online, SINR phân vị 5%, RTT p99, số xe đạt (DL 5% riêng của xe ≥ ngưỡng KPI_DL).

### Cảnh báo

Đọc `alarm-rules.json`. Bật khi điều kiện đúng liên tục `hold_s`; tắt khi giá trị qua mức `clear` liên tục `hold_s` (`<`: tắt khi ≥ clear; `>`: tắt khi ≤ clear), nên không nhấp nháy quanh ngưỡng. Số đo cũ hơn 3 s (xe mất kết nối) giữ nguyên trạng thái cảnh báo thay vì bắn thêm cảnh báo giả. Bật và tắt dùng cùng `id`; bảng `alarms` lưu cả `raised_t` và `cleared_t`.

| Metric trong luật | Lấy từ |
|---|---|
| `sinr` | `radio.sinr` mới nhất của agent |
| `dl_p5_mbps` | phân vị 5% của `dl_mbps` (RAN, 1 s/mẫu) trong `win_s`, cần ≥ 3 mẫu |
| `rtt_p99_ms` | `rtt_ms.p99` mới nhất của agent |
| `heartbeat_age_s` | giây từ lần nhận telemetry cuối; LWT tính như ≥ 3 s |
| `sched_miss_1s` | `node/{id}/status` |
| `batt_pct` | `batt.pct` mới nhất |

## Lưu trữ (TimescaleDB, `db/init.sql`)

| Bảng | Nội dung | Giữ |
|---|---|---|
| `telemetry_raw` | mọi bản telemetry (≈ 300 dòng/s) | 24 h |
| `ran_ue_raw`, `node_status_raw` | metrics gNB theo UE, trạng thái nút | 24 h |
| `agv_state_log` | đổi trạng thái, LWT | 30 ngày |
| `fused_1s` | một bản fused mỗi xe mỗi giây | 30 ngày, nén sau 1 ngày |
| `kpi_1s` | KPI mỗi giây | 30 ngày, nén sau 1 ngày |
| `alarms` | mọi lần bật/tắt | không xoá |
| `ingest_stats` | sức khoẻ ingest mỗi 10 s | 30 ngày |

## API REST (`:8080`, CORS mở cho GET)

| Endpoint | Trả về |
|---|---|
| `GET /health` | thời điểm fused/telemetry mới nhất |
| `GET /api/agvs?site=wh1` | bản fused mới nhất của từng xe (60 s gần nhất) |
| `GET /api/agv/{agv}/history?minutes=10` | chuỗi fused 1 s của một xe (đúng schema `agv-fused`) |
| `GET /api/replay?minutes=10` | `{frames:[{t, agvs:[fused…]}]}` cho nút phát lại 10 phút của dashboard |
| `GET /api/kpi?minutes=10` | chuỗi KPI 1 s (đúng schema `kpi`) |
| `GET /api/alarms?active=1` | cảnh báo đang bật (hoặc bỏ `active` để lấy lịch sử) |
| `GET /api/stats?minutes=10` | sức khoẻ ingest |
| `GET /api/export.csv?kind=fused&agv=AGV-17&minutes=60` | CSV; `kind` = fused, telemetry, ran, node, kpi, state |

Mọi endpoint lịch sử nhận `from`/`to` (ISO 8601) thay cho `minutes`.

## Kiểm thử

```bash
pip install -r ingest/requirements.txt -r ../contracts/requirements.txt pytest
python -m pytest -q tests                                  # lõi: ghép khoá, schema, 6 cảnh báo, hysteresis (không cần Docker)
python tools/e2e_check.py --duration 60                    # trên stack đang chạy: kịch bản 6 cảnh báo
python tools/e2e_check.py --duration 3600 --scenario loop --report e2e-1h.md   # nghiệm thu 1 giờ
docker compose --profile test run --rm e2e --duration 3600 --scenario loop --report /reports/e2e-1h.md  # như trên, trong Docker
```

`e2e_check.py` chạy publisher giả, nghe kết quả qua WebSocket 9001 như dashboard, rồi so với DB: số telemetry đã gửi bằng số dòng trong `telemetry_raw` (không mất bản ghi), trễ agent → fused (`age_ms.agent` + thời gian tới subscriber) p99 < 500 ms, mọi bản tin ra đạt schema, 6 cảnh báo bật rồi tắt, fused đúng 2 Hz.

`tools/fakepub.py` chỉ là nguồn dữ liệu giả để thử đường ống trong lúc chờ W4. Kênh vô tuyến trong đó là mô hình đồ chơi theo khoảng cách, không dùng số liệu này cho thuyết minh.

## Chưa làm / lưu ý

- Broker chưa bật xác thực (mạng lab). Trước khi nối ra ngoài: thêm `password_file` + ACL trong `mosquitto/mosquitto.conf`.
- Dashboard mở từ GitHub Pages (https) không gọi được `ws://` hay `http://` của máy lab vì trình duyệt chặn nội dung lẫn; khi demo thì mở dashboard từ file/local server, hoặc đặt reverse proxy TLS trước cổng 9001/8080.
- Publisher giả chỉ phát `wh1`. Với W4 (phát cả `wh1-bare`), đã chạy thử 215 s kịch bản demo: 25 020 fused, 862 kpi, 685 alarm, 0 bản tin sai schema; SYNC_MISS N2 (120–140 s) và AGV_LOST AGV-23 (LWT lúc 180 s) bắn đúng.
