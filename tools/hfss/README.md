# tools/hfss: đưa kết quả anten HFSS lên mục "Anten thiết kế thực tế"

Web: tab **Anten → Anten thiết kế thực tế** (`#antenna?real`). Web đọc `data/antenna/real/index.json` và từng
`data/antenna/real/<id>/result.json`, chấm theo `data/antenna/real/spec.json`, ra % đạt và kết luận
**Khả thi / Cần chỉnh / Chưa đạt / Chưa đủ dữ liệu** cho đơn phần tử và mảng 2×8.

| File | Việc |
|------|------|
| `upload_aedt.py` | Lệnh chính: .aedt → xuất → tính metric → chấm → ghi `data/antenna/real/` → git push |
| `aedt_export.py` | Chạy bên trong AEDT (IronPython 2.7 của AEDT 2018 trở lên, hoặc qua PyAEDT): xuất Touchstone + far field |
| `ab_antenna.py` | Đọc Touchstone/CSV, tính metric, chấm điểm (giống hệt `assets/antenna-real.js`) |
| `make_sample.py` | Sinh **dữ liệu mẫu giả** đúng định dạng HFSS để thử đường ống |
| `test_ab_antenna.py` | Kiểm thử, có so kết quả chấm Python với web (cần node) |

Chỉ cần Python 3.8+ (thư viện chuẩn, không cần numpy/matplotlib). Không cần PyAEDT: máy lab chạy AEDT 2018.2
(AnsysEM19.2) nên mặc định dùng API scripting gốc qua `ansysedt.exe -ng -RunScriptAndExit`.

## Cách chạy

Đóng project trong HFSS trước (file `.lock` làm batch không mở được), rồi trong thư mục repo:

```bat
:: Đơn phần tử (patch dual-pol, 1–2 cổng)
py tools\hfss\upload_aedt.py --aedt "D:\HFSS\Patch_v2.aedt" --design Single_Element --kind element --title "Patch v2 khe 6 mm" --dry-run
:: xem bảng chấm, ổn thì đẩy lên (không mở HFSS lần nữa):
py tools\hfss\upload_aedt.py --from-dir "D:\HFSS\ab_export_single-element" --kind element --title "Patch v2 khe 6 mm" --image "D:\HFSS\efield.png=Trường E tại 3.8 GHz"

:: Mảng 2×8 (16 cổng: 1–8 hàng 1, 9–16 hàng 2; khác thì dùng --columns)
py tools\hfss\upload_aedt.py --aedt "D:\HFSS\Array.aedt" --design Array_2x8 --kind array --title "Mảng 2×8 taper B"
```

Tuỳ chọn hay dùng: `--setup "Setup1 : Sweep"`, `--solve` (giải lại trước), `--ports 1,2`, `--columns 1+9,2+10,3+11,4+12,5+13,6+14,7+15,8+16`,
`--pol slant45`, `--scan-phi 0 --elev-phi 90`, `--ansysedt "C:\Program Files\AnsysEM\AnsysEM19.2\Win64\ansysedt.exe"`,
`--gui`, `--emit-runner` (ghi script để chạy tay trong HFSS → Tools → Run Script), `--upload api` (biến môi trường `GITHUB_TOKEN`), `--engine pyaedt` (AEDT ≥ 2022 R2).

Thử không cần HFSS: `py tools\hfss\upload_aedt.py --sample array --dry-run`.

## Script xuất gì từ HFSS

1. Touchstone toàn bộ cổng (`Solutions.ExportNetworkData`) từ sweep đầu tiên (hoặc `--setup`).
2. Infinite sphere `AB_Sphere` (θ −180…180° bước 1°, φ = 0° và 90°) và report far field
   `dB(RealizedGainTotal)`, `dB(GainTotal)`, `re/im(rEL3X)`, `re/im(rEL3Y)` tại f₀ = 3.8 GHz.
   Far field lấy từ `LastAdaptive` (tần số giải nên là 3.8 GHz), không được thì từ sweep (cần bật Save Fields).
