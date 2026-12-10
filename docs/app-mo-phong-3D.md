# App mô phỏng 3D nhà kho AisleBeam: yêu cầu (T-015)

**Mục tiêu.** Một phần mềm 3D kiểu Revit thu gọn, chạy trên web, **chỉ làm mô hình nhà kho**. Người dùng dựng hoặc sửa kệ, đặt anten, bấm **Mô phỏng** để xem bản đồ RSRP/SINR/thông lượng phủ trên sàn giống cách HFSS hiển thị trường, rồi so sánh các cách đặt anten. Dùng cho video vòng 1 (T-008, hạn 29/12), sau đó tái dùng cho demo bán kết.

**Hạn:** 24/12/2026, để Ben kịp dựng video.

**Ngoài phạm vi:** mô hình khác ngoài nhà kho, giải full-wave như HFSS (ở đây dùng dò tia + pattern anten), chuẩn BIM/IFC, nhiều người cùng sửa một lúc.

## 1. Nền tảng

- TypeScript + three.js (Vite), deploy lên GitHub Pages. Phần tính toán chạy trong Web Worker để giao diện không bị đứng.
- Ai cũng mở được bằng link (thầy, giám khảo), dễ quay video, không phải cài gì.
- Máy dùng để nghiệm thu: laptop của lab (GPU tích hợp), Chrome.

## 2. Mô hình nhà kho (theo report v7)

| Hạng mục | Giá trị |
|---|---|
| Kích thước | 60 × 40 × 10 m; sàn và tường bê tông, mái tôn |
| Kệ | 12 dãy, mỗi dãy 1.2 × 28 × 8 m; x bắt đầu từ 4 m, bước 4.5 m (lối đi 3.3 m); y = 5–33 m |
| AGV | 30 xe, chạy theo lối đi khoảng 2 m/s; UE cao 0.5 m |
| Anten mặc định | 3 AisleBeam trên tường đầu dãy kệ: x = 11.35 / 29.35 / 47.35 m, cao 9.5 m, chúc 25° |
| Phương án so sánh | 3 và 4 small cell gắn trần |
| Lưới tính | 0.5 m (khoảng 9.600 điểm) |

## 3. Công cụ kiểu Revit (bản thu gọn)

- **Xem:** mặt bằng 2D và 3D phối cảnh; xoay, kéo, zoom; nút chọn nhanh view; ẩn/hiện theo lớp (kệ, anten, AGV, bản đồ nhiệt).
- **Dựng hình:** thư viện gồm kệ, tường, cột, AGV, AisleBeam, small cell. Thao tác: click để đặt, kéo để di chuyển, xoay (bước 90° hoặc tự do), copy, xoá, **nhân mảng** (n bản cách đều để dựng nhanh dãy kệ), snap lưới 0.5 m (tắt được).
- **Bảng thuộc tính:**
  - Đối tượng: kích thước, toạ độ x/y/z, góc, vật liệu. Mỗi vật liệu có suy hao xuyên và suy hao phản xạ (dB), sửa được.
  - Anten: vị trí, azimuth, downtilt, P_T, kiểu pattern (AisleBeam 8 beam hoặc small cell), beam đang bật.
- **Tiện ích:** undo/redo, đo khoảng cách, phím tắt cơ bản (Del, Ctrl+Z/Y, Ctrl+C/V).
- **File:** lưu/mở dự án `.json` gồm kệ, anten và thông số; xuất ảnh PNG.

## 4. Mô phỏng (phần giống HFSS)

Thông số lấy đúng như `ref/sim/ana.py` và `ref/sim/rt.py`, không tự đặt số khác:

| Thông số | Giá trị |
|---|---|
| Tần số, băng thông | 3.8 GHz, 100 MHz |
| P_T mỗi nút | 20 dBm |
| Nhiễu | −174 dBm/Hz + NF 9 dB |
| AisleBeam | mảng 2×8, dx 37.5 mm, dy 45 mm; Butler 8 beam ±7.6 / ±23.2 / ±41.1 / ±67.1°; taper B [0.8, 0.8, 1, 1, 1, 1, 0.8, 0.8] |
| Small cell trần | pattern `g_ceil` trong `ana.py` |
| Suy hao | xuyên kệ 12 dB (sửa được 8 đến 18 dB); phản xạ trên kệ 6 dB, trên sàn 8 dB |
| Thông lượng | min(0.6·log2(1+SINR), 5.5) × 100 MHz × 0.75 |

- **Kênh:** tia trực tiếp cộng phản xạ (phương pháp ảnh) bậc 1–2 trên sàn, tường và mặt kệ. Trong lối đi kệ thì tính nhiều lần dội như `rt.py` nếu kịp. Mỗi lần tia cắt qua kệ thì cộng suy hao xuyên.
- **Pattern:** dùng pattern lý thuyết (array factor × cos^q) như tab Anten của tracker.
- **Hiển thị:**
  - Bản đồ nhiệt phủ trên sàn ở độ cao 0.5 m, có thang màu, chọn được RSRP / SINR / throughput / beam phục vụ.
  - Click vào một điểm để đọc giá trị và vẽ các tia tới điểm đó.
  - Vẽ búp 3D của beam đang bật.
- **KPI:** % diện tích lối đi có SINR > 10 dB, SINR 5%, throughput 5% xấu nhất mỗi AGV khi có 30 AGV, so với yêu cầu ≥ 5 Mbps.
- **AGV động:** ở mỗi slot, mỗi nút chọn 1 AGV và bật beam theo SSB mạnh nhất (NCR, Rel-18). Tia nối anten với AGV đổi màu theo SINR. Có chế độ chạy chậm.
- **So sánh:** có nút chuyển AisleBeam ↔ small cell trần, bảng KPI đổi theo.
- **Tốc độ:** bản đồ lưới 0.5 m tính xong trong ≤ 10 s; xoay/zoom ≥ 30 fps.

## 5. Nghiệm thu (hạn 24/12)

1. Mở link là chạy, nhà kho đúng kích thước ở mục 2.
2. Đặt, kéo, xoay, xoá, nhân mảng được kệ và anten; undo/redo chạy; lưu rồi mở lại `.json` thấy y như cũ.
3. Mô phỏng 3 AisleBeam ra kết quả khớp bản Python của T-014 (taper B): % phủ SINR > 10 dB lệch ≤ 3 điểm %, SINR 5% lệch ≤ 1.5 dB. Nếu T-014 chưa xong thì so tạm với v7 biên độ đều: 91 %, 7.6 dB.
4. 30 AGV chạy và lập lịch beam theo slot được; có nút chuyển AisleBeam ↔ small cell trần.
5. Gửi Ben đoạn quay 30–60 s trước 24/12.

**Làm thêm sau vòng 1 nếu còn thời gian (trước bán kết 27/02/2027):** mặt cắt theo độ cao, so sánh 2 phương án cạnh nhau, nạp pattern CSV từ HFSS khi Côsin xong T-004, xuất CSV bản đồ nhiệt.
