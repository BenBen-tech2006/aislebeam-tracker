# AisleBeam so với lắp thêm cell trần (24/12/2026)

Mô phỏng, không phải đo đạc. Cùng 12 quỹ đạo × 1 giờ, cùng fading, cùng anten chốt (Butler v9-g07 + mảng g2, hao ngoài 2,7 dB), mạng nền 3 cell trần omni, xuyên kệ 6/12/18 dB. Chính sách node là chính sách trong thuyết minh (bật trước ~4 s, chỉ khi có lợi ròng và robot ở trong vùng từ 10 s). Chưa sửa thuyết minh hay web.

## Kết luận ngắn

1. **Ở 30 AGV, thêm cell trần thắng AisleBeam ở gần như mọi chỉ số, cả khi so 1 với 1.** Xuyên kệ 12 dB: +1 cell đưa thời gian mất sóng trong vùng nền từ 96,3% xuống 47–49%; 1 node xuống 65,4%; 3 node xuống 71,4%. Thông lượng 5% xấu nhất (tính theo tải thật của từng cell): nền 4,06 Mbps, +1 cell 5,03–5,08, 1 node 4,06, 3 node 3,45.
2. **Cell trần thứ 4 chỉ cần đặt hợp lý.** Vùng mất sóng của mạng nền là hai dải giữa các cell (x ≈ 20 và 38 m), nơi hai cell có công suất ngang nhau. 1 cell thêm xóa được 1 trong 2 dải (còn khoảng 48%). Bố trí lại 4 cell (đặt gần đều, ghép vào tâm lối đi gần 7,5 / 22,5 / 37,5 / 52,5 m) xóa cả hai: mất sóng trong vùng nền 0%, giây mất sóng/xe/giờ 447 → 258, p5 5,6 Mbps. Bố trí tối ưu tìm trên 36 vị trí: 148 s/xe/giờ, p5 10,3–11,6 Mbps (đây là cận trên, đã dò tối ưu trên chính bản đồ này).
3. **3 node không hơn 1 node.** Chính sách thuyết minh với 3 node cho p5 thấp hơn nền (4,02 so với 4,67 Mbps ở 12 dB) vì beam gây nhiễu; 1 node ở giữa (x = 29,35, phủ cả hai dải) cho 4,75. Node ở x = 11,35 hoặc 47,35 gần như vô ích (86,5% và 83,3%). Đây là chỗ thuyết minh (3 node) nên xem lại.
4. **AisleBeam có lợi khi đội xe thưa và xuyên kệ vừa phải.** Ở 10 AGV, xuyên kệ 12 dB: 1 node đưa mất sóng trong vùng nền xuống 42,4% và 299 s/xe/giờ, hơn +1 cell (48,8% và 326 s). Xuyên kệ 6 dB: node 364 s, +1 cell 455 s. Nhưng thông lượng theo tải thật vẫn nghiêng về cell (cell thêm dung lượng, node thì không): p5 12,35 so với 14,38 Mbps ở 12 dB. Ở 20 AGV hai bên gần ngang nhau về giây mất sóng (345 và 343 s ở 12 dB; node hơn ở 6 dB: 411 so với 500 s), cell hơn về tỷ lệ mất sóng trong vùng nền và thông lượng theo tải.
5. **Thêm cell không phải lúc nào cũng an toàn.** Ở 6 dB (kệ gần như trong suốt), +1 cell làm giây mất sóng/xe/giờ tăng nhẹ (497 → 513) và 6 cell bố trí theo 12 dB lên tới 966, có thể do tái dùng tần số 1 không có ICIC nên cell mới sinh thêm ranh giới nhiễu (tôi chưa tách riêng nguyên nhân). Mô phỏng chưa có quy hoạch tần số/công suất của nhà mạng, nên chiều này có thể có lợi cho cell khi làm thật.

## Chi phí (đọc kỹ: hai con số không ngang hàng)