3. Đơn phần tử: thêm report `RadiationEfficiency` theo tần số.
4. Mảng: với từng beam Butler (β = ±22.5°, ±67.5°, ±112.5°, ±157.5°), `EditSources` đặt công suất `taper²` W và pha `c·β`
   cho mọi cổng của cột c, rồi xuất far field → `ab_ff_beam0..7.csv` (beam 0 = −67°, beam 7 = +67°).
5. `manifest.json`: phiên bản AEDT, design, solution, tên cổng, ghép cổng → cột, nhật ký từng bước.

Không lưu project; sphere/report `AB_*` chỉ có trong phiên batch. Nếu xuất tự động lỗi (khác phiên bản API), xuất tay
các file trên vào một thư mục (tên `beam1.csv … beam8.csv` theo góc tăng dần cho mảng) rồi chạy `--from-dir`.

## Metric và cách tính

| Khoá (`metrics`) | Loại | Cách tính |
|---|---|---|
| `s11_max_db` | phần tử | max dB(S_ii) của mọi cổng, trong 3.6–4.0 GHz |
| `s21_max_db` | phần tử | max dB(S21) trong băng (cách ly 2 port ±45°) |
| `bw10_ghz`, `bw10_pct`, `band_coverage_pct`, `f_res_ghz` | phần tử | băng −10 dB liền quanh f₀; % băng 3.6–4.0 đạt −10 dB |
| `gain_dbi`, `gain_peak_dbi` | phần tử | realized gain tại θ = 0 / đỉnh, cut φ = 0 |
| `hpbw_scan_deg`, `hpbw_elev_deg` | phần tử | HPBW nội suy tuyến tính, cut φ = 0 / 90° |
| `xpd_db` (+ `pol_used`) | phần tử | co/cross ở θ = 0 từ rE Ludwig-3; `auto` chọn phân cực mạnh nhất (x, y, ±45°) |
| `efficiency_pct`, `fbr_db` | phần tử | RadiationEfficiency tại f₀; gain 0° − gain 180° |
| `active_s11_max_db` | mảng | Γ_p = Σ_q S_pq a_q / a_p với a = taper·e^{jcβ}, xấu nhất mọi cổng, 8 beam, trong băng |
| `gain_inner_dbi`, `gain_41_dbi` | mảng | gain đỉnh beam ±7.6° / ±41.1° = realized gain − tổn hao taper 10·log10(N/Σw²) = 0.86 dB |
| `hpbw_inner_deg` | mảng | [min, max] HPBW ngang của 6 beam trong |
| `sll_inner_max_db` | mảng | búp phụ lớn nhất ngoài 2 điểm null đầu, so với đỉnh, xấu nhất 6 beam trong |
| `crossover_min_db` | mảng | mức giao 2 beam trong kề nhau so với đỉnh cao hơn |
| `pointing_err_max_deg` | mảng | lệch đỉnh (nội suy parabol) so với hướng thiết kế, 6 beam trong |
| `hpbw_el_deg` | mảng | HPBW cut φ = 90° của 2 beam gần pháp tuyến |
| `dx_lambda_fhigh`, `coupling_max_db`, `taper_loss_db` | mảng | hình học; ghép cặp lớn nhất giữa 2 cổng; tổn hao taper đã trừ |

## Schema `result.json` (`aislebeam-antenna-result/1`)

