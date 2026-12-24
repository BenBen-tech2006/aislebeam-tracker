# Hướng dẫn cho Côsin và Phúc Khang: cập nhật tiến độ bằng Antigravity

Web: https://benben-tech2006.github.io/aislebeam-tracker/
Repo: https://github.com/BenBen-tech2006/aislebeam-tracker

Làm **một lần** phần A (khoảng 10 phút), sau đó mỗi ngày chỉ cần phần B.

> Phần A đã có sẵn thành task trên web: **T-011** (Côsin) và **T-012** (Phúc Khang), hạn 11/12. Mở task, tick từng bước, xong thì đổi Trạng thái sang **Xong** và bấm Lưu để xác nhận.

## A. Cài đặt lần đầu

1. **Tài khoản GitHub.** Gửi username GitHub cho Ben để Ben mời vào repo.
2. **Chấp nhận lời mời.** Mở email từ GitHub hoặc vào
   https://github.com/BenBen-tech2006/aislebeam-tracker/invitations → *Accept invitation*.
   Chưa accept thì push sẽ báo lỗi 403.
3. **Cài Git** (nếu máy chưa có): https://git-scm.com/download/win, cứ Next mặc định.
   Mở terminal (trong Antigravity: *Terminal → New Terminal*) và chạy, thay bằng thông tin của bạn:
   ```
   git config --global user.name "Cosin"
   git config --global user.email "email-dang-ky-github@example.com"
   ```
4. **Clone repo trong Antigravity.** Trong terminal của Antigravity:
   ```
   cd ~/Documents
   git clone https://github.com/BenBen-tech2006/aislebeam-tracker.git
   ```
   Lần đầu Git sẽ bật cửa sổ đăng nhập GitHub qua trình duyệt, đăng nhập rồi bấm *Authorize*.
5. **Mở thư mục:** *File → Open Folder* → chọn `aislebeam-tracker`.
   Antigravity tự đọc `AGENTS.md`, `GEMINI.md` và `.agent/rules/` nên agent đã biết luật của repo.
6. **Cho phép agent chạy lệnh terminal** (git, python) khi nó hỏi, nếu không nó không push được.
7. **Thử:** dán prompt số 1 ở phần C. Thấy commit mới trên web sau khoảng 1 phút là xong.

## B. Mỗi ngày

Mở Antigravity trong thư mục `aislebeam-tracker`, dán một trong các prompt bên dưới (đổi tên cho đúng). Agent sẽ pull bản mới, sửa `data/tasks.json` / `data/log.json`, kiểm tra, commit và push. Bạn chỉ cần trả lời câu nó hỏi và bấm cho phép.

Gợi ý: cuối mỗi buổi làm việc ghi 1 dòng nhật ký (đã làm gì · vướng gì · mai làm gì), để cả nhóm nhìn web là biết.

## C. Prompt mẫu

**1. Cập nhật nhanh cuối ngày (dùng nhiều nhất)**
```
Tôi là Côsin (tv2). Đọc AGENTS.md rồi cập nhật tiến độ hôm nay cho tôi:
- T-003: đang làm, 50%. Đã ra S11 < -10 dB từ 3.55 đến 4.05 GHz, cách ly 2 port mới 15 dB, mai chỉnh lại vị trí probe.
Pull trước, sửa tasks.json và thêm 1 dòng vào log.json, kiểm tra dữ liệu, rồi commit và push lên main.
```

**2. Để agent tự hỏi (khi lười soạn)**
```
Tôi là Phúc Khang (tv3). Cập nhật tiến độ hôm nay theo AGENTS.md: liệt kê task của tôi đang mở, hỏi tôi từng task tiến độ thế nào, rồi ghi vào tasks.json, log.json, commit và push.
```

**3. Xong một task**
```
Tôi là tv2. Đánh dấu T-003 xong (done). Ghi log: kết quả cuối S11 < -10 dB toàn băng 3.6–4.0 GHz, cách ly > 20 dB, file HFSS để ở Drive nhóm. Commit và push.
```

