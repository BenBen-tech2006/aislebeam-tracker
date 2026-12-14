# Trạm trợ lý (Google Apps Script)

`gemini-proxy.gs` giữ khoá Gemini chung của nhóm để tab **🤖 Trợ lý** chạy miễn phí mà không ai phải nhập khoá.
Khoá nằm trong **Script Properties** của project Apps Script (tài khoản Google của Ben), không nằm trong repo.

Cài đặt: xem comment đầu file `gemini-proxy.gs`. URL triển khai (`…/exec`) ghi vào `data/team.json`:

```json
"assistant": { "proxy": "https://script.google.com/macros/s/…/exec" }
```

URL này công khai, nên trạm tự giới hạn 500 câu/ngày (`MAX_PER_DAY`) để người lạ không xài hết hạn mức miễn phí.
Đổi khoá: Project Settings → Script Properties → sửa `GEMINI_API_KEY` (không cần deploy lại).

## Tick hoàn thành task

Cùng trạm này còn lưu trạng thái tick (op `ticks_get` / `ticks_set`) trong Script Properties (`tick:T-001`, `tick:T-015#3`), không đụng `data/tasks.json`.
Web phủ tick lên dữ liệu task để hiện trạng thái xong, ai tick, lúc nào.
Mỗi lần ghi có số phiên bản (`rev`): nếu người khác vừa đổi cùng một task, trạm trả `conflict` thay vì ghi đè, web báo và tải lại.
Khoá hợp lệ chỉ dạng `T-001` hoặc `T-001#2`; tối đa 3000 lượt ghi/ngày.

### Chuyển cột Kanban (`status_set`)

Cùng cơ chế, khoá `st:T-001` = `{s: trạng thái mới, b: trạng thái trong tasks.json lúc đổi, by, at, r, n: lý do}`. Hợp lệ: `todo|doing|review|blocked|done`; `blocked` bắt buộc có lý do (≤200 ký tự). `ticks_get` trả thêm `status`.
Web phủ nó lên `data/tasks.json`; nếu repo đã bị commit sang trạng thái khác `b` thì bản repo thắng. `scripts/pull_web_state.py` (và workflow `sync-web-state`, 3 giờ/lần) ghi chúng vào repo.
Sau khi cập nhật `gemini-proxy.gs` cần Deploy → New version như trên.

**Không có mã nhóm (Ben chốt 11/12):** web không hỏi mã, ai có link web đều tick/đổi cột được. Giảm rủi ro người lạ phá: trạm chỉ nhận tên trong `MEMBERS` (ben, tv2, tv3; thêm người mới thì thêm id vào `MEMBERS` rồi Deploy → New version), khoá task và trạng thái phải hợp lệ, ghi chú ≤200 ký tự, khoá `rev` chống ghi đè, trần 1000 lượt ghi/ngày. Khoá Gemini vẫn chỉ ở Script Properties và không thể đọc qua web. Nếu sau này cần siết lại thì thêm kiểm tra `TEAM_CODE` vào `ticksSet_`/`statusSet_`. Script Property `TEAM_CODE` cũ (nếu còn) không còn tác dụng.

### Sửa task, nhật ký, hỏi–đáp (`task_set`, `log_add`, `qa_add`)

Từ 12/12 mọi thao tác ghi trên web đều qua trạm, không dùng token GitHub nữa (trước đó sửa tiến độ/task bằng token bị lỗi 403).
`task_set`: khoá `ed:T-004` = `{f: các trường đã sửa, b: giá trị trong tasks.json lúc sửa, c: task mới, s: trạng thái task mới, x: xoá, by, at, r}`. Trường sửa được: title, description, owner, priority, due, progress, tags, depends_on, checklist (trạng thái vẫn đi qua `status_set`). Web gộp mọi lần sửa của một task vào một khoá; trường nào repo đã đổi sang giá trị khác `b` thì bản repo thắng.
`log_add` / `qa_add`: mỗi mục một khoá `lg:<thời gian>` / `qa:<thời gian>`, trạm giữ 150 nhật ký và 25 hỏi–đáp gần nhất (repo có bản sync 3 giờ/lần nên mục cũ xoá được). `ticks_get` trả thêm `edits`, `logs`, `qa`.

**Sau khi sửa `gemini-proxy.gs` phải deploy lại:** Deploy → Manage deployments → ✏️ Edit → Version: *New version* → Deploy (URL giữ nguyên).
Nếu chưa deploy bản mới, web vẫn chạy bình thường nhưng ô tick báo "Chưa kết nối được trạm lưu tick".
