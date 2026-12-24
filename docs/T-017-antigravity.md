# T-017 · Hướng dẫn cho Antigravity (Phúc Khang): app 3D dùng pattern thật + chế độ cứu sóng

**Hạn: 25/12/2026.** Đọc hết file này rồi làm theo thứ tự, không cần hỏi lại Ben. Chỗ nào Ben chưa chốt thì file này đã ghi "giả định" và cách làm, cứ làm theo.

> **PATTERN CHỐT 23/12 (mô phỏng, chưa đo): mảng FR4 g2 + Butler FR4 v9-g07 (vòng 8).** Ben đã chốt cặp này, thay bản tạm `g2-butler-v9g07` (Butler v4e) đã giao lúc đầu. Nếu bạn đã chép bản tạm vào app thì xoá và chép bản chốt; cấu trúc file, tên cột, số beam và thứ tự beam không đổi. Mọi số Butler là mô phỏng HFSS, chưa quét dung sai FR4; trong app và báo cáo ghi "mô phỏng, pattern g2 + Butler v9-g07".

> **CẬP NHẬT 24/12 (Khang hết token, Claude làm tiếp):** phần việc của file này đã được làm xong trên bản sao app, chưa đẩy vào repo của Khang vì không có quyền ghi. Bản vá nằm ở [`system/app-3d/t017-patch/`](https://github.com/BenBen-tech2006/aislebeam-tracker/tree/main/system/app-3d/t017-patch) (đọc `README.md` ở đó): pattern chốt + **chính sách mặc định mới "bật beam trước ~4 s, chỉ khi có lợi và robot ở trong vùng ≥ 10 s"** (`preempt`, chốt 24/12) + engine khớp Python + `scripts/engine_harness.mjs` + `docs/T-017-ket-qua.md`. **Nếu bạn (Antigravity) đọc file này: kiểm xem repo app đã có commit `T-017: chính sách bật trước 4 s` chưa. Có rồi thì chỉ cần kiểm `npm run build`, deploy, quay clip, tick task; chưa có thì áp bản vá (`git am`) thay vì viết lại.**

## 0. Hai repo, đừng nhầm

| Repo | Việc | Quyền |
|---|---|---|
| **App**: https://github.com/tk5309078-lgtm/aislebeam-3d-sim (web https://tk5309078-lgtm.github.io/aislebeam-3d-sim/) | SỬA code ở đây. Web Pages và bản Electron `.exe` build từ cùng `src/` nên sửa một lần, deploy và build cả hai. | của Khang |
| **Tracker**: https://github.com/BenBen-tech2006/aislebeam-tracker (clone sẵn ở `~/Documents/aislebeam-tracker`) | CHỈ ĐỌC dữ liệu, trừ tick task và ghi log theo `AGENTS.md`. | Khang đã có |

Trước khi làm: `git pull` ở cả hai repo. Mốc code app đã đọc là commit `1c7c001` (10/12); nếu bạn đã sửa thêm (T-015 vòng 2: dội nhiều lần trong lối, `npm run verify`) thì số dòng dưới đây lệch chút, dùng tên hàm để tìm. Làm trên nhánh `feat/t017-pattern-that`, mỗi bước một commit, `npm run build` phải pass; xong merge vào `main` để Pages tự deploy.

## 1. File đầu vào (tất cả trong repo tracker nhánh `main`)

Thư mục gốc: https://github.com/BenBen-tech2006/aislebeam-tracker/tree/main

| Cần | Đường dẫn trong tracker | Ghi chú |
|---|---|---|
| Pattern 7 beam SAU Butler (dùng chính) | [`system/app-3d/pattern-g2-butler-v9g07/sau-IL/`](https://github.com/BenBen-tech2006/aislebeam-tracker/tree/main/system/app-3d/pattern-g2-butler-v9g07/sau-IL) `beam_0..6_g2-butler-v9g07.csv` | cắt azimuth −90…90° bước **1°**, cột `angle_deg, gain_dbi`, f0 = 3,8 GHz, 1 W vào cổng Butler, đã gồm C1 + Butler v9-g07 + 16 SMA (ghép S-parameter thật, chưa gồm hao ngoài Butler 2,7 dB) |
| Pattern TRƯỚC Butler (để đối chiếu) | [`system/app-3d/pattern-g2-butler-v9g07/truoc-IL/`](https://github.com/BenBen-tech2006/aislebeam-tracker/tree/main/system/app-3d/pattern-g2-butler-v9g07/truoc-IL) | cùng tên file |
| Danh mục beam | [`system/app-3d/pattern-g2-butler-v9g07/manifest.json`](https://github.com/BenBen-tech2006/aislebeam-tracker/blob/main/system/app-3d/pattern-g2-butler-v9g07/manifest.json) | đỉnh từng beam, gain, hao IL, cổng Butler |
| Bảng tra (x, y) → (nút, beam) và hình học kho | [`data/rescue/rescue.json`](https://github.com/BenBen-tech2006/aislebeam-tracker/blob/main/data/rescue/rescue.json) | `grid.node` 0..2, `grid.beam` 0..6, null = trong kệ; `geometry` có kệ, 3 nút, 3 cell |
| Mô hình cứu sóng (8 dòng) + giả định | [`system/app-3d/rescue-ref/README-mo-phong-cuu-song.md`](https://github.com/BenBen-tech2006/aislebeam-tracker/blob/main/system/app-3d/rescue-ref/README-mo-phong-cuu-song.md) | đọc kỹ mục "Mô hình trong 8 dòng" |
| Engine Python tham chiếu (KHÔNG sửa) | [`tools/rescue-spec/sim_core/engine.py`](https://github.com/BenBen-tech2006/aislebeam-tracker/blob/main/tools/rescue-spec/sim_core/engine.py), [`dyn_mcu_policy.py`](https://github.com/BenBen-tech2006/aislebeam-tracker/blob/main/tools/rescue-spec/dyn_mcu_policy.py) | ngưỡng `DEF`, chính sách `FINAL` |
| MCU C đã viết ở T-016 | [`system/rf/mcu-rescue/`](https://github.com/BenBen-tech2006/aislebeam-tracker/tree/main/system/rf/mcu-rescue) (`rescue_core.c`, `README.md`) | cùng logic, port sang TS |
| Số Python để đối chiếu | [`system/app-3d/rescue-ref/ket-qua-python-g2-butler-v9g07.json`](https://github.com/BenBen-tech2006/aislebeam-tracker/blob/main/system/app-3d/rescue-ref/ket-qua-python-g2-butler-v9g07.json) | xem bảng ở mục 5 |
| Ảnh pattern HFSS để so búp | [`data/antenna/real/mang-20261221-a9-c1-2x8-7beam/01-pattern-7beam.png`](https://github.com/BenBen-tech2006/aislebeam-tracker/blob/main/data/antenna/real/mang-20261221-a9-c1-2x8-7beam/01-pattern-7beam.png) | |
| Kênh/suy hao gốc | [`ref/sim/rt.py`](https://github.com/BenBen-tech2006/aislebeam-tracker/blob/main/ref/sim/rt.py), [`ana.py`](https://github.com/BenBen-tech2006/aislebeam-tracker/blob/main/ref/sim/ana.py) | thông số kênh không đổi |

**Chép vào repo app** (để cả web lẫn exe chạy không cần chọn file): từ thư mục `aislebeam-tracker` chạy
`robocopy system\app-3d\pattern-g2-butler-v9g07 <đường-dẫn-repo-app>\public\patterns\g2-butler-v9g07 /E` (Windows) và chép thêm `data\rescue\rescue.json` vào `public\data\rescue.json`. App nạp bằng `fetch(import.meta.env.BASE_URL + 'patterns/g2-butler-v9g07/sau-IL/beam_0_g2-butler-v9g07.csv')`.

## 2. Việc 1: pattern thật, 7 beam (bắt buộc, làm trước)

Code hiện tại cứng 8 beam và bước 5°. Sửa:

1. `src/rf/pattern.ts`
   - `parseSingleHfssCsvEntry`: bỏ `azStepDeg = 5` cứng; giữ bước 1° (181 mẫu, −90…90). Giữ tương thích file 5° cũ nếu muốn. Dòng bắt đầu bằng `#` đã bị bỏ qua, đúng với CSV mới.
   - `gainAisleBeam`: nhánh `customPattern` với nhiều file phải ánh xạ **1–1**: `beamGainsDb[beamIdx]`. Bỏ công thức `mappedIdx = floor(beamIdx*nFiles/8)` (sai với 7 file: beam 0 và 1 dùng chung file).
   - `BUTLER_SIN`, `BUTLER_ANGLES_DEG` (8 beam) → thêm bộ 7 beam của nhóm. Lý thuyết 7 beam B: β = 0, ±45, ±90, ±135° → `sinθ = (β/360)·λ/dx` ra ±15,3 / ±31,8 / ±52,1°. Pattern HFSS có đỉnh thật −49, −31, −15, 0, +15, +31, +48° (xem `manifest.json`).
2. Thay mọi số `8` là số beam: `src/rf/simWorker.ts` (vòng `for (let b = 0; b < 8; ...)` quanh dòng 344, `nodeBeamCounts` và `Float32Array(... 8 ...)` quanh 520–526, `nB` quanh 797, `tmpPow = new Float64Array(8)`), `src/scene/antennaVisuals.ts` (quanh 68, 248, 376–377, 393), `src/scene/agvSystem.ts` (≈636), `src/main.ts` (≈549, 711, 718, 732). Dùng một hằng `N_BEAMS = 7` thay vì rải số.
3. Thêm chế độ anten "AisleBeam thật (g2-butler-v9g07)": nút nạp sẵn 7 file từ `public/patterns/…`, không bắt chọn file; vẫn giữ nút chọn file tay. Có công tắc "sau Butler / trước Butler".
4. **Hao ngoài Butler 2,7 dB** (cáp, chia 1→2, SP8T): nhập vào `circuitLossDb` khi dùng pattern sau-IL (pattern đã gồm C1 + Butler + SMA, KHÔNG gồm 2,7 dB này). Ghi rõ trên giao diện "pattern tạm, đã gồm IL Butler, thêm 2,7 dB ngoài Butler".
5. Elevation: giữ công thức giả `gElAtt` ở vòng này (HPBW đứng thật 35–38°, đủ gần), ghi chú "elevation chưa phải pattern thật".
6. **Kiểm đạt:** (a) vẽ 7 búp 3D, đối chiếu `01-pattern-7beam.png`: beam 0 chỉ về phía ph âm ≈ −49°, beam 6 ≈ +48°; nếu hai bên bị đảo thì chiều góc của app ngược với HFSS, đổi dấu ở bước nạp. (b) đỉnh gain mỗi beam trong app (sau IL) khớp cột `peak_dbi` ở `manifest.json` (sau-IL: 10,86 / 13,14 / 13,47 / 13,47 / 13,34 / 13,08 / 10,73 dBi) ±0,1 dBi. (c) `npm run build` sạch.

## 3. Việc 2: chế độ cứu sóng (bắt buộc)

**Kịch bản "Kho cứu sóng"** (preset mới của nhà kho 60×40×10 m, xuyên kệ chỉnh được 6/12/18 dB, mặc định 12):
- Mạng nền: 3 cell trần omni (loại "Cell trần" có sẵn) tại x = 11,35 / 29,35 / 47,35 m, y = 19 m, z = 9,5 m, 20 dBm.
- 3 nút AisleBeam (`geometry.nodes` trong `rescue.json`): x = 11,35 / 29,35 / 47,35, y = 0,3 (tường), z = 9,5, hướng +y, chúc 25° (giả định, Python chưa ghi rõ góc chúc). **Mặc định KHÔNG phát beam.** Nút j chuyển tiếp cho cell j.
- 30 AGV chạy trong dãy theo quỹ đạo có sẵn của app, robot dùng anten omni, UE cao 0,5 m, 1,5 m/s.

**Tín hiệu từ tracker là GIẢ ĐỊNH (Ben chốt: không làm tracker).** Trong app:
- Mất sóng: SINR nền (chỉ 3 cell trần) tại vị trí robot < 3 dB. Hết mất sóng ≥ 5 dB. Cứu được ≥ 6 dB.
- Cảnh báo "xe mất tín hiệu (x, y)" sinh ra sau trễ 1,0 s kể từ lúc bắt đầu mất sóng; (x, y) là vị trí robot cách đó 0–1 s (ngẫu nhiên đều). Làm thành hai ô chỉnh trễ và tuổi vị trí để Ben thử. Không viết server tracker, không đọc Firebase cho phần này.

**MCU** (port từ `rescue_core.c` và README ở T-016, hằng số theo mục "Ngưỡng cấu hình" của [`system/rf/mcu-rescue/README.md`](https://github.com/BenBen-tech2006/aislebeam-tracker/blob/main/system/rf/mcu-rescue/README.md)):
1. Nhận cảnh báo; bỏ qua nếu robot sắp ra vùng mất sóng trong < 3 s hoặc vị trí quá cũ.
2. Tra `grid.node` / `grid.beam` tại (x, y) → (nút, beam) tốt nhất còn rảnh.
3. Hàng đợi: mỗi nút K = 2 beam đồng thời (dual-pol), ≤ 4 robot dùng chung 1 beam, hết chỗ → nút/beam dự phòng → FIFO.
4. Bật beam; sau khi bật, SINR robot = (công suất cell j + công suất beam) / (nhiễu cell khác + nhiễu beam của robot khác + nhiễu nền). Nếu < 3 dB thì thử beam hạng 2.
5. Nhả khi robot ra khỏi vùng (SINR nền ≥ 6 dB giữ liên tục 1 s) hoặc sau 60 s. Lái lại beam 1 Hz theo vị trí mới.
6. Mất tracker > 5 s: nhả hết (giả lập bằng công tắc "mất tracker").

**Hiển thị:** màu robot theo trạng thái (bình thường / mất sóng / chờ hàng đợi / được cứu), tia tới nút và beam đang bật, danh sách hàng đợi từng nút, đồng hồ trễ. Bản đồ nhiệt nền và bản đồ sau cứu (đủ để quay clip).

**Mức 3 (chính sách MẶC ĐỊNH chốt 24/12, `preempt`):** như mức 2 nhưng tracker báo vị trí liên tục (giả định), MCU đi thẳng theo hướng 2 mẫu gần nhất (vị trí cũ 0,5 s, trễ bật beam 0,5 s), nếu dự đoán robot vào vùng SINR nền < 3 dB trong ≤ 4 s và ở trong vùng ≥ 10 s thì đặt sẵn khe beam; beam chỉ phát khi SINR nền < 6 dB; vẫn chỉ đặt khi lợi ròng > 0. Cài đặt tham chiếu: `rescueEngine.ts` trong bản vá (hàm `forecast`, `mcuPick`, `reviewBeams`) và `rev-wic/sim/rescue/code/engine_preempt.py` (khóa Python `pn_L4_dw10`).

**Mức 2 (làm nếu còn thời gian, sau khi mục 4–6 xong):** chính sách `FINAL` của Python để giữ thông lượng 5% xấu nhất ≥ 4 Mbps: chờ 5 s mới bật, chỉ bật khi lợi ròng > 0 (số robot được cứu nhiều hơn số robot khác bị nhiễu tụt dưới 4 + 1 Mbps), giảm công suất beam vừa đủ tới SINR 2 dB. Tham số đúng như dict `FINAL` trong `tools/rescue-spec/dyn_mcu_policy.py`.

## 4. Việc 3: đối chiếu Python và lập bảng (bắt buộc)

Chạy 30 AGV ≥ 8 lần (seed khác nhau, 1 giờ mô phỏng hoặc quy đổi tương đương), xuyên kệ 6/12/18 dB, rồi điền bảng vào `docs/T-017-ket-qua.md` ở **repo app** (và chép sang tracker khi báo Ben):

| Cột | Ý nghĩa |
|---|---|
| mất sóng trong dãy kệ (%) | % thời gian SINR < 3 dB của robot nằm trong vùng mà SINR nền < 3 dB, SAU cứu |
| thông lượng 5% xấu nhất cả đội xe (Mbps) | từ `0,6·log2(1+SINR)`, trần 5,5 b/s/Hz, 100 MHz, ×0,75, chia 10 robot/cell |
| % robot < 4 Mbps | |

Hai hàng: (a) pattern lý thuyết 7 beam B, (b) pattern thật g2-butler-v9g07 sau-IL + 2,7 dB. Thêm hàng (c) trước-IL nếu kịp.

## 5. Số Python để đối chiếu (pattern chốt g2 + Butler v9-g07, xuyên kệ 6 / 12 / 18 dB; đường bao ±40° sau IL = 8,4 dBi ở mép băng, hao ngoài Butler 2,7 dB; 12 seed × 30 AGV)

| Chính sách | mất sóng trong dãy (%) | thông lượng 5% xấu nhất (Mbps) | % robot < 4 Mbps |
|---|---|---|---|
| Mức 1 (`base`, như T-016) | 51,1 / 39,5 / 46,7 | 3,32 / 1,80 / 0,64 | 6,5 / 8,8 / 14,1 |
| Mức 2 (`final`) | 77,6 / 68,3 / 72,1 | 4,46 / 4,46 / 3,85 | 3,7 / 4,0 / 5,4 |
| Mức 3 (`preempt`, mặc định 24/12) | 77,9 / 71,4 / 75,9 | 4,38 / 4,02 / 3,43 | 3,9 / 5,0 / 6,3 |

Chú ý: ở bảng này "mất sóng" là % thời gian vẫn còn SINR < 3 dB sau cứu, nên mức 2 cao hơn mức 1 vì chờ 5 s và chỉ bật khi có lợi; thông lượng 5% xấu nhất mới là chỉ số mức 2 tối ưu. Mức 1 có thông lượng 5% thấp hơn mức 2 vì beam bật vô điều kiện mà không xét nhiễu lên robot khác. Nguồn: `system/app-3d/rescue-ref/ket-qua-python-g2-butler-v9g07.json` (chạy `tools/rescue-spec/dyn_g2.py` với `result.json` của bản chốt). Dùng số này, không dùng số cũ của bản tạm.

**Nghiệm thu:** app và Python lệch ≤ 5 điểm % ở cột mất sóng và ≤ 0,7 Mbps ở cột thông lượng 5%. Lệch hơn thì KHÔNG chỉnh tham số cho khớp: ghi nguyên nhân (ví dụ app dội nhiều lần khác rt.py, fading khác) vào `docs/T-017-ket-qua.md`. Không tự đặt số kênh khác `ref/sim`.

## 6. Việc 4: deploy và quay clip

1. `npm run build` pass, merge `main`, kiểm Pages https://tk5309078-lgtm.github.io/aislebeam-3d-sim/ có kịch bản "Kho cứu sóng" và nút pattern thật.
2. `npm run build:exe` → `dist-electron/`; tạo GitHub Release `t017` ở repo app và đính kèm file exe portable (nếu không đính được thì báo Ben lấy ở máy bạn).
3. Quay 30–60 s: xe mất sóng, cảnh báo, beam bật, xe ra vùng, nhả; tiếp một cảnh 5 xe cùng mất sóng cho thấy hàng đợi. Gửi Ben.

## 7. Báo cáo (trong tracker, theo `AGENTS.md`)

Tick từng bước của T-017 trên web, ghi log, `git pull --rebase`, `python scripts/validate.py`, commit, push. Khi xong chuyển task sang Review, ghi link Pages, link Release, đường dẫn `docs/T-017-ket-qua.md`.

## 8. Khi vướng

- Không có pattern thật (file thiếu): chưa merge PR tracker, hoặc chưa `git pull`. Hỏi Ben.
- CSV nạp báo lỗi "không đủ dòng số": kiểm có chọn nhầm `manifest.json`; chỉ chọn `beam_*.csv`.
- Cổng Butler: đo thật 19/12 (`manifest.json`) cho `beam 0 = B2` (−48°) và `beam 1 = B6` (−31°). T-016 (`system/rf/mcu-rescue`), web và video cứu sóng đã sửa theo đó (22/12). App không dùng cổng Butler nên không ảnh hưởng; cần hiển thị thì dùng `manifest.json`.
