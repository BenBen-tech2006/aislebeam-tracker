# AGENTS.md – hướng dẫn cho AI agent (Antigravity, Claude, Copilot…)

Repo này là **bảng theo dõi tiến độ** của nhóm AisleBeam5G (REV WIC 2026).
Web tĩnh (GitHub Pages) chỉ đọc các file JSON trong `data/` (tiến độ: `team.json`, `tasks.json`, `log.json`; thiết kế anten: `data/antenna/antenna.json`; anten thiết kế thực tế: `data/antenna/real/`). Muốn cập nhật tiến độ = sửa các file này rồi commit + push lên `main`.

## Quy trình bắt buộc mỗi lần cập nhật

1. `git pull --rebase origin main` **trước khi sửa** (3 người cùng sửa, tránh conflict). Rồi chạy `python scripts/pull_web_state.py` để kéo về những gì mọi người vừa tick hoặc chuyển cột trên web (xem mục "Trạng thái đổi trên web" bên dưới); nếu nó in thay đổi thì commit riêng một lần (`sync: trạng thái đổi trên web`) trước khi sửa tiếp.
2. Sửa `data/tasks.json` và/hoặc thêm dòng vào `data/log.json` theo schema bên dưới.
3. Chạy `python scripts/validate.py` (Windows có thể là `py scripts/validate.py`) → phải in `OK`. Nếu máy chưa có Python thì bỏ qua bước này, GitHub Actions sẽ kiểm tra sau khi push; khi đó tự soát kỹ JSON hợp lệ.
4. Commit với message dạng `T-003: doing 40% – xong mô hình phần tử` hoặc `log: <tên> – <tóm tắt>`.
5. `git push origin main`. Nếu bị từ chối → `git pull --rebase` rồi push lại. Không dùng `--force`.

Web tự cập nhật sau ~1 phút.

## Trạng thái đổi trên web (có thể MỚI HƠN file trong repo)

Trên web, thành viên tự chuyển task giữa các cột Kanban (kéo thả hoặc ô "Chuyển sang…"), tick xong cả task hoặc từng bước checklist, sửa tiến độ/hạn/tiêu đề/mô tả/checklist, tạo và xoá task, ghi nhật ký và lưu hỏi–đáp, **không cần token GitHub và không qua AI** (nếu Ben bật khoá nhóm `TEAM_KEY` thì web cần khoá nhóm, xem `proxy/README.md`; agent ghi qua git không cần). Không bao giờ ghi khoá nhóm vào repo, nhật ký hay câu hỏi Trợ lý. Những thay đổi này lưu ở trạm Apps Script (cùng chỗ với tick, không cần mã), web phủ lên `tasks.json` khi hiển thị, nên **web có thể đang cho thấy trạng thái mới hơn `data/tasks.json`**. Hai nơi được hợp nhất như sau:

- `scripts/pull_web_state.py` kéo trạng thái web về `tasks.json` + `log.json` + `qa.json` (đã có lịch tự chạy mỗi 3 giờ ở `.github/workflows/sync-web-state.yml`). Luôn chạy nó sau `git pull` và trước khi sửa `status`/`progress`/`checklist` của task nào đó, kẻo bạn ghi đè lên thay đổi mới trên web.
- Mỗi thay đổi trên web (trạng thái và từng trường sửa như `progress`, `due`) nhớ `base` = giá trị trong repo lúc đó. Nếu bạn commit một trạng thái **khác** `base` thì bản của bạn thắng và thay đổi web cũ bị bỏ qua; nếu bạn commit trạng thái giống web thì hai bên đã khớp.
- Chuyển sang `blocked` trên web bắt buộc ghi lý do; nó được ghi vào `log.json` khi hợp nhất.
- Muốn mở lại một task đã tick/chuyển trên web mà bản web vẫn hiện cũ thì chạy `pull_web_state.py` trước rồi mới sửa `status`.
- Không có cơ chế "chờ Ben duyệt" nào ngoài cột Chờ duyệt: ai trong nhóm cũng chuyển được mọi cột, kể cả Xong. Ghi tên người đổi và giờ trên thẻ và trong Nhật ký.

## Thành viên (`data/team.json`)

`members[].id` là khoá dùng trong task/log:

| id | Tên | Phụ trách chính |
|----|-----|-----------------|
| `ben` | Ben | trưởng nhóm: board RF (Butler 8×8, π-pad, SP8T, MCU STM32, firmware đổi beam), PoC srsRAN, tổng quan, ray tracing, thuyết minh, video |
| `tv2` | Côsin | anten: mô phỏng HFSS phần tử + mảng 2×8 (phần tử H-slot crossed dipole, taper B) cho đạt spec, đưa kết quả lên tab Anten |
| `tv3` | Phúc Khang | app mô phỏng 3D kiểu Revit thu gọn (T-015): nhà kho (chính), phân xưởng, cảng; kệ, anten, 30 AGV, bản đồ SINR/throughput theo cách đặt anten; yêu cầu ở `docs/app-mo-phong-3D.md` |

Khi người dùng nói "tôi", xác định họ là ai theo thứ tự: họ tự xưng tên → `git config user.name` → hỏi lại. Tên git đã biết: `BenBen-tech2006` → ben, `Do-Cosin Nguyen` → tv2, `PucKang` / `Phúc Khang` → tv3.

**Check-in định kỳ:** khi người dùng gõ `/checkin` hoặc nói "check-in tiến độ", làm theo `.agent/workflows/checkin.md`. Luôn ghi `owner`/`member` bằng **id**, không ghi tên.

## Lệnh "cập nhật tiến độ" (prompt ngắn)

Khi người dùng chỉ nói kiểu "cập nhật tiến độ", "ghi log hôm nay", hãy:
1. `git pull --rebase origin main`.
2. Xem `git log --since=yesterday --author=<họ>` và các file họ vừa sửa ngoài repo này (nếu họ đưa thông tin) để gợi ý.
3. Liệt kê task của họ đang `todo/doing/blocked`, **hỏi** từng ý còn thiếu: task nào, % bao nhiêu, đã làm gì, vướng gì, bước tiếp.
4. Sửa JSON, chạy kiểm tra, cho họ xem diff ngắn rồi commit + push.

## Schema task (`data/tasks.json` – mảng)

```json
{
  "id": "T-011",               // "T-" + 3 chữ số, tăng dần, không dùng lại ID đã xoá
  "title": "Ngắn gọn, bắt đầu bằng động từ",
  "description": "Chi tiết + tiêu chí thế nào là xong (định lượng nếu được, vd S11 < -10 dB)",
  "owner": "tv2",              // id trong team.json
  "status": "todo",            // todo | doing | review | blocked | done
  "priority": "high",          // high | medium | low
  "due": "2026-12-20",         // YYYY-MM-DD, hoặc ""
  "progress": 0,               // 0–100; status=done ⇒ 100
  "tags": ["HFSS"],
  "depends_on": ["T-003"],     // ID task phải xong trước
  "updated": "2026-12-08",     // ngày sửa gần nhất, YYYY-MM-DD
  "checklist": [               // tuỳ chọn: các bước con, web hiện thành ô tick
    { "text": "Bước 1 …", "done": false }
  ]
}
```

Quy tắc:
- Chỉ sửa các trường cần đổi; giữ nguyên thứ tự và các task khác.
- Luôn cập nhật `updated` = hôm nay khi sửa một task.
- Đổi sang `blocked` thì ghi lý do vào `log.json`.
- Không xoá task đã `done`; để nguyên làm lịch sử.
- Task có `checklist`: khi người dùng báo xong bước nào thì đặt `done: true` cho bước đó và `progress` = % số bước xong. Chỉ chuyển `status` sang `done` khi người dùng xác nhận.
- **Tick trên web**: các thành viên có thể tick hoàn thành task (và từng bước checklist) ngay trên web, không cần token. Tick được lưu ở trạm Apps Script (không nằm trong `data/*.json`) và web phủ lên trên dữ liệu: task có tick xong hiển thị `done`. Đừng cố tìm tick trong repo. Muốn mở lại task đã tick trên web thì nhờ người dùng bỏ tick trên web (sửa `status` trong JSON không bỏ được tick).

## Schema nhật ký (`data/log.json` – mảng, **mới nhất ở đầu**)

```json
{ "date": "2026-12-09", "member": "tv3", "task": "T-005", "text": "Đã làm gì · vướng gì · bước tiếp theo" }
```

`task` để `""` nếu là cập nhật chung. Mỗi người nên có ít nhất 1 dòng/ngày làm việc.

## Trang Anten (`data/antenna/antenna.json`)

Tab **Anten** hiển thị mô hình 3D, bảng spec và đồ thị. Cập nhật khi có kết quả HFSS:

**Thêm kết quả HFSS dạng CSV** (S-parameter, gain theo tần số, pattern):
1. Người dùng xuất CSV từ HFSS (Results → chuột phải report → Export → `.csv`). Copy file vào `data/antenna/`, đặt tên ngắn không dấu, ví dụ `elem_v2_sparam.csv`. Cột đầu là trục x (`Freq [GHz]` hoặc `Theta [deg]`), các cột sau là dữ liệu.
2. Thêm 1 mục vào `charts` (tối đa 3 cột mỗi đồ thị):
   ```json
   { "title": "S-parameter phần tử v2", "csv": "data/antenna/elem_v2_sparam.csv",
     "cols": ["S(1,1)", "S(2,2)"], "labels": ["S11 port +45°", "S22 port −45°"],
     "limit": -10, "limit_label": "−10 dB", "note": "patch 32.5 mm, khe 6.5 mm" }
   ```
   `cols` khớp theo chuỗi con của tiêu đề cột (bỏ qua dấu cách). Bỏ `cols` = vẽ 3 cột đầu.
3. Gắn CSV vào spec để web **tự chấm Đạt/Chưa đạt**: trong `specs[i].check` đặt `"csv"` và `"cols"`. Luật `max_in_band` lấy giá trị **lớn nhất** trong băng `f_low_ghz…f_high_ghz` so với `limit` (dùng cho S11, S21, coupling); `min_in_band` lấy **nhỏ nhất** (dùng cho gain).
4. Spec chỉ có 1 con số (gain, XPD, SLL, scan loss…): thêm `"measured": { "value": 7.6, "source": "HFSS elem_v2, 3.8 GHz", "date": "2026-12-12" }`. Luôn ghi nguồn.

**Đổi thông số thiết kế** (kích thước patch, khe khí, dx/dy…): sửa `design`. Mô hình 3D và đồ thị lý thuyết tự vẽ lại theo số mới.

**Mô hình 3D thật từ HFSS:** Modeler → Export → `.stl` (đơn vị mm), lưu `data/antenna/model.stl` (< 20 MB), đặt `"model_stl": "data/antenna/model.stl"`.

**Hình chụp** (trường E, pattern 3D, dòng mặt): lưu PNG/JPG < 1 MB vào `data/antenna/img/`, thêm `{ "file": "data/antenna/img/efield_v2.png", "caption": "…" }` vào `images`.

Mỗi lần cập nhật: sửa `stage` + `updated`, thêm 1 dòng vào `log` của antenna.json (`{date, member, text}`) và cập nhật % task T-003/T-004 trong `tasks.json`.
**Không bịa số liệu**: chỉ ghi giá trị lấy từ file HFSS/đo thật. Không sửa `specs[].target`/`limit` nếu người dùng không yêu cầu rõ (spec do nhóm chốt).

## Anten thiết kế thực tế (`data/antenna/real/`)

Mục Phần tử và Mảng 2×8 trong tab Anten (`#antenna?element`, `#antenna?array`; link cũ `?real` mở Mảng; `#antenna` là Tóm tắt): kết quả HFSS thật của đơn phần tử và mảng 2×8, web tự chấm % so với `data/antenna/real/spec.json` và kết luận Khả thi / Cần chỉnh / Chưa đạt / Chưa đủ dữ liệu cho hệ thống AisleBeam.
- Khi người dùng gõ `/upanten` hoặc nhờ đưa kết quả anten từ file `.aedt` lên web, làm theo `.agent/workflows/upanten.md` (script `tools/hfss/upload_aedt.py`, hướng dẫn `tools/hfss/README.md`).
- Mỗi kết quả là `data/antenna/real/<id>/result.json` (schema `aislebeam-antenna-result/1`) + ảnh, liệt kê ở `data/antenna/real/index.json` (mới nhất ở đầu). Không sửa tay số trong `metrics`; chỉ lấy từ HFSS qua script.
- `spec.json` là spec chấm điểm (mục tiêu, `tol`, trọng số, `hard`, ngưỡng kết luận). Chỉ sửa khi người dùng yêu cầu rõ. Tiêu chí `"assumed": true` là giả định chưa chốt.
- Mô hình 3D của mục này dựng từ `geometry` trong `result.json`: đường dẫn tới `geometry.json` xuất bằng `tools/hfss/aedt_geometry.py` từ file `.aedt`, hoặc đối tượng kích thước đủ mọi trường (schema ở `tools/hfss/README.md`). Không có hoặc thiếu trường thì web chỉ hiện "Chờ dữ liệu từ HFSS", không dựng mô hình giả. Chỉ ghi kích thước lấy từ HFSS (Côsin cung cấp).
- Mảng 7 beam B (bộ A9 trở đi, 32 cổng) đưa lên bằng `tools/hfss/import_dualpol_array.py` (xem `tools/hfss/README.md`); kết quả đó dùng `data/antenna/real/spec-b7.json` qua trường `"spec"` trong `result.json`, `spec.json` (8 beam Butler cũ) giữ nguyên.
- Không đưa dữ liệu mẫu giả lên repo. `"sample": true` (sinh bằng `tools/hfss/make_sample.py`) chỉ dùng để thử đường ống ở máy (`--upload none`), không commit vào `data/antenna/real/`.