```jsonc
{
  "schema": "aislebeam-antenna-result/1",
  "id": "dpt-20261212-patch-v2",           // thư mục data/antenna/real/<id>/
  "kind": "element",                       // element | array
  "title": "Patch v2 khe 6 mm", "member": "tv2", "date": "2026-12-12",
  "sample": false,                         // true = dữ liệu mẫu giả, web gắn nhãn MẪU GIẢ
  "source": { "tool": "2018.2.0", "aedt": "Patch_v2.aedt", "design": "Single_Element", "solution": "Setup1 : Sweep", "script": "upload_aedt.py 1.0" },
  "band": { "f_low_ghz": 3.6, "f_high_ghz": 4.0, "f0_ghz": 3.8 },
  "metrics": { "s11_max_db": -11.2, "hpbw_inner_deg": [13.8, 16.4], "xpd_db": null },  // số, [số, số] hoặc null
  "curves": {                              // để web vẽ; tuỳ chọn
    "sparam": { "f_ghz": [], "S11": [], "S22": [], "S21": [] },
    "pattern": { "scan": { "theta_deg": [], "gain_db": [] }, "elev": { } },
    "active_s11": { "f_ghz": [], "beams": [[], ...] },
    "beams_scan": [ { "idx": 0, "theta_deg": [], "gain_db": [] } ]
  },
  "beams": [ { "idx": 0, "beta_deg": 157.5, "design_deg": -67.0, "peak_deg": -57.8, "gain_dbi": 9.9, "hpbw_az_deg": 20.7,
               "sll_db": -10.0, "active_s11_max_db": -5.9, "pointing_err_deg": 9.2, "hpbw_el_deg": 47.2 } ],
  "files": [ { "path": "data/antenna/real/<id>/01-efield.png", "kind": "image", "caption": "Trường E" } ],
  "notes": "…",
  "score": { "total_pct": 92.5, "verdict": "kha_thi", "...": "bản chấm lúc upload; web luôn chấm lại theo spec.json hiện tại" }
}
```

## `geometry` (tuỳ chọn): kích thước để web dựng mô hình 3D

Mục "Mô hình 3D" trong Anten thiết kế thực tế đọc `geometry` trong `result.json`, theo một trong hai dạng:

1. **Đường dẫn tới `geometry.json`** (khuyên dùng): hình học chính xác xuất thẳng từ file `.aedt` bằng
   `py tools\hfss\aedt_geometry.py --aedt work.aedt --out data/antenna/real/<id>/geometry.json`
   (schema `aislebeam-antenna-geometry/1`), rồi ghi `"geometry": "data/antenna/real/<id>/geometry.json"` vào `result.json` và dòng tương ứng trong `index.json`.
2. **Đối tượng kích thước** như dưới, thêm bằng `--geometry geom.json` khi chạy `upload_aedt.py`. Phải có **đủ mọi trường số** của loại anten (riêng `substrate.er`, `substrate.name` là tuỳ chọn; `array` chỉ cần cho kind = array). Số trong ví dụ chỉ để minh hoạ định dạng, phải thay bằng số HFSS.

Không có `geometry` hoặc thiếu trường thì web **không dựng mô hình giả**, chỉ hiện "Chờ dữ liệu từ HFSS" và liệt kê trường còn thiếu.

```jsonc
"geometry": {                                      // đơn vị mm, mặt trên ground ở z = 0
  "type": "crossed_dipole",                        // crossed_dipole | patch
  "ground":    { "x": 64, "y": 64, "t": 1 },
  "substrate": { "x": 35, "y": 35, "h": 0.8, "er": 4.4, "name": "FR4" },   // tấm mang phần tử bức xạ
  "height": 18,                                    // ground → mặt dưới substrate bức xạ
  "dipole": { "arm_len": 14.5, "arm_w": 7, "r0": 4.3, "slot_len": 4.6, "slot_w": 0.8, "slot_sep": 6 },  // r0: tâm → chân tay; khe H: 2 chân dài slot_len cách nhau slot_sep
  "patch":  { "x": 33, "y": 33, "probe_offset": 9, "probe_d": 1.3 },      // khi type = patch
  "feed":   { "balun_w": 9, "board_t": 0.8, "line_w": 1.4, "sma_d": 6.4 },
  "array":  { "nx": 8, "ny": 2, "dx": 37.5, "dy": 42, "ground_x": 320, "ground_y": 110 }  // chỉ cho kind = array
}
```

## Chấm điểm

Mỗi tiêu chí trong `spec.json`: đạt → 100%; chưa đạt → `100·(1 − lệch/tol)`, tối thiểu 0. Tổng = trung bình có trọng số các tiêu chí
có dữ liệu. Khả thi: tổng ≥ 85%, mọi tiêu chí `hard` đạt, độ phủ trọng số ≥ 80%. Cần chỉnh: tổng ≥ 60% và mọi `hard` ≥ 50%.
Thiếu tiêu chí `hard` thì không kết luận Khả thi. Tiêu chí `"assumed": true` là số Claude suy ra/đề xuất, chưa có trong spec nhóm chốt.