| | Số liệu | Nguồn |
|---|---|---|
| 1 node, chế tạo mẫu | 8,97 triệu (≈ 341 USD), đã gồm thuế 10% và dự phòng 10% | data/budget/budget.json, 24/12 |
| Thêm 1 node (node 2, 3) | ≈ 3,94 triệu (≈ 150 USD) mỗi node | cùng file: (16,84 − 8,97) / 2 |
| 1 small cell 5G trong nhà n78 (Baicells Stellar227, 2×250 mW, PoE++) | 3.750 USD giá niêm yết; 2.999 USD ở một đại lý Mỹ | [Waveform](https://www.waveform.com/products/stellar227), [private5g.com](https://www.private5g.com/learn/private-5g-cost/) |
| Lắp đặt 1 cell | 500–2.000 USD gắn + đi dây (kho nhỏ); ví dụ trung tâm phân phối: 20.000 USD lắp và thử cho 6 radio (5 trong nhà + 1 ngoài trời, ≈ 3.300 USD/radio) | [private5g.com](https://www.private5g.com/learn/private-5g-cost/) |
| 1 cell thêm, tổng | ≈ 3.500–5.750 USD ≈ 92–151 triệu (tỷ giá 26.300) | cộng hai dòng trên |

Cell đắt gấp khoảng 10–17 lần node đầu tiên và 23–38 lần mỗi node thêm. Nhưng số của node là giá linh kiện và PCB chế tạo mẫu, chưa có biên lợi nhuận, chưa có lắp đặt; số của cell là giá bán đã gồm baseband, phần mềm, chứng nhận. So trực tiếp sẽ làm node trông rẻ hơn thực tế.

**Dự toán node còn thiếu những gì.** Budget.json không có dòng nào cho đoạn nguồn RF (bộ ghép/chia lấy tín hiệu từ cell, bộ khuếch đại công suất), cho đường lên (node là bộ lặp TDD nên cần công tắc DL/UL đồng bộ với cell và LNA; mô phỏng chỉ tính đường xuống), cho vỏ, nguồn, dây đồng trục từ cell đến tường và gắn ở độ cao 9,5 m. Ghi chú dự án cũng nói đoạn nguồn RF chưa được thiết kế. Baicells Stellar227 có bản có cổng SMA ngoài (một số model), nên về mặt kết nối thì có đường lấy tín hiệu, nhưng cần xác nhận model trước khi dựa vào. Giá small cell ở trên là giá Mỹ; tôi không tìm được giá ở Việt Nam, và băng n78 của model này chỉ đến 3,8 GHz trong khi thiết kế của nhóm nhắm 3,7–3,9 GHz.

**Hiệu quả trên mỗi đồng.** Với 1 node ở giữa, giảm khoảng 31 điểm % mất sóng trong vùng nền, tức khoảng 3,5 điểm/triệu theo giá chế tạo mẫu 8,97 triệu; 1 cell giảm khoảng 48 điểm với 92–151 triệu, tức 0,3–0,5 điểm/triệu. Node rẻ hơn trên mỗi điểm giảm mất sóng, nhưng thông lượng 5% xấu nhất chỉ bằng nền (4,06 Mbps) còn cell cải thiện thật (+1 Mbps). Do chênh lệch về cách tính giá ở trên, chỉ nên nói "cùng bậc đến 10 lần rẻ hơn", không nói con số chính xác.

## Điều kiện để AisleBeam có chỗ đứng (theo mô phỏng)

- Đội xe thưa (khoảng 10 AGV trên 3 cell) và xuyên kệ 6–12 dB, đang ngại hoặc không thể thêm cell: 1 node ở giữa cho mất sóng thấp hơn +1 cell.
- Không thêm được cell vì lý do ngoài sóng: không có nguồn/backhaul trên trần, nhà mạng không cho thêm cell (quy hoạch PCI, tần số), hoặc ngân sách. Mô phỏng không đo được yếu tố này.
- Lợi ích giữ kết nối (RLF, TCP) mô phỏng không đo; PoC mới đo cho phía AisleBeam (bật sẵn +9,3 dB giữ kết nối 20/20). Cell thứ 4 cũng sẽ giữ kết nối trong những ô đó, nhưng chưa có PoC cho nó.

Ngược lại, AisleBeam không thắng khi: đội xe đông (30 AGV), xuyên kệ cao (18 dB), hoặc khi khách sẵn sàng bố trí lại cell (4 cell cách đều đã xóa cả hai dải mất sóng).

## Hướng thương mại (đề xuất, Ben quyết)

Với kết quả này, câu "AisleBeam thay cho việc thêm cell" không đứng vững ở 30 AGV. Định vị đứng được hơn: giải pháp bổ trợ rẻ, lắp trên tường, không đụng cấu hình cell, cho kho có đội xe thưa hoặc không thể thêm cell, đi qua nhà mạng; còn thuật toán chọn beam theo vị trí là phần giá trị chính. Ba việc kiểm chứng tiếp theo đáng làm: (1) hỏi nhà mạng đối tác giá thật và thủ tục thêm một small cell trong nhà ở Việt Nam; (2) thử lại với 1 node (hiện thuyết minh dùng 3) và thiết kế đoạn nguồn RF để có giá node đầy đủ; (3) mô phỏng cell thêm với quy hoạch tần số/công suất thay vì tái dùng tần số 1.

## Giả định và giới hạn

- Mạng nền như mô phỏng cứu sóng: 3 cell omni 20 dBm trên trần (y = 19 m), tái dùng tần số 1, tải đầy, không ICIC; chỉ đường xuống. Cell thêm cùng công suất, cùng anten omni.
- Vị trí cell thứ 4: dò 36 ứng viên (12 tâm lối đi × y = 9,5/19/28,5) theo tiêu chí tĩnh ở 12 dB. Bảng chính dùng x = 15,85 và 42,85 trên đường y = 19 (cùng hàng với 3 cell cũ); vị trí tối ưu theo y (42,85; 28,5) nằm trong bảng dữ liệu nhưng ở 6 dB cho kết quả xấu (77% mất sóng, 822 s), nên không dùng làm số chính. Bố trí 4 cell và 6 cell dò ở 12 dB rồi dùng nguyên cho 6 và 18 dB.
- Node 1: chọn x = 29,35 sau khi thấy kết quả của cả ba vị trí (thuận lợi cho node). Cả ba đều có trong bảng.
- "Giây mất sóng/xe/giờ" tính trên mọi vị trí kể cả hành lang ngang (y < 5 và y > 33 m), nơi cứu sóng không hỗ trợ, nên không về 0 dù "mất sóng trong vùng nền" đã về 0%.
- Hai thước đo thông lượng: "chia 10 robot/cell" là thước của các mô phỏng trước (so được với 4,67 Mbps trong thuyết minh); "theo tải thật" chia băng cho số robot đang gắn vào cell tại từng thời điểm, công bằng hơn khi số cell khác nhau.
- Độ lệch giữa hai nửa số seed của p5 từ 0,01 đến 0,16 Mbps (cao nhất ở 4 cell tối ưu), nhỏ hơn mọi chênh lệch nêu ở trên, trừ nền so với 1 node ở giữa (4,67 so với 4,75).
- Kết quả nền và 3 node khớp lần chạy trước (96,3%; chính sách cuối 67,6%; chính sách bật trước p5 4,02).

## File
- code/: cand.py (dò tia 36 vị trí cell), static_layout.py (tìm vị trí tĩnh), cmp_run.py (chạy so sánh; `NAGV=10` đổi số xe), engine_cmp.py (engine cứu sóng có số cell và tập node tùy chọn), common.py. Cần repo `aislebeam-tracker` nhánh claude/project-thread-yiktk0 (tools/rescue-spec, system/sim-agv), chạy `prepare.py` trước.
- cmp_all.json (30 AGV, 6/12/18 dB), cmp_n10.json, cmp_n20.json, static_layout.json.

## Phụ lục: toàn bộ bảng

### Bảng chính: 30 AGV, xuyên kệ 12 dB
| Phương án | Mất sóng trong vùng nền (%) | Giây mất sóng /xe/giờ | p5 thông lượng, chia 10 robot/cell (Mbps) | p5 thông lượng, theo tải thật (Mbps) | % mẫu < 4 Mbps (theo tải) |
|---|---|---|---|---|---|
| Nền: 3 cell trần | 96.3 | 447 | 4.67 | 4.06 | 4.8 |
| 3 cell + 3 node (thuyết minh) | 71.4 | 434 | 4.02 | 3.45 | 6.3 |
| 3 cell + 1 node (giữa, x = 29,35) | 65.4 | 369 | 4.75 | 4.06 | 4.9 |
| 3 cell + 1 node (x = 11,35) | 86.5 | 466 | 4.07 | 3.46 | 6.4 |
| 3 cell + 1 node (x = 47,35) | 83.3 | 470 | 4.12 | 3.51 | 6.4 |
| 3 cell + 1 cell trần (x = 15,85, y = 19) | 49.2 | 353 | 5.03 | 5.08 | 2.7 |
| 3 cell + 1 cell trần (x = 42,85, y = 19) | 47.2 | 376 | 4.86 | 5.03 | 3.2 |
| 4 cell, đặt gần đều (6,85 / 20,35 / 38,35 / 51,85) | 0.0 | 258 | 5.59 | 5.58 | 2.3 |
| 4 cell, bố trí tối ưu (11,35 / 24,85 / 38,35 / 51,85) | 0.0 | 148 | 11.62 | 10.32 | 1.1 |
| 6 cell (3 + 3 thêm) | 0.5 | 262 | 5.57 | 8.45 | 0.9 |
| 4 cell (+1 ở 42,85) + 3 node | 33.4 | 375 | 4.45 | 4.40 | 4.4 |

### 30 AGV, xuyên kệ 6 dB
| Phương án | Mất sóng trong vùng nền (%) | Giây mất sóng /xe/giờ | p5 thông lượng, chia 10 robot/cell (Mbps) | p5 thông lượng, theo tải thật (Mbps) | % mẫu < 4 Mbps (theo tải) |
|---|---|---|---|---|---|
| Nền: 3 cell trần | 96.5 | 497 | 4.50 | 3.89 | 5.4 |
| 3 cell + 3 node (thuyết minh) | 77.9 | 473 | 4.38 | 3.69 | 6.0 |
| 3 cell + 1 node (giữa, x = 29,35) | 70.5 | 430 | 4.70 | 3.86 | 5.5 |
| 3 cell + 1 cell trần (x = 15,85, y = 19) | 55.1 | 513 | 4.62 | 4.63 | 3.4 |
| 4 cell, đặt gần đều (6,85 / 20,35 / 38,35 / 51,85) | 0.0 | 301 | 5.14 | 4.90 | 3.1 |
| 4 cell, bố trí tối ưu (11,35 / 24,85 / 38,35 / 51,85) | 0.2 | 189 | 6.96 | 6.61 | 1.3 |
| 6 cell (3 + 3 thêm) | 38.3 | 966 | 3.85 | 5.47 | 1.9 |

### 30 AGV, xuyên kệ 18 dB
| Phương án | Mất sóng trong vùng nền (%) | Giây mất sóng /xe/giờ | p5 thông lượng, chia 10 robot/cell (Mbps) | p5 thông lượng, theo tải thật (Mbps) | % mẫu < 4 Mbps (theo tải) |
|---|---|---|---|---|---|
| Nền: 3 cell trần | 94.9 | 391 | 4.38 | 3.96 | 5.1 |
| 3 cell + 3 node (thuyết minh) | 75.9 | 457 | 3.42 | 2.92 | 7.5 |
| 3 cell + 1 node (giữa, x = 29,35) | 78.5 | 389 | 4.16 | 3.62 | 6.0 |
| 3 cell + 1 cell trần (x = 15,85, y = 19) | 52.8 | 327 | 4.87 | 5.14 | 2.9 |
| 4 cell, đặt gần đều (6,85 / 20,35 / 38,35 / 51,85) | 0.0 | 229 | 5.60 | 5.87 | 2.6 |
| 4 cell, bố trí tối ưu (11,35 / 24,85 / 38,35 / 51,85) | 0.0 | 149 | 11.61 | 10.49 | 1.1 |
| 6 cell (3 + 3 thêm) | 0.0 | 230 | 6.11 | 9.15 | 0.6 |

### 10 AGV, xuyên kệ 6 dB
| Phương án | Mất sóng trong vùng nền (%) | Giây mất sóng /xe/giờ | p5 thông lượng, chia 10 robot/cell (Mbps) | p5 thông lượng, theo tải thật (Mbps) | % mẫu < 4 Mbps (theo tải) |
|---|---|---|---|---|---|
| Nền: 3 cell trần | 93.7 | 480 | 4.55 | 10.62 | 0.0 |
| 3 cell + 3 node (thuyết minh) | 50.8 | 379 | 4.91 | 11.49 | 0.9 |
| 3 cell + 1 node (giữa, x = 29,35) | 46.2 | 364 | 5.08 | 11.35 | 0.4 |
| 3 cell + 1 cell trần (x = 15,85, y = 19) | 53.4 | 455 | 4.79 | 12.87 | 0.0 |
| 4 cell, đặt gần đều (6,85 / 20,35 / 38,35 / 51,85) | 0.0 | 286 | 5.27 | 13.71 | 0.0 |
| 4 cell, bố trí tối ưu (11,35 / 24,85 / 38,35 / 51,85) | 0.2 | 168 | 7.30 | 17.60 | 0.0 |

### 10 AGV, xuyên kệ 12 dB
| Phương án | Mất sóng trong vùng nền (%) | Giây mất sóng /xe/giờ | p5 thông lượng, chia 10 robot/cell (Mbps) | p5 thông lượng, theo tải thật (Mbps) | % mẫu < 4 Mbps (theo tải) |
|---|---|---|---|---|---|
| Nền: 3 cell trần | 93.5 | 429 | 4.74 | 11.15 | 0.0 |
| 3 cell + 3 node (thuyết minh) | 49.7 | 337 | 4.86 | 11.44 | 1.6 |
| 3 cell + 1 node (giữa, x = 29,35) | 42.4 | 299 | 5.35 | 12.35 | 1.0 |
| 3 cell + 1 cell trần (x = 15,85, y = 19) | 48.8 | 326 | 5.20 | 14.38 | 0.0 |
| 4 cell, đặt gần đều (6,85 / 20,35 / 38,35 / 51,85) | 0.0 | 250 | 5.68 | 16.06 | 0.0 |
| 4 cell, bố trí tối ưu (11,35 / 24,85 / 38,35 / 51,85) | 0.0 | 136 | 11.61 | 27.34 | 0.0 |

### 10 AGV, xuyên kệ 18 dB
| Phương án | Mất sóng trong vùng nền (%) | Giây mất sóng /xe/giờ | p5 thông lượng, chia 10 robot/cell (Mbps) | p5 thông lượng, theo tải thật (Mbps) | % mẫu < 4 Mbps (theo tải) |
|---|---|---|---|---|---|
| Nền: 3 cell trần | 92.3 | 375 | 4.45 | 11.13 | 0.1 |
| 3 cell + 3 node (thuyết minh) | 58.7 | 377 | 4.06 | 9.77 | 2.3 |
| 3 cell + 1 node (giữa, x = 29,35) | 53.2 | 330 | 4.57 | 10.92 | 1.4 |
| 3 cell + 1 cell trần (x = 15,85, y = 19) | 52.5 | 302 | 5.06 | 15.02 | 0.0 |
| 4 cell, đặt gần đều (6,85 / 20,35 / 38,35 / 51,85) | 0.0 | 221 | 5.80 | 17.38 | 0.0 |
| 4 cell, bố trí tối ưu (11,35 / 24,85 / 38,35 / 51,85) | 0.0 | 137 | 11.55 | 28.06 | 0.0 |

### 20 AGV, xuyên kệ 6 dB
| Phương án | Mất sóng trong vùng nền (%) | Giây mất sóng /xe/giờ | p5 thông lượng, chia 10 robot/cell (Mbps) | p5 thông lượng, theo tải thật (Mbps) | % mẫu < 4 Mbps (theo tải) |
|---|---|---|---|---|---|
| Nền: 3 cell trần | 96.5 | 497 | 4.50 | 5.67 | 1.4 |
| 3 cell + 3 node (thuyết minh) | 68.7 | 448 | 4.45 | 5.50 | 2.6 |
| 3 cell + 1 node (giữa, x = 29,35) | 60.9 | 411 | 4.78 | 5.70 | 1.9 |
| 3 cell + 1 cell trần (x = 15,85, y = 19) | 55.0 | 500 | 4.66 | 6.76 | 0.8 |
| 4 cell, đặt gần đều (6,85 / 20,35 / 38,35 / 51,85) | 0.0 | 300 | 5.16 | 7.19 | 0.7 |
| 4 cell, bố trí tối ưu (11,35 / 24,85 / 38,35 / 51,85) | 0.2 | 190 | 6.93 | 9.42 | 0.3 |

### 20 AGV, xuyên kệ 12 dB
| Phương án | Mất sóng trong vùng nền (%) | Giây mất sóng /xe/giờ | p5 thông lượng, chia 10 robot/cell (Mbps) | p5 thông lượng, theo tải thật (Mbps) | % mẫu < 4 Mbps (theo tải) |
|---|---|---|---|---|---|
| Nền: 3 cell trần | 96.3 | 446 | 4.67 | 5.92 | 1.3 |
| 3 cell + 3 node (thuyết minh) | 64.5 | 409 | 4.18 | 5.24 | 3.5 |
| 3 cell + 1 node (giữa, x = 29,35) | 55.5 | 345 | 4.91 | 6.07 | 2.2 |
| 3 cell + 1 cell trần (x = 15,85, y = 19) | 49.4 | 343 | 5.08 | 7.47 | 0.6 |
| 4 cell, đặt gần đều (6,85 / 20,35 / 38,35 / 51,85) | 0.0 | 257 | 5.61 | 8.23 | 0.5 |
| 4 cell, bố trí tối ưu (11,35 / 24,85 / 38,35 / 51,85) | 0.0 | 149 | 11.28 | 14.60 | 0.2 |

### 20 AGV, xuyên kệ 18 dB
| Phương án | Mất sóng trong vùng nền (%) | Giây mất sóng /xe/giờ | p5 thông lượng, chia 10 robot/cell (Mbps) | p5 thông lượng, theo tải thật (Mbps) | % mẫu < 4 Mbps (theo tải) |
|---|---|---|---|---|---|
| Nền: 3 cell trần | 95.0 | 389 | 4.38 | 5.81 | 1.7 |
| 3 cell + 3 node (thuyết minh) | 69.8 | 440 | 3.49 | 4.35 | 4.5 |
| 3 cell + 1 node (giữa, x = 29,35) | 69.7 | 375 | 4.21 | 5.28 | 3.1 |
| 3 cell + 1 cell trần (x = 15,85, y = 19) | 52.8 | 317 | 4.93 | 7.65 | 0.8 |
| 4 cell, đặt gần đều (6,85 / 20,35 / 38,35 / 51,85) | 0.0 | 228 | 5.62 | 8.76 | 0.7 |
| 4 cell, bố trí tối ưu (11,35 / 24,85 / 38,35 / 51,85) | 0.0 | 150 | 11.27 | 14.86 | 0.2 |
