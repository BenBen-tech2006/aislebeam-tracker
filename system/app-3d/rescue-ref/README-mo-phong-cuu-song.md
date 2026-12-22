# Mô phỏng "cứu sóng" khi robot mất tín hiệu (AisleBeam hỗ trợ theo yêu cầu) — final-v2, 7 beam phương án B

Tất cả là **mô phỏng** (ray tracing ảnh gương của `ref/sim/rt.py` + quỹ đạo 30 AGV của `system/sim-agv`), không phải đo đạc. Bản 8 beam cũ (final-v1) nằm ở `8beam_cu/`, không dùng nữa.

## File
- `rescue_summary.json`: giả định, so sánh chính sách beam mặc định, vị trí cứu được (tổng, theo nút/beam, danh sách 7 beam, độ nhạy sai số vị trí, công suất, giảm nhiễu), sự kiện động, vùng mất sóng + thời gian rời vùng, hàng đợi nhiều robot, độ nhạy trễ/xuyên kệ/số robot, giới hạn mô hình.
- `rescue_grid.json`: lưới 1 m (hàng j = y, cột i = x, null = trong kệ): `sinr_truoc`, `sinr_sau`, `sinr_sau_icic`, `srv_cell`, `best_node` (0..2), `best_beam` (0..6), kệ, nút, ngưỡng, độ nhạy xuyên kệ 8/18 dB, `beams` (7 beam). Đây cũng là bảng tra vị trí → (nút, beam_idx) mà MCU dùng.
- `rescue_events_mau.json`: 3 sự kiện mẫu (tốt / trung bình / kém), chuỗi x, y, SINR có cứu và không cứu mỗi 0,5 s, mốc thời gian.
- `code/`: engine.py, rc.py, patch7.py (đặt 7 beam), exp2.py, final*.py, assemble.py. Cần repo aislebeam-tracker `system/sim-agv` để nạp kênh.

## 7 beam B (beam_idx tăng theo góc)
| idx | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|
| hình học AF (°) | −52,1 | −31,8 | −15,3 | 0 | +15,3 | +31,8 | +52,1 |
| đỉnh thực (°) | −47,5 | −30,0 | −14,6 | 0 | +14,6 | +30,0 | +47,5 |
| HPBW ngang (°) | 19,2 | 15,7 | 14,2 | 13,8 | 14,2 | 15,7 | 19,2 |
Cổng B7 (β=180°) nối tải 50 Ω, không dùng.

## Mô hình trong 8 dòng
1. Mạng nền: 3 cell trần omni (như "A3 trần" của sim8), tái dùng tần số 1, đủ tải. Giả định của Claude, cần Ben xác nhận.
2. 3 nút AisleBeam (tường y=0,3 m): nút j chuyển tiếp cell j; robot được cứu chuyển sang cell j và nhận thêm công suất của beam; robot khác cell trong đường beam bị cộng nhiễu.
3. Mất sóng = SINR < 3 dB; hết mất sóng ≥ 5 dB; cứu được ≥ 6 dB (≈ ≥5 Mbps khi ~10 robot/cell).
4. Chuỗi trễ 1,0 s (phát hiện 0,5 + tracker 0,3 + MCU 0,15 + SP8T ~0); tracker báo vị trí cuối, cũ 0–1 s; robot 1,5 m/s nên sai số vị trí trung bình ~2 m, tối đa ~3 m.
5. MCU tra bảng (x,y) → (nút, beam) có SINR dự đoán cao nhất còn rảnh; lái lại 1 Hz; nhả khi robot ra khỏi vùng (≥6 dB giữ 1 s) hoặc sau 60 s.
6. Bỏ qua cứu nếu robot sắp ra khỏi vùng trong <3 s.
7. Hàng đợi: K beam đồng thời mỗi nút (K=1 một pol, K=2 dual-pol), FIFO, ≤4 robot dùng chung 1 beam, dự phòng nút/beam khác.
8. 8 lần chạy × 1 giờ, 30 AGV, fading chậm σ 1,5 dB.

## Kết quả chính (xuyên kệ 12 dB, 7 beam B)
- Vùng mất sóng nền: 14,6% ô trong dãy, 2 dải dọc x≈20 và x≈38 m (giáp ranh 2 cell, do giao thoa). Robot ở lại vùng trong dãy trung vị 33 s (p95 53 s); lối ngang ~2 s nên không cứu.
- Beam cứu đưa 92% ô lên ≥3 dB, 58% lên ≥6 dB, 42% lên ≥10 dB. Giảm nhiễu liên cell 10 dB → 100% ≥10 dB; công suất nút +6 dB → 100% ≥6 dB, 58% ≥10 dB.
- Sai số vị trí: ≥6 dB giảm từ 58,4% (0 m) xuống 51,6% (1,5 m) và 41,1% (3 m).
- 30 AGV: thời gian SINR<3 dB trong dãy 96,4% → 49,4% (36,5% nếu giảm nhiễu 10 dB). Mức sự kiện: 64% lên ≥6 dB, thông lượng p5 0,6 → 3,2 Mbps.
- Chính sách mặc định: không chính sách nào (gần/xa/nhiều robot/theo vùng) tốt hơn không phát beam mặc định.
- Nhiều robot mất sóng cùng lúc: trung bình 3,7 (p95 7, max 13) với 30 AGV; dual-pol + gộp + dự phòng chờ ≈0 s tới 3 robot, ≈1 s ở 4, ≈6 s ở 10; 1 beam/nút FIFO chờ ~70 s ở 10 robot.