## Mảng 2×8 dual-pol giải thẳng 32 cổng (bộ A9 trở đi): `import_dualpol_array.py`

`upload_aedt.py` giả định Butler 8 beam và 16 cổng. Thread tối ưu mảng giải thẳng 2×8 dual-pol (32 cổng) ở 5 tần số
và để sẵn `S_3p6.s32p … S_4p0.s32p` + `ff_<f>_Port1…32_1.csv` (far field cắt φ = 0° khi kích từng cổng) trong
`E:\Antenna Papers\_array_opt\results\array\test_<bộ>_2x8`. Script này tổ hợp far field theo dốc pha β (biên độ đều),
tính metric cho bộ 7 beam B (β = 0, ±45°, ±90°, ±135°), chấm theo `data/antenna/real/spec-b7.json`, ghi `result.json`, ảnh
và dòng `index.json` (cần numpy; `--figure` cần thêm matplotlib):

```bat
py tools\hfss\import_dualpol_array.py --dir "E:/Antenna Papers/_array_opt/results/array/test_a9_2x8" --id mang-20261218-a9-2x8-7beam ^
   --title "Mảng 2×8 A9, 7 beam B" --figure 01-pattern-7beam.png --caveat "..." --notes "..."
```

`result.json` của bộ này có `"spec": "spec-b7.json"` (spec riêng, web chấm theo đó; không ghi thì dùng `spec.json`), `"geometry": null`
(không mượn hình học phần tử cho 3D), `caveats` (lưu ý hiện thành khung vàng ở thẻ kết quả) và `curves.gain_vs_f` (gain đỉnh từng beam và gain nhỏ nhất ±58° theo tần số).
Tiêu chí mới so với `spec.json`: `gain_min_58_dbi` (M11), `gain_outer_dbi`, `iso_2pol_max_db` (M12), `array_design.gain_scope` (beam nào chấm tiêu chí gain nào).

## Mảng + mạch ở cổng phần tử (A9 + C1): `cascade_feed.py`, `add_feed_circuit.py`

Mạch nhỏ 4 cổng ở mỗi phần tử được giải HFSS riêng (4 biến thể `C_<tag>v0..3.s4p`), rồi ghép S-parameter với mảng 32 cổng:

```bat
py tools\hfss\cascade_feed.py --array <thư mục A9> --mod <thư mục mạch> --tag c3 --out <thư mục hiệu dụng>
py tools\hfss\import_dualpol_array.py --dir <thư mục hiệu dụng> --id <id> --title "..." --figure 01-pattern-7beam.png
py tools\hfss\add_feed_circuit.py --dir data\antenna\real\<id> --array <thư mục A9> --eff <thư mục hiệu dụng> --mod <thư mục mạch> --tag c3 --il <thư mục ghép Butler>
```

`--il` chứa `a9_v4e_beams.csv` và `env58.json` (ghép Butler v4e của thư mục hiệu dụng, sinh bằng script `system_a9/run_feed.py` trên máy HFSS).

## spec-rescue.json (21/12): spec mảng rút gọn cho bài toán cứu sóng

Kết quả mảng 7 beam có thể chấm theo `spec-rescue.json` (trường `"spec"` trong result.json). Spec này giảm spec-b7.json ở những chỗ mô phỏng cứu sóng không nhạy; từng thay đổi, giá trị cũ/mới, lý do nằm ở `changes` trong file và hiện ở thẻ "Cách chấm điểm" của web. Số mô phỏng: `spec-rescue-basis.json`, script: `tools/rescue-spec/`.
Tiêu chí mới M11 cần `metrics.gain_min_40_il_dbi`: chạy `python tools/hfss/add_rescue_metrics.py [thư_mục_kết_quả]` sau `add_butler_il.py` (tính từ pattern và IL từng beam trong result.json, chấm lại, cập nhật index).
