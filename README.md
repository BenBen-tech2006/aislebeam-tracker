# AisleBeam5G · Bảng tiến độ nhóm (REV WIC 2026)

🌐 **Web:** https://benben-tech2006.github.io/aislebeam-tracker/

Mảng anten 2×8 beam steering 3.6–4.0 GHz cho kho tự động hoá có AGV.
Mốc: nộp vòng 1 **31/12/2026** · bán kết 03/03/2027 (dự kiến) · chung kết 27/03/2027.

## Web có gì
Thanh bên trái để chuyển trang, thanh trên để lọc theo người và thêm task/cập nhật; nút **Chỉ xem / Đã kết nối GitHub** ở góc dưới thanh bên.
- **Tổng quan:** đếm ngược tới mốc tiếp theo, đường các mốc cuộc thi, lộ trình task của từng người theo hạn (rê chuột xem chi tiết, bấm để mở), thẻ từng thành viên, hạn 7 ngày tới, hoạt động gần đây.
- **Kanban:** 5 cột Cần làm / Đang làm / Chờ duyệt / Bị chặn / Xong, kéo thả hoặc chọn ô "Chuyển sang…" để đổi trạng thái (không cần token GitHub, lưu ở trạm Apps Script; `scripts/pull_web_state.py` ghi vào repo).
- **Thành viên:** task mở và cập nhật gần nhất của từng người.
- **Lịch:** lịch tháng (điện thoại: danh sách theo ngày), task theo hạn và các mốc cuộc thi.
- **Nhật ký:** cập nhật hằng ngày + commit, nhóm theo ngày, lọc Tất cả / Cập nhật / Commit.
- **Anten:** mô hình 3D, spec Đạt/Chưa đạt, đồ thị lý thuyết và HFSS.
- **Trợ lý:** chatbot của dự án (Gemini miễn phí qua trạm Apps Script `proxy/`, không ai cần nhập khoá) đã đọc task, nhật ký, tab Anten, report v7; đề xuất cập nhật tiến độ, bấm Áp dụng mới lưu. Antigravity dùng qua `/hoi` (`.agent/workflows/hoi.md`).

## 2 cách cập nhật

**1. Nhờ AI (Antigravity…)** – clone repo, mở trong Antigravity, prompt kiểu
"Tôi là tv2, T-003 xong 50%, ghi log…". Agent đọc `AGENTS.md`, sửa `data/*.json`, chạy kiểm tra, commit và push.

**2. Ngay trên web** – bấm nút ở góc dưới thanh bên, chọn mình là ai (và nhập **khoá nhóm** nếu Ben đã bật). Tick, kéo thả Kanban, sửa/tạo task, ghi nhật ký đều lưu qua trạm Apps Script của nhóm, **không cần token GitHub**; `scripts/pull_web_state.py` (workflow 3 giờ/lần) ghi chúng vào repo. Token GitHub (fine-grained, chỉ repo này, *Contents: Read and write*) chỉ còn cần cho nút "Lưu lên web" ở mục Anten thiết kế thực tế.

**Giới hạn bảo vệ:** repo và URL trạm (`data/team.json` → `assistant.proxy`) là công khai. Nếu chưa bật khoá nhóm thì ai có link web đều ghi được (chỉ bị chặn bởi danh sách tên `MEMBERS`, kiểm tra dữ liệu và trần lượt/ngày) và có thể dùng hết 500 câu Gemini/ngày. Khoá nhóm (`TEAM_KEY`, xem [`proxy/README.md`](proxy/README.md)) chặn người lạ ghi và hỏi Gemini, nhưng chỉ là rào chắn thấp: nó nằm trong trình duyệt của thành viên và trong link `?k=…`, lộ link là phải đổi khoá. Đọc trạng thái trên trạm vẫn công khai (dữ liệu này vốn đã công khai trong repo).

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

## Hệ thống thiết kế

Màu, chữ, quy ước biểu đồ, beam và cảnh 3D dùng chung cho web, report, hình và app 3D: `design/` (tài liệu `design/DESIGN.md`, xem trực quan tại `/design/` trên Pages). Nguồn duy nhất là `design/tokens.json`; sửa xong chạy `python3 design/build_tokens.py`.