**4. Bị vướng, cần người khác giúp**
```
Tôi là tv3. Chuyển T-015 sang blocked, ghi log: chưa có mô hình kênh ray tracing dạng gọi được từ app, cần Ben gửi bảng SINR theo vị trí từ rev-wic/sim. Commit và push.
```

**5. Tạo task mới**
```
Tôi là tv3. Tạo task mới: "Thêm chế độ quay video cho app mô phỏng", giao cho tv3, hạn 22/12, ưu tiên vừa, phụ thuộc T-015. Commit và push.
```

**6. Đưa kết quả HFSS lên tab Anten** (xuất CSV: Results → chuột phải report → Export → .csv, bỏ vào `data/antenna/`)
```
Tôi là Côsin (tv2). Tôi vừa bỏ elem_v2_sparam.csv vào data/antenna. Theo AGENTS.md: thêm đồ thị S11, S22, S21 vào trang Anten, gắn vào spec S1 và S2 để tự chấm, ghi gain 7.6 dBi tại 3.8 GHz cho S3, đổi thông số patch thành 32.5 mm và khe khí 6.5 mm, thêm log anten, T-003 lên 60%. Commit và push.
```

**6b. Đưa kết quả anten thật từ file .aedt lên mục "Anten thiết kế thực tế"** (web tự chấm % so với spec; đóng project trong HFSS trước)
```
/upanten Tôi là Côsin (tv2). File D:/HFSS/Patch_v2.aedt, design Single_Element, đơn phần tử, tên "Patch v2 khe 6 mm". Chạy thử trước, cho tôi xem bảng chấm rồi mới đẩy lên.
```
Mảng thì đổi thành: `design Array_2x8, mảng 2×8, tên "Mảng 2×8 taper B"`. Chi tiết: `tools/hfss/README.md`.

**7. Chỉ xem, không sửa**
```
Pull bản mới nhất rồi tóm tắt: hôm nay ai đang làm gì, task nào trễ hạn hoặc bị chặn, còn bao nhiêu ngày tới hạn nộp vòng 1. Không sửa file nào.
```

**8. Bắt đầu task T-016 (MCU + SP8T cứu sóng, lưu đồ)** (đọc `data/rescue/rescue.json` và `rev-wic/sim/rescue/README.md` trong project nhóm nếu chưa có trong repo)
```
Tôi là Phúc Khang (tv3). Pull bản mới rồi đọc T-016 trong data/tasks.json, data/rescue/rescue.json (grid.node, grid.beam, geometry.beams) và system/contracts/README.md. Việc 1: vẽ lưu đồ giải thuật cho MCU cứu sóng bằng Mermaid, xuất PNG + SVG vào system/rf/mcu-rescue/, gồm đủ các nhánh ghi trong mô tả T-016 (nhận cảnh báo, tra bảng, hàng đợi, bật SP8T, kiểm tra SINR sau beam, nhả beam, mất tracker). Chưa viết code. Cho tôi xem lưu đồ, rồi tick bước 1, ghi log, commit và push.
```
Sau khi Ben nhận lưu đồ, dán tiếp:
```
Tôi là tv3, tiếp T-016 bước 3–6. Sinh rescue_table.h từ data/rescue/rescue.json bằng script Python, viết lõi C/C++ không phụ thuộc phần cứng theo lưu đồ đã chốt (máy trạng thái, hàng đợi, HAL sp8t_set), thêm test chạy trên máy tính. Không tự đặt ngưỡng khác với T-016. Mã 3 bit SP8T để hằng có chú thích "chờ Ben chốt". Tick bước đã xong, ghi log, commit và push.
```

