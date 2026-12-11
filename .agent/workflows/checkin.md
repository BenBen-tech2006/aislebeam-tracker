---
description: Check-in tiến độ AisleBeam (2–3 lần/ngày) – cập nhật task + nhật ký trên tracker
---

# /checkin – cập nhật tiến độ lên tracker

1. Vào thư mục repo `aislebeam-tracker` (nếu đang ở thư mục khác, `cd` sang đó). Chạy `git pull --rebase origin main`. Rồi chạy `python scripts/pull_web_state.py` (kéo về tick/chuyển cột mới trên web; nếu nó in thay đổi thì commit riêng).
2. Đọc `AGENTS.md`. Xác định người dùng: họ tự xưng tên, hoặc `git config user.name` (`Do-Cosin Nguyen` → `tv2`, `PucKang` / `Phúc Khang` → `tv3`, `BenBen-tech2006` → `ben`). Không chắc thì hỏi.
3. Liệt kê task của họ đang `todo/doing/review/blocked` trong `data/tasks.json` (kèm checklist chưa tick).
4. Tự tìm việc đã làm từ lần check-in trước (xem dòng log gần nhất của họ trong `data/log.json`):
   - nội dung đã làm trong phiên chat Antigravity hiện tại;
   - file mới/sửa trong thư mục làm việc của họ (thư mục HFSS với tv2, thư mục code app với tv3), `git log --since=<lần trước>` nếu thư mục đó là git repo.
5. Soạn đề xuất ngắn: task nào đổi `status`/`progress`, bước checklist nào tick, 1 dòng log dạng "đã làm · vướng gì · tiếp theo". Với tv2: nếu có CSV/ảnh HFSS mới thì đề xuất đưa lên tab Anten theo mục "Trang Anten" trong AGENTS.md.
6. Hỏi người dùng xác nhận **một lần** ("OK" là đủ, hoặc họ sửa ý). Không bịa số liệu mô phỏng.
7. Sửa JSON, chạy `python scripts/validate.py` (hoặc `py`), commit `log: <tên> – <tóm tắt>`, `git push origin main`.
   Bị từ chối → `git pull --rebase` rồi push lại. Conflict ở `log.json`/`tasks.json` → giữ thay đổi của **cả hai bên**, không xoá dòng của người khác.
8. Báo lại 1 câu: đã cập nhật gì, link web https://benben-tech2006.github.io/aislebeam-tracker/

Không check-in lại nếu lần trước cách chưa tới 3 tiếng, trừ khi người dùng yêu cầu.