## Butler 8×8 (`data/butler/`, mục "Butler 8×8" trong tab Anten, `#antenna?butler`)

Mục Butler 8×8 của tab Anten: kết quả **mô phỏng** mạch tạo beam Butler 8×8 trên FR4 (layout, bảng so sánh phiên bản, S-param 8 beam, ngân sách suy hao/EIRP). Code ở `assets/antenna-butler.js`.
- `data/butler/butler.json`: viết tay từ file kết quả (bảng phiên bản `versions`, chỉ tiêu `spec`, ngân sách, hướng cân nhắc, nguồn). Bản đang hiển thị là mục có `"current": true` (các chỉ tiêu `spec` gồm cả S11 và cách ly ≤ −15 dB; nút "Có 16 SMA / Board trần" ở đầu trang chọn giữa hai id `v4e_sma` và `v4e_bare`). Chỉ ghi số lấy từ file metrics/HFSS thật, ghi nguồn ở `source`; không ghi số ước tính như số đo (số ước tính phải nói rõ "ước tính").
- `data/butler/sparams.json`, `sparams_bare.json`, `layout_v9g07.json` **sinh tự động** (không sửa tay) từ bản chốt vòng 8 (v9-g07, 23/12). Lệnh nằm ở docstring của `tools/butler/make_web_data.py`: S-param từ `.s16p` (chạy `--step 1` vì file v9-g07 chỉ có bước 0,05 GHz), layout từ Gerber + `butler_v9g07_ports.json`. `--metrics` cần khoá `beams[].port/slope_ideal` (lấy từ `system/rf/butler/v4e/metrics.json`, cùng topology). Số chốt và bảng ghép mảng g2 ở `butler.json` mục `chot` (viết tay từ `metrics_butler_v9g07.json`). Bộ nguồn vòng 8 ở thư mục dự án (`butler_v9g07_*`, `KET_QUA_V9G07.md`); bộ v4e cũ ở `system/rf/butler/v4e/`.
- Có bản full-wave mới (v4f…): chạy script trên file mới, thêm một dòng vào `versions` (đổi `current`), đổi cặp `?v=` của `antenna-butler.js` trong `assets/antenna.js`.

## Ngân sách (`data/budget/`, tab "Ngân sách")

Dự toán chế tạo gói B, tab riêng như tab Anten: 4 mục con Tổng hợp · Butler + anten · MCU và linh kiện · Còn lại (hash `#budget?butler|mcu|conlai`). `data/budget/budget.json` (schema `aislebeam-budget/2`) là **nguồn duy nhất**, không còn file xlsx hay script sinh. Mỗi dòng có các cột như bảng BOM của nhóm (Khối, Ký hiệu, Linh kiện/Mã, Nơi mua, Link mua, Gói, SL/1 node, Đơn giá, Ghi chú) cộng `scale` (`node` = nhân số node, `fixed` = cố định như đơn PCB 5 tấm, vận chuyển), `cur` (VND|USD), `tax` (0/1), `conf`. Thêm dòng bằng tay phải có `id` dạng `b-06`, không bịa số liệu và không điền link khi chưa có. Ai cũng sửa dòng ngay trên web: lưu qua trạm Apps Script (op `budget_set`, khoá `bg:<id>`, cần chọn tên), `scripts/pull_web_state.py` (workflow `sync-web-state`) gộp lại vào `budget.json` theo quy tắc `base` như task. Trạm chưa deploy bản mới thì web lưu tạm trên máy người sửa (localStorage) và có thông báo vàng. Code ở `assets/budget.js` + `assets/budget.css`. Tỷ giá, thuế, dự phòng chỉnh được ở Tổng hợp nhưng không lưu. Giá PCB là báo giá JLCPCB 21/12/2026; giá còn lại ghi "Ước tính" tới khi có báo giá thật.

## Trợ lý dự án trên web (tab 🤖 Trợ lý)

