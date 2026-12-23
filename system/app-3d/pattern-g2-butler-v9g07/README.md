# Pattern CHỐT (mô phỏng): mảng FR4 g2 (A9 + mạch C1) + Butler FR4 v9-g07 (vòng 8), 7 beam

Ben chốt 23/12/2026. **Mọi số là mô phỏng HFSS 2018.2, chưa đo.** Thay bản tạm `TAM-g2-v4e` (đã xoá); cấu trúc file và tên cột giữ nguyên, chỉ đổi tên file và số.

- `sau-IL/beam_0..6_g2-butler-v9g07.csv`: gain (dBi) theo azimuth −90…90° bước 1°, f0 = 3,8 GHz, trung bình công suất 2 pol, 1 W vào cổng beam. Là pattern ghép S-parameter thật của Butler v9-g07 + 16 SMA + mạch C1 + mảng g2 (không còn là dịch phẳng như bản tạm). Chưa gồm hao ngoài Butler 2,7 dB (cáp, chia 1→2, SP8T).
- `truoc-IL/…`: mảng g2 + mạch C1, trước Butler (giống bản tạm).
- `manifest.json`: đỉnh, gain, IL, SLL, XPD, S11 từng beam và cổng Butler. Thứ tự beam theo góc tăng: B2 −48°, B6 −31°, B4 −15°, B8 0°, B1 +15°, B5 +31°, B3 +49° (đã kiểm với vòng 8); B7 nối tải 50 Ω.
- `KET_QUA_V9G07.md`: số Butler, bảng 7 búp, giới hạn (chưa quét dung sai FR4, cáp 22,5°/cột và bộ chia 1→2 giả định lý tưởng).

Hướng dẫn dùng trong app: `docs/T-017-antigravity.md`.
