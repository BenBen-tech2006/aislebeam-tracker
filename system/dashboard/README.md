# AisleBeam Monitor: dashboard 2D realtime (W6)

Web tĩnh, không cần build, theo dõi 30 AGV trong kho 60×40 m theo chuẩn dữ liệu W0 (`system/contracts/`). Màu chủ đạo xanh rêu `#00463c` của tracker, nền tối để quay video.

![](../../docs/img/dashboard-w6.png)

Màn hình gồm sáu ô KPI (AGV online, số xe đạt ≥ 5 Mbps, DL 5% của đội, SINR 5%, RTT p99, số cảnh báo; dòng nhỏ dưới mỗi ô là số của phương án kia để so sánh tức thì), bản đồ kho với kệ, ba nút N1–N3 và quạt beam, 30 AGV tô màu theo SINR, panel chi tiết một xe kèm sparkline 60 s, panel cảnh báo, và bảng 30 xe sắp xếp được theo từng cột.

## Chạy

Mở bằng một web server bất kỳ tại **gốc repo** (dashboard đọc `../contracts/config/registry.example.json` và font ở `assets/`):

```bash
python -m http.server 8000      # ở gốc repo
# mở http://localhost:8000/system/dashboard/
```

Trên GitHub Pages: `https://benben-tech2006.github.io/aislebeam-tracker/system/dashboard/`.

| Tham số URL | Ý nghĩa |
|---|---|
| `?src=demo` (mặc định) | Bộ giả lập rút gọn chạy ngay trong trình duyệt, không cần broker |
| `?src=mqtt&broker=ws://localhost:9001&site=wh1` | Nối broker MQTT qua WebSocket (W5, hoặc W4 với `--emit-fused`) |
| `&mode=bare` | Mở ở chế độ cell trần |
| `&agv=AGV-17` | Chọn sẵn một xe |
| `&app3d=<url>` | Hiện nút "3D ↗" trỏ tới app 3D (W7/T-015) |
| `&registry=<url>` | Danh mục kho khác |
| `&api=http://host:8080` | REST của W5 để nạp sẵn 10 phút lịch sử và cảnh báo đang bật khi mới mở trang. Mặc định cùng máy với broker, cổng 8080; `&api=off` để tắt |

Bấm vào ô nguồn dữ liệu (góc phải trên) để đổi giữa demo và broker; lựa chọn được nhớ trong trình duyệt.

## Dữ liệu

Dashboard chỉ **đọc**, đăng ký cho cả `{site}` và `{site}-bare`:

| Topic | Dùng cho |
|---|---|
| `{site}/agv/+/fused` | bản đồ, bảng, chi tiết, sparkline; trường `alarms` để hiện cảnh báo khi vào giữa chừng |
| `{site}/kpi` | ô KPI. Nếu nguồn chưa phát `kpi` thì dashboard tự tính gần đúng từ `fused` |
| `{site}/alarm` | panel cảnh báo (RAISED/CLEARED cùng id) |
| `{site}/node/+/status` | quạt beam: `beam_share` vẽ quạt mờ theo tỉ lệ slot, quạt sáng nhảy giữa các beam theo đúng tỉ lệ đó; nút đổi đỏ khi `sync ≠ LOCKED` hoặc `sched_miss_1s > 0` |

Nút **Đồng bộ beam / Cell trần** (phím tắt `B`) chỉ đổi gốc topic đang hiển thị (`wh1` ↔ `wh1-bare`). Ở chế độ cell trần, bản đồ vẽ 3 small cell gắn trần tại (x của N1–N3, y = 19 m) như `ref/sim/sim7.py`.

Giá trị có `age_ms.ran > 3000` bị làm mờ; xe `OFFLINE` chuyển xám.

Hướng quạt: `az_deg − beam_deg` tính từ +x ngược chiều kim đồng hồ (`beam_deg` dương theo chiều kim đồng hồ nhìn từ trên xuống, theo `common.schema.json`). Bản đồ vẽ tường gắn nút ở cạnh dưới, x sang phải, y lên trên.

