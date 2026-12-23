# Bản chốt: Butler 8×8 FR4 v9-g07 (vòng 8) + mảng g2

Ben chốt 23/12/2026. **Mọi số là mô phỏng HFSS 2018.2, chưa đo.**

## Butler (giải nguyên board, 16 SMA)

| | IL (dB) | Lệch biên độ (dB) | Sai pha (°) | S11 (dB) | Cách ly (dB) |
|---|---|---|---|---|---|
| 3,6–4,0 GHz | 3,43 | 0,93 | 5,56 | −16,04 | −17,03 |
| 3,7–3,9 GHz | 3,21 | 0,83 | 4,24 | −17,19 | −18,01 |
| Spec | ≤ 3,5 | ≤ 1 | ≤ 6–8 | ≤ −15 | ≤ −15 |

## Ghép với mảng g2 (A9 + mạch C1 g2), 7 búp, B7 nối tải 50 Ω

| β | Cổng | Góc đỉnh 3,8 GHz | Gain 3,8 GHz (dBi, TB 2 pol) | Gain cả băng (dBi) | SLL xấu nhất | XPD min | S11 cổng |
|---|---|---|---|---|---|---|---|
| −135° | B2 | −48° | 10,86 | 9,57–11,57 | −8,46 | 11,57 | −16,23 |
| −90° | B6 | −31° | 13,14 | 12,39–13,27 | −10,8 | 21,74 | −17,35 |
| −45° | B4 | −15° | 13,47 | 13,17–13,61 | −12,14 | 16,27 | −19,45 |
| 0° | B8 | 0° | 13,47 | 13,11–13,51 | −12,0 | 14,29 | −15,47 |
| 45° | B1 | 15° | 13,34 | 13,09–13,58 | −11,04 | 16,1 | −16,79 |
| 90° | B5 | 31° | 13,08 | 12,43–13,23 | −10,17 | 18,22 | −16,74 |
| 135° | B3 | 49° | 10,73 | 9,66–11,31 | −8,92 | 10,49 | −15,32 |

| Cả băng 3,6–4,0 GHz, pol xấu hơn | Trước IL Butler + SMA | Sau IL Butler + SMA |
|---|---|---|
| Đỉnh 7 búp (dBi) | 12,8–16,8 | 9,6–13,6 |
| Thấp nhất trong ±40° (dBi) | 11,8 | 8,4 |
| Thấp nhất trong ±58° (dBi) | 10,1 | 6,6 |

Cả hai cột đã gồm hao mạch C1.

## Giới hạn cần biết

- Lệch biên độ chỉ dư 0,07 dB so với spec. Sai số lưới đo trên hai layout khác là 0,03–0,1 dB, và bản này chưa giải lại với lưới mịn.
- Chưa quét dung sai FR4 (εr, độ dày). FR4 thật lệch εr thì số có thể vượt spec.
- SMA giải HFSS riêng rồi ghép S-parameter, không nằm trong mô hình nguyên board.
- Cáp 22,5°/cột và bộ chia 1→2 giữa Butler và hai hàng anten đang giả định lý tưởng, chưa thiết kế bộ chia.
- Cách ly giữa các cổng búp khi đã nối mảng là −13,97 dB.

## Gia công

FR4 1,6 mm, εr 4,4, 2 lớp, đồng 35 µm, board 182,9 × 155,7 mm, khe đồng nhỏ nhất 0,36 mm. Lỗ PTH: 16 lỗ Ø1,5 (tâm SMA), 64 lỗ Ø1,7 (chân SMA), 58 via Ø0,6. Gerber đã đọc lại và khớp hình; phần mạch trùng hình đã giải HFSS, trừ đoạn vào chân SMA.
