# Trạm trợ lý (Google Apps Script)

`gemini-proxy.gs` giữ khoá Gemini chung của nhóm để tab **🤖 Trợ lý** chạy miễn phí mà không ai phải nhập khoá.
Khoá nằm trong **Script Properties** của project Apps Script (tài khoản Google của Ben), không nằm trong repo.

Cài đặt: xem comment đầu file `gemini-proxy.gs`. URL triển khai (`…/exec`) ghi vào `data/team.json`:

```json
"assistant": { "proxy": "https://script.google.com/macros/s/…/exec" }
```

URL này công khai, nên trạm tự giới hạn 500 câu/ngày (`MAX_PER_DAY`) để người lạ không xài hết hạn mức miễn phí.
Đổi khoá: Project Settings → Script Properties → sửa `GEMINI_API_KEY` (không cần deploy lại).
