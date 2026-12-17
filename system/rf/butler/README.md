# Butler 8×8 microstrip trên FR4 (W1)

Bản thiết kế mạch 0.1 (10/12/2026). Mạch ở mức sơ đồ TL; chưa có layout, chưa mô phỏng full-wave.

## Giả định (cần kiểm lại)
| Thông số | Giá trị | Ghi chú |
|---|---|---|
| Chất nền | FR4 của lab, 1 lớp, mặt dưới là ground | Ben chốt 10/12 |
| εr / tanδ | 4.4 / 0.02 | giá trị danh định, **chưa đo** |
| Bề dày h | **1.6 mm (giả định)** | chưa biết tấm lab dày bao nhiêu |
| Đồng | 35 µm, nhám RMS 1 µm | |
| f0, băng nghiệm thu | 3.8 GHz, 3.7–3.9 GHz | |
| Cổng ra | đầu nối SMA (vertical hoặc edge), nối cột anten bằng 8 cáp đồng pha | nhờ cáp nên thứ tự cổng ra trên board tự do, bỏ được 6 crossover ở tầng ra |

## Kích thước (h = 1.6 mm, tại 3.8 GHz)
| Đường | W (mm) | λg/4 (mm) |
|---|---|---|
| 50 Ω | 3.04 | 10.70 |
| 35.36 Ω (nhánh nối tiếp hybrid và crossover) | 5.22 | 10.40 |
| 25 Ω (nhánh giữa crossover) | 8.41 | 10.14 |

λg (50 Ω) = 42.8 mm; suy hao đường 50 Ω ≈ 0.128 dB/cm, tức khoảng 0.55 dB mỗi λg. Đoạn trễ: 22.5° = 2.67 mm, 45° = 5.35 mm, 67.5° = 8.02 mm (50 Ω).

## Topology
12 hybrid branch-line, 10 đoạn trễ. Số crossover phụ thuộc cách xếp trên mặt phẳng:
- **Bố cục một chiều** (B bên trái, A bên phải, dòng tín hiệu chạy trái sang phải, layout v1): cần **8 crossover** (2 ở khe A, 6 ở khe B giữa tầng 2 và 3; quy hoạch động cho thấy 8 là tối thiểu của kiểu này).
- **Bố cục gập**: nhóm 4×4 E bên trái, nhóm O bên phải (gương), 4 hybrid tầng 3 xếp dọc ở giữa. Khe B không cần crossover, tổng chỉ còn 2 (mỗi nhóm một cái ở khe A). Đổi lại cổng ra A1..A8 nằm ở giữa board (đầu nối SMA đứng), và đường O phải vòng sang cổng cùng phía với E.
Bản 0.1 của README ghi "2 crossover" là đúng cho bố cục gập nhưng mô hình netlist khi đó chưa tính việc đi dây; layout v1 chọn bố cục một chiều nên cần 8.

```
B1..B8 ─ 4 hybrid tầng 1 ─ khe A (2 crossover + đường trễ 45°) ─ 4 hybrid tầng 2
        ─ khe B (6 crossover trong 3 cột 1+2+3, đường trễ 0/22.5/45/67.5°) ─ 4 hybrid tầng 3 ─ A1..A8
```
Thứ tự hàng trên layout: B1..B8 từ trên xuống; cổng ra từ trên xuống là A1, A5, A3, A7, A2, A6, A4, A8.

| Cổng beam | Dốc pha | Góc beam |
|---|---|---|
| B1 / B8 | −22.5° / +22.5° | +7.6° / −7.6° |
| B5 / B4 | −67.5° / +67.5° | +23.2° / −23.2° |
| B3 / B6 | −112.5° / +112.5° | +41.1° / −41.1° |
| B7 / B2 | −157.5° / +157.5° | +67.1° / −67.1° |

## Kết quả mô hình TL (scikit-rf, microstrip Hammerstad–Jensen + tán sắc Kirschning)
Tính trong băng 3.7–3.9 GHz. Chưa gồm ký sinh của T-junction, bend và ghép giữa các đường.

| Chỉ tiêu | Yêu cầu | FR4 (h 1.6, εr 4.4) |
|---|---|---|
| Suy hao (−10log Σ\|S_out\|²) | ≤ 3.5 dB | 2.71 dB tại f0, 2.81 dB lớn nhất trong băng |
| Lệch biên độ giữa 8 cổng ra | ≤ 1 dB | 0.80 dB |
| Sai pha so với dốc lý tưởng | ≤ 8° | 4.1° |
| S11 cổng beam | ≤ −10 dB | ≤ −21 dB |
| Cách ly giữa các cổng beam | | ≤ −20 dB |