**9. Bắt đầu task T-017 (app 3D dùng pattern thật + chế độ cứu sóng, hạn 25/12)** (Antigravity tự đọc hướng dẫn trong repo tracker; repo cần sửa là repo app)
```
/t017
```
Nếu lệnh /t017 không hiện, dán:
```
Tôi là Phúc Khang (tv3). Pull repo aislebeam-tracker rồi đọc toàn bộ docs/T-017-antigravity.md và task T-017 trong data/tasks.json. Làm theo đúng các Việc 1 đến 4 trong file đó, trên repo app tk5309078-lgtm/aislebeam-3d-sim (nhánh feat/t017-pattern-that), mỗi việc một commit, npm run build phải pass. Pattern dùng là bản chốt g2 + Butler v9-g07 (mô phỏng). Sau mỗi việc: tick bước T-017, ghi log, validate, commit, push repo tracker theo AGENTS.md. Hỏi tôi chỉ khi file đầu vào thiếu.
```

**9. Bổ sung T-016: chính sách MCU chọn lọc (chờ 5 s, lợi ròng, giảm công suất)**
```
Tôi là Phúc Khang (tv3). Pull bản mới (sau khi PR #45 đã merge), đọc phần "BỔ SUNG 23/12" của T-016 trong data/tasks.json, tools/rescue-spec/dyn_mcu_policy.py (khối FINAL), tools/rescue-spec/sim_core/engine.py (mcu='netben_power') và system/rf/mcu-rescue/. Việc 1: liệt kê đầu vào MCU cần cho "lợi ròng" và "giảm công suất", viết thành danh sách câu hỏi cho Ben (tôi sẽ chuyển), và sửa lưu đồ thêm 3 nhánh mới. Chưa viết code. Cho tôi xem rồi tick bước 9, ghi log, commit và push.
```
Sau khi Ben trả lời, dán tiếp:
```
Tôi là tv3, tiếp T-016 bước 10–13. Thêm vào lõi C (rescue_core.c): bật sớm 4 s (dự đoán vùng yếu, ở lại ≥ 10 s) kèm chờ T_det = 5 s cho robot không dự báo được, tính lợi ròng đúng công thức engine, chọn mức suy hao thấp nhất tới SINR 2 dB qua HAL att_set. Số lấy từ khối FINAL, không tự đặt số. Thêm vào cùng lượt: đổi HAL sang SP8T PE42582 (V1–V4, LS và VSS_EXT nối GND) theo đoạn "ĐỔI LINH KIỆN 24/12" của T-016; bảng mã trong mô tả đã đối chiếu với PDF, không dùng bảng ghi hôm 23/12 (sai ở RF2/RF3, RF6/RF7). Thêm test cho ba nhánh, chạy make test, tick bước, ghi log, commit và push.
```

## D. Lỗi thường gặp

| Lỗi | Cách xử lý |
|-----|-----------|
| `403` / `Permission denied` khi push | Chưa accept lời mời ở bước A2, hoặc đăng nhập nhầm tài khoản GitHub. |
| `rejected ... fetch first` | Người khác vừa push. Bảo agent: "pull --rebase rồi push lại". |
| Conflict trong `tasks.json` | Bảo agent: "giải quyết conflict, giữ thay đổi của cả hai bên, kiểm tra JSON rồi push". |
| Web chưa đổi | Đợi 1–2 phút rồi F5. Xem tab Actions trên repo xem có lỗi đỏ không. |
| Actions báo `validate-data` đỏ | Dữ liệu sai schema. Bảo agent: "chạy scripts/validate.py và sửa lỗi". |

## E. Sửa trực tiếp trên web (không cần Antigravity)

