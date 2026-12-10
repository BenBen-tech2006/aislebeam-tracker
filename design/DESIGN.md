# Hệ thống thiết kế AisleBeam5G (v1.0, 10/12/2026)

Một bộ quy ước hình ảnh dùng chung cho mọi thứ nhóm làm ra: web tracker, dashboard giám sát 30 AGV (W6), app 3D của Phúc Khang, thuyết minh và report PDF, hình matplotlib, slide và video vòng 1. Mục tiêu là giám khảo nhìn PDF, video và link demo đều nhận ra cùng một sản phẩm, và mỗi người (hay AI agent) trong nhóm không phải tự chọn màu nữa.

Trang xem trực quan: [`design/index.html`](index.html) (trên Pages: `/design/`).

## 1. Cách dùng trong 30 giây

Nguồn duy nhất là [`tokens.json`](tokens.json). Đừng sửa các file sinh ra, mà sửa `tokens.json` rồi chạy `python3 design/build_tokens.py`.

| Bạn đang làm | Dùng file | Ví dụ |
|---|---|---|
| Web (tracker, dashboard W6) | `design/tokens.css` | `color: var(--ab-neutral-mute)` |
| JS / three.js | đọc biến CSS | `tok("scene-rack")` với `tok = n => getComputedStyle(document.documentElement).getPropertyValue("--ab-"+n).trim()` |
| App 3D (repo riêng, TS) | copy `tokens.json` vào `src/` | `import T from "./tokens.json"; new THREE.Color(T.color.scene.rack)` |
| Hình Python | `design/ab_style.py` | `ab.apply(); ax.plot(x, y, color=ab.SCHEME["aislebeam"])` |
| Thuyết minh, report A4 | `design/tokens.css` + `design/print.css` | xem mục 6 |

CI chạy `scripts/check_design.py`: báo lỗi nếu có mã màu hex viết cứng trong `assets/*.css|js`, nếu file sinh ra đã cũ, hoặc màu thành viên trong `data/team.json` lệch token.

## 2. Nguyên tắc

1. **Màu theo vai trò, không theo sở thích.** Mỗi màu có một việc: nhận diện thương hiệu, trạng thái, thành viên, chuỗi dữ liệu, hay vật thể trong cảnh. Không mượn màu của việc này cho việc khác.
2. **Màu không bao giờ đứng một mình.** Trạng thái luôn có chữ hoặc biểu tượng (✓ ✗, "Bị chặn"), thành viên luôn có tên hoặc chữ cái đầu, beam luôn có chỉ số.
3. **Cùng một thực thể, cùng một màu ở mọi nơi.** AisleBeam là xanh dương `#257de0` trong CDF của report, trong tab Anten và trong video; beam 0 luôn đỏ đậm.
4. **Đo, không đoán.** Bảng màu dữ liệu đã chạy qua validator (độ sáng, chroma, tách màu cho người mù màu, tương phản). Thêm màu mới thì chạy lại.

## 3. Token

### 3.1 Thương hiệu

| Token | Giá trị | Dùng cho |
|---|---|---|
| `brand-800` | `#00463c` | Màu chủ đạo: thanh bên, thanh trên, hero, tiêu đề tài liệu in, nút primary, nút AisleBeam trong cảnh 3D |
| `brand-900` | `#00362e` | Khối nổi trên nền xanh (KPI, đếm ngược, toast) |
| `brand-700` | `#0b5c4f` | Hover trên nền xanh, link |
| `brand-lime` | `#e6f5c8` | Điểm nhấn trên nền xanh: tab đang chọn, con số lớn, nút "+ Task" |
| `brand-coral` | `#ff6f59` | Cảnh báo trên nền xanh (KPI trễ hạn, mốc cuộc thi) |
| `brand-focus` | `#2f8f7c` | Viền focus bàn phím |

Chữ trên nền xanh dùng nhóm `on-brand-*` (`text`, `soft`, `muted`, `faint`), tất cả đạt ≥ 5.6:1 trên `brand-800`.

Logo: ba búp sóng tỏa từ một thanh đế (SVG trong `index.html`, màu `brand-lime` trên `brand-800`). Ba búp là ba nút AisleBeam / ba hướng beam; giữ nguyên hình, không kéo méo, vùng trống quanh logo ≥ nửa chiều cao logo.

### 3.2 Trung tính

