# W4: giả lập 30 AGV + kênh AisleBeam (bản sao số, Tầng 1)

Sinh dữ liệu MQTT đúng chuẩn W0 (`system/contracts/`) cho 30 AGV chạy theo nhiệm vụ trong kho v7 60×40×10 m, với kênh vô tuyến lấy từ ray tracing v7 (`ref/sim/rt.py`). Backend (W5), dashboard (W6) và app 3D (W7) dùng làm nguồn dữ liệu khi chưa có phần cứng. Mọi bản tin có `"sim": true`.

## Chạy

Python 3.10+:

```bash
cd system/sim-agv
pip install -r requirements.txt
python -m aislesim run --broker localhost:1883                       # thời gian thực, chạy mãi
python -m aislesim run --broker localhost:1883 --emit-fused \
       --scenario scenarios/demo.json --record demo.jsonl            # có fused/kpi + sự kiện quay video + ghi lại
python -m aislesim replay demo.jsonl --broker localhost:1883 --loop   # phát lại (t dời về hiện tại)
python -m aislesim run --stdout --fast --duration 30 --check          # không cần broker; --check kiểm mọi bản tin theo schema
python -m aislesim validate --fleet 900                               # nghiệm thu so với v7
python -m pytest -q tests
```

Lần chạy đầu dò tia khoảng 10 s rồi lưu `.cache/`. Docker (kèm Mosquitto, cổng 1883 và WebSocket 9001):

```bash
cd system/sim-agv && docker compose up --build
MQTT_HOST=<broker W5> docker compose up --build sim     # dùng broker có sẵn
```

Tuỳ chọn hay dùng: `--speed 4` (tua nhanh), `--drain 5` (pin tụt nhanh để thấy xe đi sạc), `--err-per-h 0` (tắt lỗi ngẫu nhiên), `--fading 0`, `--loss 4.5 --taper uniform` (cấu hình v7), `--sites wh1` (bỏ cell trần), `--seed`.

## Topic phát ra

| Topic | Nhịp | Ghi chú |
|---|---|---|
| `{site}/agv/{id}/telemetry` | 10 Hz | `pos` mỗi bản tin; `imsi, task, batt, radio, rtt_ms` 1 Hz, lệch pha theo xe |
| `{site}/agv/{id}/state` | khi đổi, QoS 1 retain | IDLE, MOVING, LOADING, UNLOADING, CHARGING, ERROR (có `err_code`); OFFLINE dạng LWT |
| `{site}/ran/{cell}/ue` | 1 Hz | `wh1`: cell G1, có `node` + `beam_idx`; `wh1-bare`: cell C1–C3, `node = null` |
| `{site}/ran/{cell}/ue_map` | khi đổi, QoS 1 retain | rnti → imsi; RNTI mới khi xe kết nối lại hoặc handover (cell trần) |
| `wh1/node/{N1..N3}/status` | 1 Hz | `beam_share` theo slot, `beam_cur`, `switches_1s`, `sched_*`; FALLBACK_RR khi mất lịch |
| `{site}/agv/{id}/fused`, `{site}/kpi` | 2 Hz / 1 Hz | chỉ khi `--emit-fused`; bản rút gọn (cảnh báo tức thời, không hold/hysteresis) để W6 chạy trước khi có W5 |

`{site}` = `wh1` (AisleBeam) và `wh1-bare` (3 cell trần), cùng quỹ đạo xe, nên dashboard so sánh chỉ cần đổi gốc topic. Khi `--emit-fused` tắt, `alarm` và `fused`/`kpi` là việc của ingest W5.

## Mô hình

**Kho và xe** (`fleet.py`). 12 dãy kệ như `rt.py`; 11 lối dọc (tâm x = 6.85 + 4.5i), lối ngang trước y = 2.5 và sau y = 36.5; 8 dock sát tường trước (y = 1.2), 8 trạm sạc sát tường sau. Xe nhận nhiệm vụ xuất (kệ → dock) hoặc nhập (dock → kệ), đi theo lối ngắn nhất, chạy bên phải làn, tăng/giảm tốc 0.8 m/s², tối đa 1.5 m/s, dừng khi có xe ngay phía trước cùng làn. Pin < 22 % thì đi sạc tới 90 %. Lỗi ngẫu nhiên 1 lần/xe/giờ chạy, kéo dài 15–45 s.

