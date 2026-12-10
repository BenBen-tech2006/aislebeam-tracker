# App mô phỏng 3D AisleBeam: yêu cầu (T-015, T-016)

**Mục tiêu.** Một phần mềm 3D kiểu Revit thu gọn, chạy trên web: dựng mặt bằng (nhà kho, phân xưởng, cảng), đặt anten, bấm **Mô phỏng** để xem bản đồ RSRP/SINR/thông lượng phủ trên sàn giống cách HFSS hiển thị trường, rồi so sánh các cách đặt anten. Dùng cho video vòng 1, demo bán kết (điểm Demo/PoC V2 = 25) và chung kết.

**Chia 2 giai đoạn**

| | Nội dung | Hạn | Dùng cho |
|---|---|---|---|
| GĐ1 · T-015 | Nhà kho + công cụ cơ bản + mô phỏng + AGV | 24/12/2026 | Video vòng 1 (T-008, hạn 29/12) |
| GĐ2 · T-016 | Phân xưởng, Cảng + đủ công cụ + nạp pattern HFSS | 10/02/2027 | Bán kết 27/02/2027 |

Làm cả 3 mô hình và đủ công cụ trong 2 tuần là không thực tế cho 1 người, nên GĐ1 chỉ làm phần cần cho video.

**Ngoài phạm vi:** giải full-wave như HFSS (ở đây dùng dò tia + pattern anten), chuẩn BIM/IFC, nhiều người cùng sửa một lúc.

## 1. Nền tảng

- TypeScript + three.js (Vite), deploy lên GitHub Pages. Phần tính toán chạy trong Web Worker để giao diện không bị đứng.
- Ai cũng mở được bằng link (thầy, giám khảo), dễ quay video, không phải cài gì.
- Máy dùng để nghiệm thu: laptop của lab (GPU tích hợp), Chrome.

## 2. Ba mô hình mẫu

| Mô hình | Kích thước (D×R×C) | Nội dung | Anten mặc định | UE · lưới tính |
|---|---|---|---|---|
| Nhà kho | 60 × 40 × 10 m (như report v7) | 12 dãy kệ 1.2 × 28 × 8 m, x bắt đầu từ 4 m, bước 4.5 m (lối đi 3.3 m), y = 5–33 m; sàn và tường bê tông, mái tôn; 30 AGV | 3 AisleBeam trên tường đầu dãy kệ: x = 11.35 / 29.35 / 47.35 m, cao 9.5 m, chúc 25°. So sánh với 3 và 4 small cell gắn trần | 0.5 m · 0.5 m |
| Phân xưởng | 96 × 48 × 12 m (2 nhịp khung thép 24 m) | Cột thép 0.4 × 0.4 m, bước 6 m; 4 dây chuyền (máy CNC 3 × 2 × 2.5 m, robot hàn trong lồng 4 × 4 × 2.5 m, băng tải cao 1 m); cầu trục cao 9 m ở mỗi nhịp; 6 dãy kệ vật tư 1 × 12 × 5 m; lối đi chính 4 m; 20 AMR | 4 AisleBeam gắn trên cột giữa, cao 7.5 m (thấp hơn cầu trục). So sánh với small cell gắn trần | 0.5 m · 0.5 m |
| Cảng hàng hoá | Bãi 300 × 200 m, ngoài trời | 6 block container, mỗi block khoảng 120 × 16 m (20 bay × 6 hàng container 20 ft = 6.06 × 2.44 × 2.59 m, có thêm loại 40 ft), xếp 4–5 tầng (cao tối đa ~13 m); lối xe giữa các block 25 m; 4–6 cột đèn 30 m; 2 cẩu RTG cao 25 m; 20 xe đầu kéo | AisleBeam trên cột đèn 30 m chiếu dọc lối xe. So sánh với 1 trạm macro | 1.8 m (cabin xe) · 2 m |

## 3. Công cụ kiểu Revit (bản thu gọn)

- **Xem:** mặt bằng 2D, 3D phối cảnh, mặt đứng trước và bên; xoay, kéo, zoom; nút chọn nhanh từng view; mặt cắt ngang theo độ cao; ẩn/hiện theo lớp (kết cấu, kệ/máy, container, anten, AGV, bản đồ nhiệt).
- **Dựng hình:** thư viện đối tượng gồm tường, cột, kệ, máy, băng tải, container 20/40 ft, cột đèn, cửa, AGV, AisleBeam, small cell. Có các thao tác: click để đặt, kéo hoặc gizmo để di chuyển, xoay (bước 90° hoặc tự do), copy, xoá, **nhân mảng** (n bản cách đều dx, dy để dựng nhanh dãy kệ hay hàng container), chọn nhiều, snap lưới 0.5 m (tắt được).
- **Bảng thuộc tính:**
  - Đối tượng: kích thước, toạ độ x/y/z, góc, vật liệu. Mỗi vật liệu có suy hao xuyên và suy hao phản xạ (dB), sửa được.
  - Anten: vị trí, azimuth, downtilt, P_T, kiểu pattern (AisleBeam 8 beam, small cell, hoặc nạp file CSV), beam đang bật.