Mở web, bấm nút ở góc dưới thanh bên trái (trên điện thoại ở góc trên bên phải) → chọn tên mình. **Không cần token GitHub.** Nếu web hỏi **khoá nhóm**, mở link `?k=…` Ben gửi riêng (hoặc nhập khoá Ben đưa); không dán khoá vào repo, nhật ký hay Trợ lý.
Sau đó kéo thả Kanban, tick, mở task để sửa tiến độ/hạn/tiêu đề/mô tả, tạo task mới (+ Task), xoá task, bấm **+ Cập nhật** để ghi nhật ký. Mọi thay đổi lưu ở trạm của nhóm (Apps Script), cả nhóm thấy ngay; mỗi 3 giờ workflow `sync-web-state` ghi chúng vào repo thành commit.

Token GitHub (tuỳ chọn, dán cùng chỗ chọn tên) giờ chỉ cần cho nút **Lưu lên web** ở mục Anten thiết kế thực tế (đẩy ảnh + result.json), hoặc dùng `tools/hfss/upload_aedt.py` thay thế. Gặp lỗi `GitHub 403 ... personal access token` ở đó nghĩa là token chưa có quyền ghi: tạo lại tại https://github.com/settings/personal-access-tokens/new với Resource owner **BenBen-tech2006**, chỉ repo `aislebeam-tracker`, Contents: *Read and write*.

### Tick hoàn thành (không cần token, không cần agent)

Ở **Kanban** và **Danh sách** (nút chuyển ở đầu trang Kanban), bấm ô vuông bên trái mỗi task để tick hoàn thành; bấm lại để bỏ tick. Lần đầu web hỏi bạn là ai (chỉ chọn tên, không cần mã hay token). Ai tick, lúc nào đều hiện ngay trên thẻ và trong **Nhật ký**; tiến độ tổng quan cập nhật theo, mọi người thấy khi tải lại (web tự lấy tick mới mỗi 60 giây). Từng bước checklist trong hộp task cũng tick được theo cách này.

### Chuyển cột Kanban (không cần token, không cần agent)

Kéo thẻ sang cột khác, hoặc (nhất là trên điện thoại) bấm ô **Chuyển sang…** dưới mỗi thẻ rồi chọn cột: Đang làm, Chờ duyệt, Bị chặn (phải ghi lý do), Xong, Cần làm. Trong **Danh sách** và trong hộp task cũng có ô chọn trạng thái. Thẻ ghi ai chuyển và lúc nào, Nhật ký có dòng tương ứng. Thay đổi lưu ngay trên trạm và cả nhóm thấy sau tối đa 60 giây. Cứ 3 giờ một bot tự ghi chúng vào `data/tasks.json`; AI agent thì chạy `python scripts/pull_web_state.py` sau `git pull` để có bản mới nhất.

## F. Hỏi Trợ lý dự án (tab 🤖 Trợ lý)

Trợ lý đã đọc toàn bộ task, nhật ký, tab Anten, report v7 và hướng dẫn trong repo, nên hỏi số liệu hay cách làm của dự án đều được. Nhờ cập nhật tiến độ thì nó đề xuất, bấm **Áp dụng** mới lưu (không cần token, như mục E).

- **Không cần khoá, không tốn tiền:** trợ lý chạy bằng Gemini gói miễn phí qua khoá chung của nhóm (Ben giữ). Mở tab, hỏi là được.
- **Antigravity:** gõ `/hoi <câu hỏi>`, agent tự mở web, hỏi, đọc câu trả lời rồi làm tiếp.
- Câu trả lời hay thì bấm **📌 Lưu vào hỏi–đáp** để cả nhóm cùng xem ở cột bên phải.
- Báo **hết lượt**: gói miễn phí giới hạn số lượt mỗi phút/ngày (trạm của nhóm tối đa 500 câu/ngày). Đợi 1 phút, hoặc mai hỏi tiếp. Cần gấp thì tự tạo khoá Gemini miễn phí ở https://aistudio.google.com/apikey và dán vào **⚙︎ Cài đặt → Khoá Gemini riêng** trong tab Trợ lý.
- Đừng dán thông tin nhạy cảm vào chat: Google có thể dùng nội dung của gói miễn phí để cải thiện sản phẩm.
