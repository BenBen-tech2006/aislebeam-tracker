# AisleBeam contract v1: chuẩn giao tiếp dữ liệu

Hợp đồng chung cho mọi phần mềm của AisleBeam 5G (W0 trong `ke-hoach-workstream.md`). Giả lập 30 AGV (W4), backend MEC (W5), dashboard (W6), app 3D (W7), firmware MCU (W2) và exporter gNB (W3) đều đọc/ghi đúng định dạng ở đây. Đổi gì thì đổi ở đây trước, chạy `python contract.py`, rồi mới sửa code.

```
system/contracts/
  schemas/          JSON Schema 2020-12, mỗi topic/file một schema; common.schema.json chứa kiểu dùng chung
  config/           registry.example.json (danh mục kho, khoá imsi→agv_id), alarm-rules.json (ngưỡng cảnh báo)
  examples/valid/   dữ liệu mẫu phải đạt     ┐ tên file: <topic, '/' thay bằng '~'>__<mô tả>.json
  examples/invalid/ dữ liệu mẫu phải trượt   ┘ hoặc <registry|alarm-rules|beam-schedule>__<mô tả>.json
  contract.py       validator: thư viện + CLI
  beam_sched.h/.py  gói UDP lịch beam gNB → MCU (C cho STM32, Python cho gNB/test)
  tests/            pytest
```

Chạy kiểm tra: `pip install -r requirements.txt && python contract.py` (in `OK`). CI chạy lại mỗi khi `system/contracts/**` đổi.

## 1. Quy ước chung

Mọi bản tin MQTT là JSON UTF-8, có `"v": 1` (phiên bản hợp đồng) và `"t"` là thời điểm **đo** theo UTC dạng `2026-12-10T08:15:02.120Z`. Bản tin do giả lập sinh ra thêm `"sim": true` để không ai nhầm số liệu giả với số đo thật khi quay video hay viết thuyết minh. Đơn vị nằm trong tên trường hoặc cố định: m, độ, m/s, dBm, dB, Mbps, ms, %. Trường đo chưa có số liệu thì gửi `null` (trong `fused`) hoặc bỏ hẳn (trong bản tin nguồn), không gửi 0.

Schema đặt `additionalProperties: false` để bắt lỗi gõ sai tên trường. Thêm trường tuỳ chọn thì thêm vào schema (vẫn v1); đổi tên, xoá, hoặc đổi nghĩa trường bắt buộc thì lên v2.

Hệ toạ độ kho: gốc ở góc tường có các nút, x chạy dọc tường gắn nút, y vào trong kho, z lên trên, đơn vị m. Hướng `hd` và `az_deg` tính từ +x ngược chiều kim đồng hồ.

Beam dùng **chỉ số logic** `beam_idx` 0..7 xếp theo góc tăng dần. Với Butler 8×8, d = 37.5 mm, 3.8 GHz:

| beam_idx | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| góc (°) | −67.1 | −41.1 | −23.2 | −7.6 | +7.6 | +23.2 | +41.1 | +67.1 |

Ánh xạ beam_idx → cổng Butler → mã 3 bit SP8T là chuyện phần cứng, nằm trong bảng hằng của firmware W2, đo xác nhận bằng VNA rồi mới chốt. Nhờ vậy board có đổi cách đi dây thì phần mềm phía trên không phải sửa.

## 2. Topic MQTT

`{site}` mặc định `wh1`. Kịch bản so sánh "cell trần" chạy song song dưới gốc `wh1-bare` với cùng schema, để nút so sánh trên dashboard chỉ cần đổi gốc topic.

| Topic | Chiều | Tần suất | QoS / retain | Schema |
|---|---|---|---|---|
| `{site}/agv/{agv_id}/telemetry` | agent AGV → broker | pos 10 Hz; batt, radio, rtt 1 Hz | 0 | `agv-telemetry` |
| `{site}/agv/{agv_id}/state` | agent → broker | khi đổi; LWT = OFFLINE | 1, retain | `agv-state` |
| `{site}/ran/{cell}/ue` | exporter gNB → broker | 1 Hz | 0 | `ran-ue` |
| `{site}/ran/{cell}/ue_map` | exporter gNB → broker | khi có UE gắn/nhả/đổi RNTI | 1, retain | `ran-ue-map` |
| `{site}/node/{node_id}/status` | MCU nút → broker | 1 Hz (kiêm heartbeat) | 0 | `node-status` |
| `{site}/agv/{agv_id}/fused` | ingest → web, app 3D | 2 Hz | 0 | `agv-fused` |
| `{site}/alarm` | ingest → web | khi bật/tắt | 1 | `alarm` |
| `{site}/kpi` | ingest → web | 1 Hz | 0, retain | `kpi` |
| `{site}/rescue/alert` | tracker → MCU cứu sóng *(đề xuất T-016)* | khi `LOST` / `RECOVERED` | 1 | `rescue-alert` |

Phần `{agv_id}`, `{cell}`, `{node_id}` trong topic phải trùng trường `agv`, `cell`, `node` trong payload; validator kiểm cả điều này. So với phác thảo trong PDF end-to-end có ba điểm khác: topic RAN đặt theo `{cell}` vì một gNB phục vụ cả ba nút (nút nào phục vụ UE nằm trong trường `node` của từng UE); thêm `ue_map` để có nguồn cho khoá rnti → imsi; thêm `kpi` để dashboard không phải tự tính phân vị 5% của cả đội. Trong `fused`, beam là `beam_idx` + `beam_deg` dạng số thay cho chuỗi `"+23.2°"`.

