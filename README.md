# AisleBeam5G · Bảng tiến độ nhóm (REV WIC 2026)

🌐 **Web:** https://benben-tech2006.github.io/aislebeam-tracker/

Mảng anten 2×8 beam steering 3.6–4.0 GHz cho kho tự động hoá có AGV.
Mốc: nộp vòng 1 **31/12/2026** · bán kết 27/02/2027 · chung kết 27/03/2027.

## Web có gì
- **Tổng quan:** % tiến độ, task trễ, đếm ngược mốc, ai đang làm gì, hoạt động gần đây (nhật ký + commit).
- **Kanban:** 5 cột Cần làm / Đang làm / Chờ duyệt / Bị chặn / Xong, kéo thả để đổi trạng thái.
- **Thành viên:** task mở và cập nhật gần nhất của từng người.
- **Lịch:** task xếp theo hạn, xen các mốc cuộc thi.
- **Nhật ký:** toàn bộ cập nhật hằng ngày + commit.
- **Anten:** mô hình 3D, spec Đạt/Chưa đạt, đồ thị lý thuyết và HFSS.
- **🤖 Trợ lý:** chatbot của dự án (Gemini miễn phí qua trạm Apps Script `proxy/`, không ai cần nhập khoá) đã đọc task, nhật ký, tab Anten, report v7; đề xuất cập nhật tiến độ, bấm Áp dụng mới lưu. Antigravity dùng qua `/hoi` (`.agent/workflows/hoi.md`).

## 2 cách cập nhật

**1. Nhờ AI (Antigravity…)** – clone repo, mở trong Antigravity, prompt kiểu
"Tôi là tv2, T-003 xong 50%, ghi log…". Agent đọc `AGENTS.md`, sửa `data/*.json`, chạy kiểm tra, commit và push.

**2. Ngay trên web** – bấm ⚙︎, dán fine-grained token (chỉ repo này, quyền *Contents: Read and write*), chọn mình là ai. Sau đó tạo/sửa task, kéo thả Kanban, đăng cập nhật; mỗi thao tác là một commit.

## Cấu trúc
```
data/team.json     thành viên + mốc cuộc thi
data/tasks.json    danh sách task
data/log.json      nhật ký hằng ngày (mới nhất ở đầu)
data/qa.json       hỏi–đáp đã lưu từ tab Trợ lý
scripts/validate.py  kiểm tra dữ liệu (chạy trước khi push; CI cũng chạy)
AGENTS.md          luật cho AI agent
```

## Tài liệu tham chiếu
Report v7 + code ray tracing: [ref/](ref/README.md).

## Thành viên mới
Xem **[HUONG_DAN.md](HUONG_DAN.md)**: cài đặt Antigravity + prompt mẫu.

## Thêm thành viên
Sửa `name`, `role`, `github` của `tv2`, `tv3` trong `data/team.json`. Giữ nguyên `id`.
Chủ repo thêm họ làm collaborator: Settings → Collaborators → Add people.