**Kênh** (`channel.py`). Dò tia ảnh gương của `ref/sim/rt.py` (phản xạ kệ tới 6 lần, sàn, xuyên kệ 12 dB/dãy), lưới 0.5 m, anten xe cao 0.5 m. Ba nút ở x = 11.35 / 29.35 / 47.35 m, y = 0.3 m, z = 9.5 m, chúc 25° (đọc từ `registry.example.json`). Mảng 8×2 sau Butler 8×8, 8 beam theo `beam_idx` của W0. Mặc định **suy hao mạch 6 dB (FR4)** và **taper B** `[0.8 0.8 1 1 1 1 0.8 0.8]`; 6 dB được hiểu là tổng gồm cả π-pad, nên taper chỉ đổi dạng búp (chuẩn hoá Σw²). Cell trần: 3 small cell omni trên trần (y = 19 m), tái sử dụng tần số 1, handover khi cell khác tốt hơn 3 dB trong 0.5 s.

**Lập lịch** (`radio.py`). Giống `mc_sync` của v7: mỗi slot 0.5 ms một nút phục vụ đúng một xe theo round-robin, bật beam tốt nhất của xe đó; xe gắn vào nút có SSB mạnh nhất. Nhiễu từ nút khác = trung bình theo slot của các beam nút đó đang dùng. Throughput = 0.6·log2(1+SINR) (trần 5.5 b/s/Hz) × 100 MHz × 0.75, chia đều số xe của nút. Thêm fading chậm AR(1) σ = 1.5 dB. Nút mất lịch thì khoá một beam mỗi giây (quay vòng theo PPS), nên xe của nút đó tụt SINR, đúng cái demo cần cho thấy giá trị của đồng bộ. CQI/MCS/BLER/RTT/UL là mô hình gần đúng để đủ trường cho W0, không phải số đo.

## Nghiệm thu (10/12/2026)

`python -m aislesim validate --fleet 900`, LP = 12 dB:

| | SINR 5 % | Throughput 5 %/AGV | Cell trần 5 % |
|---|---|---|---|
| v7 (report7) | 7.6 dB | 11.8 Mbps | 4.2 Mbps |
| Giả lập, cấu hình v7 (đều, 4.5 dB), 30 AGV × 300 lần | 7.65 dB | 12.2 Mbps | 4.23 Mbps |
| Giả lập, taper B + 6 dB FR4, 30 AGV × 300 lần | 7.7 dB | 12.3 Mbps | 4.23 Mbps |
| Đội xe chạy nhiệm vụ 15 phút (taper B, 6 dB) | 4.7 dB | 7.0 Mbps | 3.5 Mbps |

Ba hàng đầu khớp v7 trong ±10 %. Hai nhận xét:

1. **Tăng suy hao mạch 4.5 → 6 dB gần như không đổi SINR 5 %**: ở điểm xấu nhất hệ bị giới hạn bởi nhiễu giữa các nút, mà suy hao mạch giảm cả tín hiệu lẫn nhiễu như nhau. SNR giảm 1.5 dB nhưng vẫn dư (SNR 5 % ~30 dB).
2. **Khi xe chạy nhiệm vụ thật, số 5 % thấp hơn v7** (7.0 thay vì 11.8 Mbps), vì v7 rải xe đều trên lối dọc còn ở đây gần nửa thời gian xe nằm ở lối ngang trước và dock (sát tường gắn nút, dưới búp chúc 25°) và tụ thành cụm nên một nút phải chia slot cho nhiều xe hơn. Ngay dưới nút (lối ngang trước, y ≈ 2 m) xe nằm lệch ~54° so với trục búp đã chúc 25°, trong khi beam ±67° của nút bên cạnh quét dọc đúng lối này, nên SINR ở đó chỉ 3–10 dB; đây là hệ quả của hình học v7, không phải lỗi giả lập. AisleBeam vẫn gấp đôi cell trần ở phân vị 5 % (7.0 so với 3.5 Mbps; 99.3 % so với 89.5 % xe ≥ 5 Mbps).

## Kịch bản (`scenarios/*.json`)

```json
{"events": [{"at": 60, "do": "agv_error", "target": "AGV-09", "dur": 30, "code": "E101"},
            {"at": 120, "do": "node_sched_loss", "target": "N2", "dur": 20},
            {"at": 180, "do": "agv_offline", "target": "AGV-23", "dur": 15}]}
```

`agv_offline` gửi payload LWT (`state: OFFLINE, lwt: true`) rồi im lặng; hết thời gian xe kết nối lại với RNTI mới.

## Giới hạn

Một client MQTT cho cả đội nên LWT là do giả lập tự gửi chứ không phải broker. Pattern anten là AF lý thuyết; khi W8 xuất pattern HFSS 8 beam thì thay `g_arr`. Xe không tránh nhau ở giao lộ (chờ tối đa 4 s rồi đi tiếp).