## Phát lại 10 phút

Trình duyệt giữ 10 phút gần nhất (khung 0.5 s) cho từng gốc. Bấm **⟲ 10 phút** để phát lại từ đầu, kéo thanh trượt để tua, **● LIVE** hoặc `Esc` để về trực tiếp. Khi nối broker, dashboard gọi thêm `GET /api/replay?site=…&minutes=10` và `GET /api/alarms?active=1` của W5 (`system/backend/`) nên mở trang là có ngay 10 phút để phát lại và đủ cảnh báo đang bật; REST lỗi thì dashboard vẫn chạy bằng MQTT.

## Chế độ demo

`js/sim.js` là giả lập **rút gọn** chỉ để dashboard có dữ liệu khi chưa có W4/W5: tia trực tiếp, FSPL, 10 dB mỗi dãy kệ, pattern Butler 8 beam (frame 90°, chúc 25°, suy hao mạch FR4 6 dB), g_ceil cho cell trần, rồi bù một hằng số để 30 xe cho số gần báo cáo v7 (AisleBeam: SINR 5% ≈ 7.6 dB, DL 5% ≈ 12 Mbps; cell trần: DL 5% ≈ 4 Mbps). Số liệu chính thức lấy từ W4 (`system/sim-agv/`). Mọi bản tin demo có `"sim": true`.

Ở chế độ demo có thêm các nút chèn lỗi cho kịch bản quay video:

- **Kéo thả xe** trên bản đồ: xe đỗ ở chỗ thả 25 s rồi chạy tiếp.
- **Chắn sóng**: vật cản che xe đang chọn thêm 10 dB trong 15 s, sau 2 s bật `LOW_SINR`.
- **Mất 1 xe**: xe đang chọn mất kết nối 8 s (`AGV_LOST`, xe xám).
- **Lệch sync N1**: N1 lỡ 3 slot/s trong 2 s (`SYNC_MISS`, nút đỏ).

Kịch bản 0:40–1:30 của video: chạy demo, bấm **Cell trần** (DL 5% tụt từ ~12 xuống ~4 Mbps, nhiều xe đỏ), bấm lại **Đồng bộ beam**. Đoạn 2:20–3:00: chọn một xe, kéo vào lối sâu giữa N2–N3, bấm **Chắn sóng**.

## Kiểm thử

```bash
# 1. mọi bản tin của bộ giả lập demo đạt schema W0 (≈ 38 000 bản tin, 5 phút ảo, có chèn lỗi)
node tools/check-sim.cjs | python ../contracts/contract.py --jsonl        # in OK

# 2. đường MQTT-over-WebSocket + REST W5, không cần broker: Playwright giả broker và API
npm i --no-save mqtt-packet
node tools/check-live.cjs                                                 # in OK

# 3. phát bản ghi JSONL của W4 vào dashboard và chụp màn hình
python -m aislesim run --stdout --fast --emit-fused --duration 120 --scenario scenarios/demo.json > /tmp/w4.jsonl
node tools/check-jsonl.cjs /tmp/w4.jsonl 50 15 /tmp/w4.png
```

## Cấu trúc

```
index.html           khung trang
css/dashboard.css    giao diện (desktop, tablet, điện thoại)
js/store.js          nhận bản tin W0, trạng thái 2 gốc, lịch sử sparkline + phát lại
js/map.js            vẽ bản đồ canvas, nội suy vị trí 2 Hz → 60 fps
js/app.js            nguồn dữ liệu (demo / mqtt.js), KPI, bảng, chi tiết, cảnh báo, phát lại
js/sim.js            giả lập demo (UMD, chạy được cả trong node)
vendor/mqtt.min.js   mqtt.js 5.17.0 (MIT), bản trình duyệt
tools/               kiểm thử
```

Broker cần mở listener WebSocket, ví dụ Mosquitto: `listener 9001` + `protocol websockets`.