`neutral-ink #10201c` (chữ chính), `ink-2 #2d3d39`, `mute #5a6a66` (chữ phụ, 5.7:1 trên trắng), `line #dce5e1` (đường kẻ), `line-strong #b9c7c2` (viền hover), `tint #f3f7f5` và `tint-2 #e8efec` (nền khối phụ). Toàn bộ trung tính ngả xanh rêu nhẹ để ăn với màu thương hiệu.

### 3.3 Trạng thái task (tracker)

| Trạng thái | Token | Giá trị |
|---|---|---|
| Cần làm | `task-status-todo` | `#63726d` |
| Đang làm | `task-status-doing` | `#1d5fd6` |
| Chờ duyệt | `task-status-review` | `#6d28d9` |
| Bị chặn | `task-status-blocked` | `#c8331f` |
| Xong | `task-status-done` | `#15803d` |

Phản hồi (pill, nền cảnh báo) dùng nhóm `feedback-*`: `danger`, `warn`, `soon`, `ok`, `note`, mỗi loại có cặp chữ/nền đạt ≥ 4.5:1.

### 3.4 Thành viên

| Người | id | Token | Giá trị | Chữ trắng trên nền |
|---|---|---|---|---|
| Ben | `ben` | `member-ben` | `#c2410c` cam đất | 5.2:1 |
| Côsin | `tv2` | `member-tv2` | `#008573` xanh ngọc | 4.6:1 |
| Phúc Khang | `tv3` | `member-tv3` | `#a21caf` tím hồng | 6.3:1 |

Ba màu này cố ý tránh các họ màu của trạng thái task (xanh dương, tím, đỏ, xanh lá), để trên lộ trình "làn của Ben" không bị nhầm với "chấm đang làm". Bộ ba qua validator ở chế độ mọi cặp (mù màu ΔE ≥ 12.3). Thêm thành viên mới: thêm `color.member.<id>` vào `tokens.json` và cùng mã đó vào `data/team.json`.

### 3.5 Chữ

| Vai trò | Font | Cỡ |
|---|---|---|
| Tiêu đề, con số lớn | Inter Tight 700 (`--ab-font-display`) | hero `clamp(30–46px)`, 40 / 28 / 24 / 20 / 17 |
| Nội dung web | Inter 400/500/600 (`--ab-font-body`) | 15 (cơ sở), 14, 13 |
| Mã, id task, commit | `--ab-font-mono` | 12.5–13 |
| Tài liệu in: tiêu đề | Inter Tight 700 | 17 / 13 / 11 pt |
| Tài liệu in: thân bài | Liberation Serif (`--ab-font-print-body`) | 11.5 pt, bảng 10.5 pt |
| Hình matplotlib | DejaVu Sans | tiêu đề 9.5, nhãn 8.5, tick 7.5 pt |

Font web được đóng gói ở `assets/vendor/fonts/` (có bộ tiếng Việt), không gọi CDN. Số liệu trong bảng và KPI dùng `font-variant-numeric: tabular-nums`.

### 3.6 Bo góc, bóng, khoảng cách, chuyển động

Bo góc: `xs 5` (code), `sm 6` (chip), `md 9` (nút, ô nhập), `lg 12` (khối phụ), `xl 14` (card, cột Kanban), `2xl 16` (modal), `pill 99`. Bóng: `sm` (nút phân đoạn), `md` (hover thẻ task), `lg` (tooltip, toast), `xl` (modal), `tip` (tooltip biểu đồ). Khoảng cách theo bậc 4 px (`space-1`…`space-8` = 4…32). Chuyển động: `motion-fast .15s`, tắt hết khi người dùng bật `prefers-reduced-motion`.

## 4. Dữ liệu và kỹ thuật (biểu đồ, bản đồ, cảnh 3D)

Đây là phần riêng của dự án RF, cần thống nhất nhất vì nó xuất hiện ở report, app 3D, tab Anten và video cùng lúc.

**Chuỗi phân loại** (`viz-categorical-1..8`): `#257de0 #f47230 #00b894 #f2a600 #ee7fac #008a17 #6a4ce2 #ec4647`, dùng đúng thứ tự, không xoay vòng. Biểu đồ đường, cột: tối đa 8 chuỗi. Scatter, bản đồ, small multiples: tối đa 3 chuỗi (chỉ 3 slot đầu đạt yêu cầu tách màu ở mọi cặp), nhiều hơn thì gộp "Khác" hoặc tách hình. Slot 2–5 dưới 3:1 trên nền trắng, nên luôn có nhãn trực tiếp hoặc chú thích.

**Phương án so sánh** (`viz-scheme-*`), dùng cố định trong mọi hình: AisleBeam ×3 `#257de0`, small cell ×3 `#f47230`, small cell ×4 `#00b894`.

