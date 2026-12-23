# Trạm trợ lý (Google Apps Script)

`gemini-proxy.gs` giữ khoá Gemini chung của nhóm để tab **🤖 Trợ lý** chạy miễn phí mà không ai phải nhập khoá.
Khoá nằm trong **Script Properties** của project Apps Script (tài khoản Google của Ben), không nằm trong repo.

Cài đặt: xem comment đầu file `gemini-proxy.gs`. URL triển khai (`…/exec`) ghi vào `data/team.json`:

```json
"assistant": { "proxy": "https://script.google.com/macros/s/…/exec" }
```

URL này công khai, nên trạm tự giới hạn 500 câu/ngày (`MAX_PER_DAY`) để người lạ không xài hết hạn mức miễn phí.
Đổi khoá: Project Settings → Script Properties → sửa `GEMINI_API_KEY` (không cần deploy lại).

## Ngân sách (tab "Ngân sách")

Op `budget_set` lưu từng dòng linh kiện sửa trên web (`bg:<id>` trong Script Properties; `ticks_get` trả thêm khoá `budget`). Kiểm tra: id dạng `b-01`, mục `butler|mcu|conlai`, tên không rỗng, link http(s), số lượng 0–100000, giá 0–1e10, tiền tệ VND|USD; có rev để báo xung đột, dùng chung hạn mức ghi mỗi ngày. `scripts/pull_web_state.py` gộp vào `data/budget/budget.json`. **Sau khi sửa file này phải dán lại vào Apps Script và Deploy → Manage deployments → New version** (URL giữ nguyên); trước đó web tự lưu tạm trên máy người sửa.

## Tick hoàn thành task

Cùng trạm này còn lưu trạng thái tick (op `ticks_get` / `ticks_set`) trong Script Properties (`tick:T-001`, `tick:T-015#3`), không đụng `data/tasks.json`.
Web phủ tick lên dữ liệu task để hiện trạng thái xong, ai tick, lúc nào.
Mỗi lần ghi có số phiên bản (`rev`): nếu người khác vừa đổi cùng một task, trạm trả `conflict` thay vì ghi đè, web báo và tải lại.
Khoá hợp lệ chỉ dạng `T-001` hoặc `T-001#2`; tối đa 3000 lượt ghi/ngày.

### Chuyển cột Kanban (`status_set`)

Cùng cơ chế, khoá `st:T-001` = `{s: trạng thái mới, b: trạng thái trong tasks.json lúc đổi, by, at, r, n: lý do}`. Hợp lệ: `todo|doing|review|blocked|done`; `blocked` bắt buộc có lý do (≤200 ký tự). `ticks_get` trả thêm `status`.
Web phủ nó lên `data/tasks.json`; nếu repo đã bị commit sang trạng thái khác `b` thì bản repo thắng. `scripts/pull_web_state.py` (và workflow `sync-web-state`, 3 giờ/lần) ghi chúng vào repo.
Sau khi cập nhật `gemini-proxy.gs` cần Deploy → New version như trên.

**Khoá nhóm `TEAM_KEY` (tuỳ chọn, thêm 14/12 theo rà soát hồ sơ):** 11/12 Ben bỏ mã nhóm cho tiện, nhưng URL trạm nằm công khai trong `data/team.json` nên người ngoài có thể sửa Kanban hoặc dùng hết hạn mức Gemini. Trạm giờ hỗ trợ khoá nhóm, **tắt cho tới khi Ben đặt `TEAM_KEY`**:

1. Dán `gemini-proxy.gs` mới vào Code.gs → Save.
2. Ở thanh chọn hàm, chọn `taoKhoaNhom` → **Run** (lần đầu cho phép quyền). Log in ra `TEAM_KEY` và link `https://benben-tech2006.github.io/aislebeam-tracker/?k=<khoá>`. (Hoặc tự thêm Script Property `TEAM_KEY` = chuỗi bất kỳ ≥ 12 ký tự.)
3. Deploy → Manage deployments → ✏️ Edit → Version: *New version* → Deploy (URL giữ nguyên).
4. Gửi link `?k=…` **riêng** cho Côsin và Phúc Khang (tin nhắn riêng, không dán vào repo, nhật ký hay Trợ lý). Mở link một lần là trình duyệt nhớ khoá và xoá nó khỏi thanh địa chỉ; hoặc nhập ở ô *Khoá nhóm* (nút góc dưới thanh bên). Antigravity không cần khoá vì ghi thẳng vào repo bằng git.

Khi bật: mọi thao tác ghi (`ticks_set`, `status_set`, `task_set`, `log_add`, `qa_add`) và hỏi Gemini (`models`, `generate`) phải gửi `team_key` đúng, sai thì trạm trả lỗi 401 và web hiện ô nhập khoá. `ticks_get` (đọc) vẫn mở để `scripts/pull_web_state.py` và workflow sync chạy không cần bí mật trên GitHub. Tắt: xoá `TEAM_KEY` khỏi Script Properties. Đổi khoá: chạy lại `taoKhoaNhom` (khoá cũ hết tác dụng ngay, không cần deploy lại).

**Giới hạn:** đây là rào chắn thấp, không phải xác thực. Khoá nằm trong localStorage của mỗi thành viên và trong link `?k=…`; ai có link đó (hoặc mở DevTools trên máy thành viên) đều ghi được. Không có phân quyền theo người: `by` vẫn là tên người dùng tự chọn. Bảo vệ còn lại vẫn giữ: `MEMBERS` (ben, tv2, tv3; thêm người mới thì thêm id rồi Deploy → New version), khoá task và trạng thái phải hợp lệ, ghi chú ≤200 ký tự, khoá `rev` chống ghi đè, trần 1000 lượt ghi/ngày và 500 câu Gemini/ngày. Khoá Gemini vẫn chỉ ở Script Properties và không thể đọc qua web. Script Property `TEAM_CODE` cũ (nếu còn) không có tác dụng.

### Sửa task, nhật ký, hỏi–đáp (`task_set`, `log_add`, `qa_add`)

Từ 12/12 mọi thao tác ghi trên web đều qua trạm, không dùng token GitHub nữa (trước đó sửa tiến độ/task bằng token bị lỗi 403).
`task_set`: khoá `ed:T-004` = `{f: các trường đã sửa, b: giá trị trong tasks.json lúc sửa, c: task mới, s: trạng thái task mới, x: xoá, by, at, r}`. Trường sửa được: title, description, owner, priority, due, progress, tags, depends_on, checklist (trạng thái vẫn đi qua `status_set`). Web gộp mọi lần sửa của một task vào một khoá; trường nào repo đã đổi sang giá trị khác `b` thì bản repo thắng.
`log_add` / `qa_add`: mỗi mục một khoá `lg:<thời gian>` / `qa:<thời gian>`, trạm giữ 150 nhật ký và 25 hỏi–đáp gần nhất (repo có bản sync 3 giờ/lần nên mục cũ xoá được). `ticks_get` trả thêm `edits`, `logs`, `qa`.

**Sau khi sửa `gemini-proxy.gs` phải deploy lại:** Deploy → Manage deployments → ✏️ Edit → Version: *New version* → Deploy (URL giữ nguyên).
Nếu chưa deploy bản mới, web vẫn chạy bình thường nhưng ô tick báo "Chưa kết nối được trạm lưu tick".
