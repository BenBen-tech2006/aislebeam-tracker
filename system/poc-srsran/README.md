# PoC tầng 2: srsRAN + Open5GS qua ZMQ, beam theo slot (W3)

Không RF, không phát sóng: IQ của gNB và 2–4 srsUE đi qua ZMQ trong máy. Mỗi slot có **một beam** (8 beam Butler, NCR Rel-18);
gain kênh của từng UE = SINR tra từ bản đồ ray tracing v7 theo vị trí AGV và beam đang bật.

```
srsUE x N <--ZMQ--> chanbroker <--ZMQ--> gNB (srsRAN 25.10, đã vá)
                       ^   ^                 | UDP "ABS1": mỗi slot, danh sách rnti được cấp PDSCH/PUSCH
        "ABBM" lịch beam|   |"ABSN" SNR[ue][beam] 10 Hz
                       |   +-------- ncr_ctrl.py <-- "ABUE" (ue_runner.py: C-RNTI, IP)
                       |                  |  MQTT wh1/ran/{node}/ue, wh1/node/{node}/status (schema tạm, chờ W0)
```

| Thư mục | Nội dung |
|---|---|
| `patches/` | patch srsRAN 25.10: (1) scheduler xuất lịch mỗi slot qua UDP khi đặt `AISLEBEAM_SCHED_UDP=ip:port`; (2) sửa treo khởi động trên máy ≤ 4 nhân |
| `broker/chanbroker.cpp` | broker ZMQ C++: trộn UL, nhân gain theo beam từng slot, thêm nhiễu, căn thời gian theo mẫu |
| `ctrl/ncr_ctrl.py` | chọn beam theo slot: `sync` (theo UE được cấp phát), `nosync` (đổi mỗi 100 ms, giả lập điều khiển qua MQTT), `fixed`; xuất metrics 1 Hz |
| `ctrl/ue_runner.py` | chạy srsUE, báo C-RNTI/IP cho ncr_ctrl |
| `tools/export_beam_maps.py` | tạo `data/beam_maps_v7.npz` (8 beam x 3 nút) từ `ref/sim`; mặc định suy hao mạch FR4 6 dB |
| `docker-compose.yml`, `docker/` | Open5GS 2.7.7 (+Mongo), gNB, srsUE, broker, ctrl, Mosquitto |
| `configs/scenario_4ue.json` | 4 AGV mẫu (2 đứng yên lối dễ/khó, 2 chạy dọc lối) |

## Chạy (Linux hoặc Windows + WSL2, Docker, kernel có SCTP)

Máy Windows 16 GB: làm theo [WINDOWS-WSL2.md](WINDOWS-WSL2.md) (cấu hình RAM, bật SCTP, script kiểm tra `scripts/check-env.sh`). Trên Linux: `sudo modprobe sctp`, rồi:

```bash
cd system/poc-srsran
docker compose up -d --build                 # 2 UE; N_UE=4 docker compose --profile 4ue up -d cho 4 UE. Lần đầu build 40-90 phút
docker compose logs -f ctrl                  # JSON 1 Hz: sched_pkts_per_s, beam_match, dl_mbps...
docker compose exec ue0 ping -c 5 10.45.0.1                 # cần UE đã có IP (xem log ue0)
BEAM_MODE=nosync docker compose up -d ctrl   # so sánh: beam đổi chậm thay vì theo slot
docker compose exec ctrl bash -c 'echo -n "ABCM sync" > /dev/udp/127.0.0.1/5500'   # đổi chế độ lúc chạy
```

Throughput: `docker compose exec ue0 iperf3 -c 10.45.0.1 -R` (server iperf3 đã chạy sẵn ở 5gc, địa chỉ 10.45.0.1).

## Đã kiểm chứng (container cloud 4 nhân, không có SCTP)

- gNB (đã vá) + chanbroker + srsUE: UE tìm cell, Random Access, **RRC Connected** qua broker có nhiễu 30 dB; UE thứ hai vào muộn cũng attach.
- Tap scheduler: ~920 gói/s về ncr_ctrl (thời gian thực 0.92x ở 4 nhân, 15 kHz = 1000 slot/s), trễ p99 < 0.6 ms.
- Bản đồ beam: SINR 5% trong lối đi 7.6 dB (khớp v7, vì bị giới hạn bởi nhiễu nên suy hao 6 dB FR4 không đổi con số này; trung vị 29.5 dB).

## Chưa kiểm chứng (cần máy có SCTP, tức máy của Ben sau khi làm theo WINDOWS-WSL2.md)

- Open5GS + ping/iperf: kernel container cloud không có SCTP nên NGAP không chạy được. Compose đã viết, chưa chạy được ở đây (image Open5GS build xong, 5GC khởi động đến lúc bind SCTP).
- Throughput theo beam đồng bộ bật/tắt (tiêu chí nghiệm thu W3): cần đường dữ liệu. Chưa có số liệu.
- Metrics gNB (CQI/MCS/BLER) qua remote control websocket: code có (`--gnb-ws`) nhưng chưa thử với dữ liệu thật; schema MQTT là tạm, chờ W0.

## Giới hạn đã biết

- srsUE chỉ hỗ trợ SCS 15 kHz => FDD band 3, 10 MHz, 1 slot = 1 ms (1000 slot/s, không phải 2000). TDD n78 30 kHz cần UE khác (vd. srsRAN UE mới hoặc COTS ở tầng 3).
- Luật khởi động broker: UE0 phải vào trước (`--wait-ue`), UE sau vào muộn >= 20 s; broker căn đầu luồng UE muộn theo ranh giới khung (không căn thì gNB không nhận PRACH).
- CORESET#0 index 6 (cấu hình mặc định của gNB không bắt được với srsUE 10 MHz).
- UL mặc định: mỗi UE dùng beam tốt nhất của nó (`--ul-beam` để theo lịch PUSCH). Slot không có cấp phát (SSB/SIB/RAR) = "quét": mỗi UE thấy beam mạnh nhất.
- Giả lập một nút (nút giữa, x=29.35 m). Hai nút còn lại = chạy thêm một bộ gNB khác, chưa làm.
- gNB nối thẳng UE không qua broker hoạt động; broker cần máy đủ nhanh (>= 1.0x thời gian thực) nếu không UE mất đồng bộ.