Ước lượng tải: 30 xe × 10 bản tin/s × ~250 byte ≈ 0.6 Mbps; ingest ghi ~300 dòng/s.

## 3. Khoá ghép agv_id ↔ IMSI ↔ RNTI

Ba nguồn gọi một xe bằng ba tên. Ingest ghép như sau:

1. **imsi → agv_id**: tĩnh, từ `config/registry.json` (đăng ký một lần khi lắp SIM). Agent cũng gửi kèm `imsi` trong telemetry để ingest phát hiện SIM lắp nhầm xe.
2. **rnti → imsi**: động, từ topic retain `{site}/ran/{cell}/ue_map`. Mỗi lần UE kết nối lại, RNTI đổi và exporter phát lại toàn bộ bảng. Ingest thay bảng cũ bằng bảng mới, không vá từng dòng.
3. **(node, ssb_idx) → beam_idx**: từ `nodes[].ssb_to_beam` trong registry, dùng khi chỉ có báo cáo SSB của modem.
4. Cửa sổ 1 s → một bản ghi `fused`, phát 2 Hz. `age_ms` cho biết số liệu của từng nguồn đã cũ bao lâu; web làm mờ giá trị khi `age_ms` > 3000.

PoC dùng PLMN thử 001/01 nên IMSI có dạng `00101` + 10 chữ số; ví dụ `AGV-17` ↔ `001010000000017`.

## 4. Gói UDP lịch beam gNB → MCU

Đây là mặt phẳng điều khiển thời gian thực, không đi qua MQTT. gNB (W3, scheduler srsRAN đã sửa) gửi UDP tới cổng **50050** của MCU từng nút, trước khoảng 4 slot. Little-endian, không padding, tối đa 200 byte:

| Byte | Trường | Kiểu | Ghi chú |
|---|---|---|---|
| 0–1 | magic | u16 | `0xAB5A` (trên dây `5A AB`) |
| 2 | ver | u8 | 1 |
| 3 | node | u8 | 1..99 (N3 → 3); MCU bỏ gói không phải của mình |
| 4–5 | seq | u16 | đếm gói, quay vòng; dùng đếm gói mất |
| 6 | count | u8 | số entry 1..32 |
| 7 | flags | u8 | dự trữ, 0 |
| 8 + 6k | sfn | u16 | 0..1023 |
| 10 + 6k | slot | u8 | 0..19 (μ = 1, SCS 30 kHz, slot 0.5 ms) |
| 11 + 6k | beam | u8 | 0..7 = beam_idx; `0xFE` giữ beam; `0xFF` slot không có UE của nút |
| 12 + 6k | rnti | u16 | chỉ để log |

Ví dụ một entry (node 2, seq 7, SFN 1023 slot 19, beam 5, RNTI 0x4601): `5a ab 01 02 07 00 01 00 ff 03 13 05 01 46`.

Luật phía MCU: slot tuyệt đối = sfn·20 + slot, quay vòng ở 20480 (10.24 s). Entry nằm trong [1, 64] slot tới thì vào bộ đệm vòng 64 ô theo `abs % 64`; entry đã qua thì tăng `sched_late_1s`. Tại xung biên slot, ô trống thì giữ beam cũ và tăng `sched_miss_1s`; ô `0xFF` thì giữ beam mà không tính lỡ. Mất lịch quá 1 s thì chuyển `mode = FALLBACK_RR` (quay vòng beam theo PPS). Gửi 1 entry/gói ở 2000 slot/s là 2000 gói/s, khoảng 110 kB/s kể cả header Ethernet/IP/UDP, nhẹ với Ethernet 100 Mbps; gói nhiều entry chỉ cần khi gNB muốn gộp để giảm ngắt trên MCU.

`beam_sched.h` (C11, có `_Static_assert` kích thước) và `beam_sched.py` mô tả cùng một định dạng; test kiểm 500 gói ngẫu nhiên khớp schema `beam-schedule`.

## 5. Ngưỡng cảnh báo

Nằm trong `config/alarm-rules.json` để chỉnh không phải sửa code. Bật khi điều kiện đúng liên tục `hold_s` giây; tắt khi giá trị qua lại ngưỡng `clear` (với `<`: tắt khi ≥ clear; với `>`: tắt khi ≤ clear), để cảnh báo không nhấp nháy quanh ngưỡng.

| type | Điều kiện bật | Tắt khi | Mức |
|---|---|---|---|
| LOW_SINR | SINR < 3 dB liên tục 2 s | ≥ 4 dB | warn |
| KPI_DL | DL phân vị 5% trong 10 s < 5 Mbps | ≥ 5.5 Mbps | crit |
| HIGH_RTT | RTT p99 (cửa sổ 1 s) > 50 ms | ≤ 40 ms | warn |
| AGV_LOST | không có telemetry/heartbeat ≥ 3 s, hoặc LWT | ≤ 1 s | crit |
| SYNC_MISS | `sched_miss_1s` > 0 | = 0 | warn |
| LOW_BATT | pin < 20 % | ≥ 25 % | info |

Ngưỡng bật lấy từ PDF end-to-end; mức tắt (hysteresis) và mức nghiêm trọng là đề xuất của W0, chỉnh được.

## 6. Dùng validator trong code

```python
import sys; sys.path.insert(0, "system/contracts")
from contract import validate_message
errs = validate_message(msg.topic, msg.payload)   # payload bytes hoặc dict; [] là đạt
```

Kiểm cả một phiên ghi: `mosquitto_sub -t 'wh1/#' -F '{"topic":"%t","payload":%p}' | python contract.py --jsonl`.

Kiểm file cấu hình: `python contract.py --kind registry config/registry.json`.
