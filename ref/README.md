# Tài liệu tham chiếu

Đọc, không sửa khi cập nhật tiến độ. Nguồn gốc nằm ở thư mục dự án của Ben; bản ở đây để cả nhóm (và app mô phỏng T-015) dùng chung.
Mọi số ở đây là **kết quả mô phỏng** (ray tracing tự viết + mô hình AF), không phải số đo.

- **Báo cáo v7 (09/12/2026):** [`report-v7/report7.html`](report-v7/report7.html) – xem online: https://benben-tech2006.github.io/aislebeam-tracker/ref/report-v7/report7.html
  Thông số kho, kệ, vị trí 3 nút, 8 beam Butler, ngân sách suy hao, kết quả so sánh. Đây là bản lưu của v7: số mảng/suy hao trong đó là **biên độ đều, 4.5 dB**, đã được thay bằng kết quả sim8 bên dưới. Phần tử anten trong Hình 8 (patch treo trên khe khí) cũng không còn là phần tử đang dùng, xem mục "Phần tử anten".
- **Code ray tracing + Monte Carlo:** [`sim/`](sim/) (Python 3, numpy, matplotlib)

## Kết quả hiện hành: sim8 (T-014, taper B) so với v7

`sim8.py` dùng cùng mô hình kênh với `sim7.py`/`sim6.py` (kho 60×40×10 m, 12 kệ, 3 nút trên tường đầu dãy kệ, xuyên kệ 12 dB), chạy cả mảng đều (v7) và taper B (π-pad −1.9 dB ở cột 1, 2, 7, 8; trọng số `[0.8 0.8 1 1 1 1 0.8 0.8]`).
Mảng đều trong sim8 tái lập đúng số v7 (91.1% / 7.6 dB / 11.8 Mbps), nên chênh lệch dưới đây chỉ do taper.
Kết quả thô: [`sim/sim8-ket-qua.txt`](sim/sim8-ket-qua.txt).

| Chỉ tiêu (mô phỏng) | v7 – đều, suy hao 4.5 dB | sim8 – taper B, tổng ≈ 5.4 dB |
|---|---|---|
| Gain beam ±7.6° / ±23.2° / ±41.1° | 17.9 / 16.8 / 14.2 dBi | **17.0 / 15.9 / 13.3 dBi** |
| SLL beam ±7.6° / ±23.2° / ±41.1° | −13.2 / −11.5 / −9.6 dB | **−16.0 / −14.4 / −12.4 dB** |
| HPBW beam ±7.6° / ±23.2° / ±41.1° | 13.3 / 14.2 / 16.4° | 13.9 / 14.8 / 17.1° |
| Phủ SINR > 10 dB, 1 AGV/nút (xuyên kệ 12 dB) | 91.1% | **91.6%** |
| SINR 5% xấu nhất, 1 AGV/nút | 7.6 dB | **7.8 dB** |
| Phủ SINR > 10 dB khi xuyên kệ 8 / 18 dB | 90.1 / 87.3% | 90.4 / 86.2% |
| 30 AGV, thông lượng DL 5%/AGV | 11.8 Mbps | **11.8 Mbps** |
| SNR UL 5%, 1 AGV/nút | 33.7 dB | 32.9 dB |

So sánh cùng mô hình: 3 cell trần 85.4% / 0.2 dB / 4.2 Mbps; 4 cell trần 100% / 13.2 dB / 18.6 Mbps.

### Độ nhạy theo suy hao mạch thật (Butler)

Hai cột trên giả định suy hao mạch 4.5 dB (+ ~0.9 dB do π-pad, đã nằm trong AF). Butler hiện chưa đạt giả định đó:

- **Butler 8×8 trên FR4, v4e (17/12, full-wave, mô phỏng)**: board trần suy hao 3.40 dB, lệch biên độ 0.90 dB, sai pha 3.8°, S11 −17.3 dB, đạt cả 5 chỉ tiêu; thêm 16 SMA: 3.55 dB, 1.06 dB, 5.7°, −14.3 dB, còn vượt chút ít ở suy hao, lệch biên độ và S11. SLL taper B xấu nhất 3.7–3.9 GHz: B3/B6 −11.7/−12.1 dB (hụt ~1 dB so −13), các beam khác đạt. Chưa có 4.0 GHz và dung sai εr/h. Số trong đoạn dưới đây là của bản v2c cũ (suy hao 3.5–3.9 dB, lệch biên độ 1.8–4.3 dB, sai pha 8–17°, tổng trước anten **6.9–7.3 dB**); sim8 chưa chạy lại với v4e.
- **RO4003C**: ước tính tổng 4.4–4.9 dB, **chưa mô phỏng**.

Chạy lại sim8 ở trường hợp xấu nhất `python sim8.py --loss 6.4 --tag _l64` (tổng ≈ 7.3 dB, kết quả [`sim/sim8-ket-qua-loss6.4.txt`](sim/sim8-ket-qua-loss6.4.txt)), taper B:

| Chỉ tiêu (mô phỏng, taper B) | tổng ≈ 5.4 dB | tổng ≈ 7.3 dB |
|---|---|---|
| Phủ SINR > 10 dB / SINR 5% (xuyên kệ 12 dB) | 91.6% / 7.8 dB | 91.5% / 7.7 dB |
| Phủ SINR > 10 dB / SINR 5% (xuyên kệ 18 dB) | 86.2% / 5.6 dB | 80.4% / 3.8 dB |
| 30 AGV, DL 5%/AGV | 11.8 Mbps | 11.7 Mbps |
| SNR UL 5% | 32.9 dB | 31.0 dB |

Ở xuyên kệ 12 dB hệ thống bị giới hạn bởi nhiễu giữa các nút nên thêm ~2 dB suy hao gần như không đổi kết quả; khi kệ chắn mạnh (18 dB) thì phủ giảm ~6 điểm %. Lệch biên độ/sai pha Butler **chưa** được đưa vào mô hình (sim8 dùng trọng số lý tưởng), nên SLL/gain ở trên là giới hạn trên.

**Uplink:** sim8 chỉ tính SNR UL cho 1 AGV/nút, chưa tính thông lượng UL khi 30 AGV chia tài nguyên. Bản rà soát hồ sơ ghi UL 5% xấu nhất ≈ 4.1 Mbps; PoC srsRAN + ZMQ ([`system/poc-srsran/`](../system/poc-srsran/)) cho UE ở lối khó (SINR ~7 dB) UL ≈ 4.0 Mbps. Yêu cầu ≥ 5 Mbps/AGV mới được chứng minh cho **DL**, UL chưa đạt.

## Phần tử anten

Phần tử HFSS đạt spec hiện tại là **H-slot crossed dipole 3.8 GHz** của Côsin (T-003), không phải patch treo trên khe khí như Hình 8 report v7. Số liệu HFSS (mô phỏng): S11 ≤ −13.3 dB toàn băng 3.6–4.0 GHz, cách ly 29.3 dB, gain 7.46 dBi, HPBW 76.6°, XPD 31.5 dB.
Nguồn: [`data/antenna/real/dpt-20261212-h-slot-crossed-dipole-3-8-ghz/result.json`](../data/antenna/real/dpt-20261212-h-slot-crossed-dipole-3-8-ghz/result.json) (hình học ở `geometry.json` cùng thư mục, xem 3D trên tab Anten › Anten thiết kế thực tế).
HPBW 76.6° hẹp hơn mức 80° mà mô hình mảng giả định (`ge` trong `sim7.py`/`sim8.py`), nên gain thật của beam ±41.1° (và ±67.1°) có thể thấp hơn bảng trên. Chờ kết quả mảng 2×8 trong HFSS (T-004).

## Chạy lại mô phỏng

```bash
cd ref/sim
python rt.py        # dò tia kho 60×40×10 m -> rt.pkl (~10 s)
python ana.py       # nạp rt.pkl, hàm suy hao/gain dùng chung
python sim8.py      # HIỆN HÀNH (T-014): pattern + phủ + 10/20/30 AGV, mảng đều vs taper B -> sim8*.pkl (~40 s)
python sim8.py --loss 6.4 --tag _l64   # độ nhạy: suy hao Butler FR4 xấu nhất (tổng ≈ 7.3 dB)
python sim7.py      # v7 (biên độ đều, LOSS 4.5): 3 cell trần vs 3 AisleBeam vs 4 cell trần -> sim7.pkl
python sim6.py      # Monte Carlo 10/20/30 AGV v7
python figs7a.py && python figs7b.py   # vẽ lại hình v7 vào ../report-v7/
```

`sim8.py --loss X`: suy hao mạch trước anten (dB) chưa gồm π-pad; mặc định 4.5 tái lập đúng kết quả 11/12. Nền nhiễu UL = NF 5 dB + X (bằng 9.5 dB của v7 khi X = 4.5).
Các file `sim2–5.py`, `figs2.py`, `sll_options.py` là bước trung gian/so sánh phương án (v5–v6, MQTT, phase shifter, taper SLL).
`*.pkl` sinh ra khi chạy, không commit.

## Gợi ý cho app mô phỏng (T-015)

- Toạ độ: kệ `x0 = 4, 8.5, …` (bước 4.5 m), rộng 1.2 m, `y = 5…33 m`, cao 8 m (`rt.py`). Nút AisleBeam `x = 11.35 / 29.35 / 47.35 m`, `y = 0.3 m`, cao 9.5 m, chúc 25° (`sim7.py`, `sim8.py`).
- Pattern mảng: hàm `g_arr(d, fr, s, w)` trong `sim8.py` (w = trọng số cột, `W_TAPER` cho phương án B); 8 hướng beam: `BT_SIN`.
- SINR theo lưới 0.5 m: chạy `sim8.py` rồi xuất `OUT[('W3t',12)]` (taper B) / `OUT[('W3u',12)]` (đều, = v7) ra JSON để app tra cứu, thay vì tính lại trong trình duyệt.