Chatbot riêng của nhóm, chạy bằng Gemini gói miễn phí qua trạm Google Apps Script của nhóm (`proxy/gemini-proxy.gs`, URL ở `data/team.json` → `assistant.proxy`). Khoá Gemini chỉ nằm trong trạm, không bao giờ ghi vào repo; không ai cần nhập khoá. Nó đã đọc task, nhật ký, `antenna.json`, report v7, `ref/README.md`, `AGENTS.md`, `HUONG_DAN.md`, `data/qa.json`.
- Khi người dùng gõ `/hoi <câu hỏi>` hoặc nhờ "hỏi trợ lý", làm theo `.agent/workflows/hoi.md`.
- Trợ lý có thể đề xuất cập nhật task/nhật ký; chỉ lưu khi bấm **Áp dụng** trên web (lưu qua trạm, không cần token).
- Hỏi–đáp đã lưu: `data/qa.json` (mảng, mới nhất ở đầu): `{ "date": "2026-12-10", "member": "tv2", "from": "web|agent", "q": "…", "a": "…", "model": "claude-opus-5-5" }`. Agent được thêm mục vào đây khi người dùng muốn lưu một câu trả lời; không sửa câu trả lời cũ.

## Prompt mẫu cho người dùng

- "Tôi là tv2. Đánh dấu T-003 đang làm 50%, ghi log: đã ra S11 dưới -10 dB từ 3.55 đến 4.05 GHz, mai làm cách ly port."
- "Tạo task mới cho ben: đặt mua IC switch SP8T, hạn 15/12, ưu tiên cao, phụ thuộc T-005."
- "Tôi là Phúc Khang (tv3). T-015: xong bước 1–3, app đã dựng kho và 3 nút. Tick checklist, ghi log, commit và push."
- "Tóm tắt hôm nay ai đang làm gì và task nào trễ hạn." (chỉ đọc, không commit)
- "/hoi Spec HPBW beam ±41° là bao nhiêu, đang đạt chưa?" (hỏi Trợ lý trên web rồi tóm tắt lại)
- "/upanten D:/HFSS/Patch_v2.aedt, design Single_Element, đơn phần tử, tên Patch v2 khe 6 mm" (đưa kết quả HFSS lên mục Anten thiết kế thực tế)
- "Tôi là tv2. Tôi vừa bỏ file elem_v2_sparam.csv vào data/antenna. Thêm đồ thị S11/S22/S21, gắn vào spec S1, S2, ghi gain 7.6 dBi cho S3, cập nhật log anten và T-003 lên 60%. Commit và push."

## Bố cục web (22/12)

Sáu tab: Tổng quan, Việc (Bảng / Danh sách / Lộ trình / Lịch / Thành viên), Anten (Tóm tắt / Phần tử / Mảng 2×8 / Butler 8×8 / Lưu trữ = bản 8 beam cũ), Ngân sách, Nhật ký, Trợ lý. Link cũ `#board`, `#people`, `#timeline` vẫn mở đúng chế độ của tab Việc. Góc trên bên phải mọi tab luôn có logo + chữ HAMRT (`assets/img/hamrt-logo.png`, màu chữ là token `brand.hamrt-navy`). Điện thoại: thanh tab nằm dưới đáy. Tuyết mặc định tắt. Ben thích ít chữ: khung dài dùng `<details>` gập.

## Hệ thống thiết kế (màu, chữ, hình)

Mọi màu, font, bo góc của web, hình matplotlib, tài liệu in và app 3D lấy từ `design/tokens.json` (tài liệu: `design/DESIGN.md`, xem trực quan: `/design/`).
- Không viết mã màu hex mới trong `assets/*.css|js`; dùng `var(--ab-…)` hoặc `tok("…")`. CI chạy `python scripts/check_design.py`.
- Màu mới: thêm vào `design/tokens.json`, chạy `python design/build_tokens.py`, không sửa tay `tokens.css` / `aislebeam.mplstyle`.
- Hình Python: `import ab_style as ab; ab.apply()`; màu phương án dùng `ab.SCHEME`, màu beam dùng `ab.BEAM[beam_idx]`, bản đồ SINR dùng `cmap="ab_seq"` + `ab.threshold(...)`.
- Thêm thành viên: thêm `color.member.<id>` vào tokens.json và cùng mã đó vào `data/team.json`.

## Không được làm

- Không sửa `index.html`, `assets/`, `scripts/` trừ khi người dùng yêu cầu rõ là sửa giao diện.
- `ref/` là tài liệu tham chiếu (report v7 + code ray tracing): đọc thoải mái, chỉ sửa khi người dùng yêu cầu rõ. Không commit file `*.pkl`.
- Không commit file mô phỏng nặng (.aedt, .aedtresults, .hfssresults…) vào repo này; chỉ CSV, STL, ảnh.
- Không đưa token/mật khẩu vào bất kỳ file nào.