Độ nhạy (`python butler_fr4.py --sens`):
| Trường hợp | Suy hao | Lệch biên độ | Sai pha |
|---|---|---|---|
| εr thật 4.2 (kích thước theo 4.4) | 3.00 dB | **1.73 dB** | 7.4° |
| εr thật 4.6 | 3.04 dB | 0.79 dB | 6.3° |
| tanδ 0.025 | 3.45 dB | 0.92 dB | 4.4° |
| khe B dài 630° thay vì 450° | 3.09 dB | 0.80 dB | 4.0° |
| h 0.8 mm (thiết kế lại) | 3.02 dB | 0.80 dB | 4.0° |

Kết luận: đạt spec trên mô hình. Rủi ro lớn nhất là εr của tấm thật: lệch 0.2 so với thiết kế đã làm vỡ chỉ tiêu lệch biên độ. Nên đo εr, tanδ và h của tấm lab trước khi chốt layout.

## Kiểm tra trong HFSS Circuit (AEDT 2018.2 trên máy Ben, 10/12)
Máy lab chỉ có AEDT 2018.2 nên PyAEDT không chạy; sơ đồ được dựng bằng IronPython (`ansysedt -RunScriptAndExit`) với chất nền riêng FR4LAB (H 1.6 mm, εr 4.4, tanδ 0.02, Cu 35 µm, nhám 1 µm). Script IronPython nằm trên máy Ben (`HFSS_Analyze_Script\butler_8x8\aedt2018\`), chưa đưa vào repo.

Với chiều dài theo mô hình Python (kL = 1.00), AEDT cho mạch dời lên khoảng 100 MHz vì εeff của AEDT thấp hơn skrf. Quét hệ số kéo dài kL (mọi đoạn nhân kL, giữ W), 3.7–3.9 GHz:

| kL | Suy hao max | Lệch biên độ | Sai pha | S11 | Cách ly | Kết luận |
|---|---|---|---|---|---|---|
| 1.00 | 2.73 dB | 1.38 dB | 6.8° | −17.3 dB | −18.6 dB | không đạt (biên độ) |
| 1.02 | 2.63 | 0.65 | 3.9° | −21.6 | −21.0 | đạt |
| **1.026** | 2.69 | **0.51** | **3.4°** | −19.9 | −21.0 | **đạt, tốt nhất** |
| 1.03 | 2.72 | 0.53 | 4.2° | −18.9 | −20.0 | đạt |
| 1.04 | 2.85 | 0.78 | 6.2° | −17.0 | −18.0 | đạt sát ngưỡng |

Với kL = 1.026, hybrid S11 −35.5 dB tại 3.8 GHz, crossover truyền qua −0.62 dB; góc beam ±7.54°, ±23.24°, ±41.15°, ±67.12°. Đây là số mô phỏng AEDT; mô hình microstrip của AEDT chưa phải full-wave. `butler_netlist_aedt.json` đã nhân sẵn 1.026 (`AEDT_LEN_SCALE` trong `butler_fr4.py`); dùng chiều dài này làm điểm xuất phát cho layout.

## Layout (butler_layout.py, bản v1)
PCB 1 lớp, **172.3 × 92.8 mm**, bước hàng 10.98 mm, 8 hàng; cổng beam B1..B8 ở mép trái, cổng ra A1..A8 ở mép phải (đầu nối edge-launch hoặc vertical SMA, bước 10.98 mm, kiểm tra thân đầu nối ≤ 10 mm). Mọi hybrid và crossover nằm trên lưới nên đường nối thẳng; phần chiều dài thêm (đoạn trễ, bù crossover) là các đoạn uốn serpentine trong vùng mỗi cột. Chiều dài từng đoạn lấy từ đường tâm của chính hình học, đã nhân kL = 1.026.

Mô hình TL của chính layout (có đủ 8 crossover, **chưa có bend, T-junction, ghép giữa các đường**), 3.7–3.9 GHz:

| Chỉ tiêu | Yêu cầu | Layout v1 |
|---|---|---|
| Suy hao | ≤ 3.5 dB | **4.3 dB** (không đạt) |
| Lệch biên độ | ≤ 1 dB | **1.62 dB** (không đạt) |
| Sai pha | ≤ 8° | **10.7°** (không đạt) |
| S11 / cách ly | ≤ −10 dB | −21.6 dB / −17.5 dB |

**Full-wave (HFSS 2018, 14/12, toàn board v1, 16 cổng):** IL max 8.8 dB, lệch biên độ 30 dB, sai pha ~180°, S11 −6.1 dB; mạch dời lên trên 4.1 GHz. Kiểm tra đường 50 Ω 100 mm khớp skrf (−1.33 dB so với −1.28 dB), nên lỗi nằm ở các khối (nối T làm nhánh 35 Ω ngắn điện, serpentine khe chỉ ~1.6 mm ghép mạnh). **Bố cục v1 không dùng được**; cần chỉnh theo full-wave từng khối và đổi sang bố cục gập.

Nguyên nhân ở mô hình TL: đường đi qua cả 3 cột crossover dài khoảng 1 λg hơn bản 0.1 (~1.6 dB thêm), mỗi lần qua crossover tốn thêm ~0.25 dB so với đoạn thẳng cùng độ dài điện và pha lệch ~±4° trong băng, mà số lần qua crossover giữa các đường khác nhau (0 đến 3). Quy hoạch thứ tự cho thấy không có cách xếp nào làm đều số crossover (độ chênh tối thiểu 4 lần qua giữa các đường đi). Hướng xử lý: bố cục gập (2 crossover) hoặc cáp nhảy ở khe B.

File trong `layout/`: `butler_layout.dxf` (đồng mặt trên, viền, nhãn), `butler_layout_top.gbr`, `butler_layout_bottom.gbr` (ground phủ kín), `butler_layout_outline.gbr`, `.svg`/`.png`, `butler_layout_netlist.json`, `layout_metrics.json`, `layout_band.png`, `layout_af.png`. Gerber/DXF chưa có lỗ khoan, mặt nạ hàn, vị trí đầu nối; chỉ để xem và nhập vào HFSS 3D Layout.

## File
- `butler_layout.py`: sinh layout (DXF/Gerber/SVG), rút netlist từ hình học và mô phỏng lại.
- `butler_fr4.py`: tổng hợp kích thước, netlist, mô phỏng; `--sens` chạy độ nhạy.
- `butler_netlist.json`: 106 đoạn microstrip (W, L, node) theo mô hình Python.
- `butler_netlist_aedt.json`: cùng netlist nhưng L đã nhân 1.026 để khớp εeff của AEDT.
- `aedt_build_butler.py`: PyAEDT dựng 3 design trong HFSS Circuit (Hybrid_test, Crossover_test, Butler8x8), chạy LNA 3.5–4.1 GHz, xuất Touchstone. Nên chạy `--probe` trước để kiểm tên linh kiện `MS_TRL` và tham số của bản AEDT trên máy.
- `analyze_touchstone.py`: chấm nghiệm thu và vẽ AF từ file .s16p bất kỳ (AEDT hoặc VNA).
- `out/`: s16p, metrics.json, sensitivity.json, band.png, af_8beam.png của mô hình Python.

## Bước tiếp
1. (Xong 10/12) Chạy HFSS Circuit và hiệu chỉnh kL = 1.026.
2. Đo εr/h của tấm FR4 lab (ring resonator hoặc 2 đường dài khác nhau trên VNA) rồi sửa `SUB` và chạy lại.
3. Chọn phương án cho khe B (xem thread), rồi chạy full-wave layout trong HFSS 3D Layout (có bend, T-junction) và chỉnh chiều dài.
4. Ghép π-pad −1.9 dB (cột 1, 2, 7, 8) và SP8T vào chuỗi để tính ngân sách tổng.

## Bản v4e (17/12/2026, full-wave, mô phỏng)
Gói file ở `v4e/`: Gerber (`butler_v4e_top.gbr`, `_bottom.gbr`, `_outline.gbr`), `butler_v4e.dxf`, `butler_v4e_PTH.drl`, netlist, S-param `.s16p` (board trần và có 16 SMA), `metrics.json`, `KET_QUA_V4E.md`, `SLL_v4e.md`, `sll_v4e.{csv,json,py}`. Board 177.8 × 135.7 mm, FR4 εr 4.4, tanδ 0.02, h 1.6 mm (giả định, chưa đo), HFSS 2018.2 ghép 3 miền con lưới mịn.

| Bản | Suy hao max (dB) | Lệch biên độ (dB) | Sai pha (°) | S11 (dB) | Cách ly (dB) |
|---|---|---|---|---|---|
| v4e board trần | 3.40 | 0.90 | 3.8 | −17.3 | −18.9 |
| v4e + 16 SMA | 3.55 | 1.06 | 5.7 | −14.3 | −19.3 |
| Chỉ tiêu | ≤ 3.5 | ≤ 1 | ≤ 8 | ≤ −15 | ≤ −15 |

Chưa có góc dung sai εr/h cho v4e; hai miền con c4e_top, c4e_bot báo "Adaptive Passes did not converge"; far-field mảng chỉ đến 3.9 GHz. SLL (taper B, xấu nhất 3.7–3.9 GHz): B1/B8 −15.4/−15.0, B4/B5 −14.3/−13.7, B3/B6 −11.7/−12.1, B2/B7 −8.2/−8.1. Hiển thị trên tab Anten → Butler 8×8 (xem AGENTS.md để sinh lại dữ liệu web).