**Beam** (`viz-beam-0..7`, theo `beam_idx` của contract W0, góc tăng dần): thang phân kỳ hai màu, góc âm là đỏ, góc dương là xanh, càng lệch biên càng đậm.

| beam_idx | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| Góc | −67.1° | −41.1° | −23.2° | −7.6° | +7.6° | +23.2° | +41.1° | +67.1° |
| Màu | `#902a16` | `#b5452f` | `#d36852` | `#e7907d` | `#7aaeef` | `#4c8edf` | `#266ec3` | `#07519d` |

Hai nhánh đều qua kiểm tra thang thứ bậc (đơn sắc, độ sáng đơn điệu, bước nhạt nhất ≥ 2:1 trên trắng).

**Bản đồ cường độ** (SINR, RSRP, thông lượng, giản đồ bức xạ 3D): thang tuần tự một màu `viz-sequential-1..13` (xanh dương nhạt → đậm), colormap `ab_seq` trong Python. Ngưỡng nghiệm thu (SINR 10 dB) vẽ bằng đường mức nét đứt màu mực (`ab.threshold`), không tô đỏ/xanh. Đại lượng có dấu (chênh lệch giữa hai phương án, ΔSINR) dùng `ab_div` với điểm giữa xám `#efefef`.

**Trạng thái hệ thống** (dashboard W6, cảnh báo theo `alarm-rules.json`, ô spec đạt/không đạt): `viz-status-good #0aac23`, `warning #fbb315`, `serious #f18a59`, `critical #dc3c3d`. Chỉ dùng cho trạng thái, không bao giờ làm "chuỗi thứ 4", luôn kèm biểu tượng và chữ.

**Vật thể trong cảnh** (`scene-*`, cho app 3D, hình mặt bằng, slide): sàn `#eef2f6`, tường `#dfe5ea`, kệ `#b8c4d0` viền `#7f8c99`, nút AisleBeam `#00463c` (màu thương hiệu), beam đang bật `#00b894` mờ 35%, small cell `#ec4647`, tia bị chắn `#dc3c3d` nét đứt, AGV đang được phục vụ `#f47230`, AGV chờ slot `#f9c3a6`, đồng `#c8794a`, mặt đất anten `#9ca3af`.

**Quy tắc vẽ:** một trục y cho mỗi hình (không dual-axis), đường 1.6 px, lưới nhạt, tiêu đề nói hình thể hiện gì (không nói kết luận), số liệu giả lập phải ghi "giả lập" ngay trên hình, nhãn và chú thích dùng màu chữ, không dùng màu của chuỗi.

## 5. Thành phần giao diện (web)

| Thành phần | Class | Biến thể / trạng thái | Ghi chú |
|---|---|---|---|
| Nút | `button` | mặc định, `.primary`, `.lime` (trên nền xanh), `.ghost` (trên nền xanh), `.danger`, `.sm`, `:disabled` | focus luôn có viền `brand-focus` 2 px |
| Card | `.card` + `.card-h` | | bo `xl`, viền `line`, không bóng |
| Pill | `.pill` | `.high .medium .low .overdue .soon .ok .bad` | chữ/nền ≥ 4.5:1 |
| Trạng thái | `.status` + `.st-<status>` + `.sdot` | 5 trạng thái | luôn có chữ |
| Avatar | `.avatar` (`--c` = màu thành viên) | | chữ cái đầu màu trắng |
| Thanh tiến độ | `.bar-p > i` | | cao 5 px |
| KPI | `.kpi` | `.warn`, `.ring` | chỉ trên nền xanh |
| Thẻ task | `.task` | hover có bóng `md`, kéo thả | |
| Tab bên | `.tabs button` | `.active` = nền lime | thu thành rail 76 px dưới 1100 px |
| Lọc người | `.who .fchip` | `.on` | |
| Modal, toast, tooltip | `.modal-box`, `.toast`, `.tipbox` | | bóng `xl`, `lg`, `lg` |
| Bảng spec | `table.spec` | `tr.grp` nhóm, ô đạt/không | |

Bố cục: thanh bên 232 px màu `brand-800`, nội dung nền trắng tối đa 1480 px. Ba điểm gãy: 1100 px (thanh bên thành rail icon), 900 px (tab Trợ lý xếp dọc), 760 px (điện thoại: header xanh, tab cuộn ngang, nội dung xếp chồng).