- **Tiện ích:** undo/redo ít nhất 50 bước, đo khoảng cách, lưới toạ độ và thước tỉ lệ, phím tắt (M di chuyển, R xoay, Del xoá, Ctrl+Z/Y, Ctrl+C/V).
- **File:** lưu/mở dự án `.json` gồm cảnh, anten và thông số, lưu được nhiều phương án; xuất ảnh PNG; xuất CSV bản đồ nhiệt (x, y, RSRP, SINR, throughput, nút, beam).

## 4. Mô phỏng (phần giống HFSS)

Thông số lấy đúng như `ref/sim/ana.py` và `ref/sim/rt.py`, không tự đặt số khác:

| Thông số | Giá trị |
|---|---|
| Tần số, băng thông | 3.8 GHz, 100 MHz |
| P_T mỗi nút | 20 dBm |
| Nhiễu | −174 dBm/Hz + NF 9 dB |
| AisleBeam | mảng 2×8, dx 37.5 mm, dy 45 mm; Butler 8 beam ±7.6 / ±23.2 / ±41.1 / ±67.1°; taper B [0.8, 0.8, 1, 1, 1, 1, 0.8, 0.8] |
| Small cell trần | pattern `g_ceil` trong `ana.py` |
| Suy hao | xuyên kệ 12 dB (sửa được 8 đến 18 dB); phản xạ trên kệ 6 dB, trên sàn 8 dB; thép và container coi như chắn (≥ 30 dB) |
| Thông lượng | min(0.6·log2(1+SINR), 5.5) × 100 MHz × 0.75 |

- **Kênh:** tia trực tiếp cộng phản xạ (phương pháp ảnh) bậc 1–2 trên sàn, tường, mặt kệ và container. Trong lối đi kệ thì tính nhiều lần dội như `rt.py` nếu kịp. Mỗi lần tia cắt qua một vật thì cộng suy hao xuyên của vật liệu đó. Cảng dùng cùng bộ tính, chỉ khác là không có mái.
- **Pattern:** dùng pattern lý thuyết trước (array factor × cos^q). Khi Côsin có kết quả HFSS (T-003, T-004) thì nạp CSV (θ, φ, gain dBi) để thay.
- **Hiển thị:**
  - Bản đồ nhiệt phủ trên sàn ở độ cao UE, có thang màu chỉnh được min/max, chọn được RSRP / SINR / throughput / nút phục vụ / beam phục vụ.
  - Click vào một điểm để đọc giá trị và vẽ các tia tới điểm đó.
  - Vẽ búp 3D của beam đang bật.
- **KPI:** % diện tích lối đi có SINR > 10 dB, SINR 5%, SINR trung vị, throughput 5% xấu nhất mỗi AGV khi có 30 AGV, so với yêu cầu ≥ 5 Mbps.
- **AGV động:** AGV chạy theo lối đi khoảng 2 m/s. Ở mỗi slot, mỗi nút chọn 1 AGV và bật beam theo SSB mạnh nhất (NCR, Rel-18). Tia nối anten với AGV đổi màu theo SINR. Có chế độ chạy chậm.
- **So sánh A/B:** đặt 2 phương án cạnh nhau, có thêm bản đồ hiệu (B − A).
- **Tốc độ:** nhà kho và phân xưởng (lưới 0.5 m) tính xong trong ≤ 10 s; cảng (lưới 2 m) trong ≤ 30 s; xoay/zoom ≥ 30 fps.

## 5. Nghiệm thu

**GĐ1 (T-015, hạn 24/12)**

1. Mở link là chạy, mô hình Nhà kho đúng kích thước ở mục 2.
2. Đặt, kéo, xoay, xoá, nhân mảng được kệ và anten; undo/redo chạy; lưu rồi mở lại `.json` thấy y như cũ.
3. Mô phỏng 3 AisleBeam ra kết quả khớp bản Python của T-014 (taper B): % phủ SINR > 10 dB lệch ≤ 3 điểm %, SINR 5% lệch ≤ 1.5 dB. Nếu T-014 chưa xong thì so tạm với v7 biên độ đều: 91 %, 7.6 dB.
4. 30 AGV chạy và lập lịch beam theo slot được; có nút chuyển AisleBeam ↔ small cell trần.
5. Gửi Ben đoạn quay 30–60 s trước 24/12.

**GĐ2 (T-016, hạn 10/02/2027)**

1. Có Phân xưởng và Cảng đúng mục 2; mỗi mô hình có ít nhất 2 phương án đặt anten kèm bảng KPI.
2. Đủ công cụ ở mục 3.
3. Nạp được pattern HFSS (T-004) và so với pattern lý thuyết.
4. So sánh A/B được; xuất được PNG và CSV; mỗi kịch bản có 1 ảnh để đưa vào slide bán kết.
5. Có README hướng dẫn 1 trang và video demo 2 phút.
