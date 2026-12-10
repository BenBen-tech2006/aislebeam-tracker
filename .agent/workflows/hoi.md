---
description: Hỏi Trợ lý AisleBeam trên web tracker (đã có sẵn ngữ cảnh dự án) rồi làm theo câu trả lời
---

# /hoi <câu hỏi> – hỏi Trợ lý dự án

Trợ lý ở tab **🤖 Trợ lý** của tracker đã đọc sẵn: task, nhật ký, tab Anten (spec, thiết kế), report v7, `ref/README.md`, `AGENTS.md`, `HUONG_DAN.md` và hỏi–đáp đã lưu. Dùng nó khi cần số liệu/quyết định của dự án mà không chắc.

1. Lấy câu hỏi sau `/hoi`. Xác định người dùng là ai theo `AGENTS.md` (ben / tv2 / tv3).
2. Mở bằng trình duyệt của Antigravity (câu hỏi đã URL-encode):
   `https://benben-tech2006.github.io/aislebeam-tracker/?ask=<câu hỏi>&from=agent#assistant`
   Câu hỏi được điền sẵn vào ô `#ask-input`.
3. Không cần khoá: web dùng khoá chung của nhóm. Nếu nhãn model ghi "chưa cài trạm" hoặc báo hết lượt, dừng và báo người dùng (họ có thể tự dán khoá Gemini riêng ở ⚙︎ Cài đặt; agent không tự nhập, không hỏi, không đọc lại khoá).
4. Bấm nút **Gửi** (`#ask-send`). Đợi tới khi phần tử `.msg.bot` cuối cùng có `data-state="done"` (thường 10–60 s). Nếu là `data-state="error"`, đọc dòng lỗi và báo người dùng. Ô `#ask-status` cho biết đang suy nghĩ/đang trả lời.
   Nếu chạy được JavaScript trong trang: `await window.ABT_ASK("câu hỏi")` trả về `{ text, actions }` (hoặc `{ error }`).
5. Đọc câu trả lời (phần `.body` của `.msg.bot` cuối) và tóm tắt cho người dùng trong chat Antigravity, giữ nguyên số liệu và nguồn mà trợ lý ghi.
6. Nếu có khung **Đề xuất cập nhật bảng tiến độ**: cho người dùng xem từng đề xuất và hỏi có áp dụng không.
   - Đồng ý và trình duyệt đã có token GitHub (nút "Đã kết nối GitHub" ở thanh bên): bấm **Áp dụng** (hoặc **Áp dụng tất cả**). Sau đó `git pull --rebase origin main` trong repo trước khi sửa gì khác.
   - Trình duyệt chưa có token: tự sửa `data/*.json` theo `AGENTS.md` (pull → sửa → `python scripts/validate.py` → commit → push).
7. Hỏi tiếp trong cùng cuộc trò chuyện: gõ vào `#ask-input` rồi bấm **Gửi**, trợ lý nhớ các câu trước. Đổi chủ đề hẳn thì bấm **Cuộc trò chuyện mới** (nạp lại dữ liệu mới nhất).
8. Câu trả lời có ích cho cả nhóm (cách làm, số liệu chốt): bấm **📌 Lưu vào hỏi–đáp** để ghi vào `data/qa.json`.

Lưu ý: trợ lý chỉ biết những gì có trong repo. Thông tin mới (kết quả HFSS, quyết định của Ben…) phải được ghi vào repo trước thì lần hỏi sau nó mới biết.