Dashboard giám sát W6 dùng cùng token và khung (thanh bên xanh, card trắng), thêm màu `viz-status-*` cho AGV và `viz-beam-*` cho beam đang phục vụ, để bản demo và tracker trông là một hệ thống.

### Theme mùa đông (tùy chọn)

Lớp theme đè lên token gốc, bật bằng `<html data-theme="winter">`. Xanh rêu `brand-800/900/700` giữ nguyên, chỉ đổi `brand-lime` thành xanh băng và các nền `neutral-tint*` ngả lạnh; màu riêng ở `color.winter.*`, phần đè ở `themes.winter` trong `tokens.json` (build sinh khối `:root[data-theme="winter"]`). CSS ở `assets/theme.css`, tuyết rơi và ô **Giao diện** (góc dưới bên trái: chọn chủ đề, bật/tắt tuyết, lượng tuyết) ở `assets/theme.js`. Mặc định bật từ tháng 12 tới hết tháng 2; lựa chọn của người xem nhớ trong trình duyệt. Hệ điều hành chọn giảm chuyển động thì chỉ còn trang trí tĩnh. Thêm theme mới (Tết chẳng hạn): thêm `themes.<tên>`, khối CSS `:root[data-theme="<tên>"]` và một nút `data-theme-opt` trong ô Giao diện.

## 6. Tài liệu in (thuyết minh, report)

```html
<link rel="stylesheet" href="../design/tokens.css">
<link rel="stylesheet" href="../design/print.css">
<h1>AisleBeam 5G: …</h1><div class="sub">Đề xuất dự thi REV WIC 2026 · …</div>
<table><tr><th>Chỉ tiêu</th><th>Kết quả</th></tr><tr><td>SLL</td><td class="ok">−13.2 dB</td></tr></table>
<div class="note">Ghi chú nổi bật</div>
```

Màu nhấn in là `--ab-print-accent` (mặc định `brand-800`). Ô đạt/không dùng `td.ok` / `td.bad` (tự thêm ✓ / ✗). Hình chèn vào PDF xuất từ `ab_style` ở 220 dpi, rộng 50–100% khổ chữ, chú thích "Hình N." bên dưới.

## 7. Kết quả rà soát (10/12/2026)

| Hạng mục | Trước | Sau |
|---|---|---|
| Màu thương hiệu | Web xanh rêu `#00463c`; report v7 và end-to-end xanh navy `#1f4e79`; hình matplotlib navy + cam + `RdYlGn` | Một token `brand-800` cho mọi đầu ra (Ben chốt 10/12), report và hình theo `print.css` / `ab_style` |
| Mã màu viết cứng | 51 mã trong `style.css`, 6 trong `app.js`, 14 trong `antenna.js` | 0 (CI kiểm tra) |
| Màu thành viên | Ben `#2563eb` trùng họ màu "Đang làm"; Côsin `#16a34a` trùng "Xong"; chữ trắng trên Côsin 3.3:1 và Khang 3.2:1 | Cam đất / xanh ngọc / tím hồng, chữ trắng ≥ 4.6:1, tách màu mù màu ΔE ≥ 12.3 |
| Chữ "Cần làm" | `#71817c`, 4.1:1 (dưới 4.5) | `#63726d`, 5.1:1 |
| Bản đồ SINR | `RdYlGn` (đỏ-xanh lá, người mù màu đỏ-lục không đọc được) | `ab_seq` một màu + đường mức 10 dB |
| Màu beam | Mỗi hình tự chọn | `viz-beam-0..7` khớp `beam_idx` của contract W0 |
| Font tài liệu in | Liberation Sans/Serif | Tiêu đề Inter Tight như web, thân Liberation Serif |

Còn lại (chưa làm trong bản này): padding trong `style.css` vẫn là số px viết tay, chưa đổi hết sang `space-*`; `ref/sim/*.py` và report v7 giữ nguyên để không đổi số liệu đã nộp, chỉ áp từ report v8; app 3D ở repo của Khang cần Khang tự copy `tokens.json`; chưa có chế độ tối.

## 8. Quyết định đã chốt

- 10/12/2026: Ben chốt **xanh rêu `#00463c`** làm màu thương hiệu chung cho web, thuyết minh/report PDF (từ v8), hình, app 3D và video. Report v1–v7 giữ nguyên như đã nộp.

## 9. Thay đổi

- v1.1 (10/12/2026): thêm cơ chế theme tùy chọn và theme mùa đông.
- v1.0 (10/12/2026): bản đầu, gom token từ web tracker, report v7, report end-to-end và `ref/sim`.
