# AGENTS.md – hướng dẫn cho AI agent (Antigravity, Claude, Copilot…)

Repo này là **bảng theo dõi tiến độ** của nhóm AisleBeam5G (REV WIC 2026).
Web tĩnh (GitHub Pages) chỉ đọc 3 file JSON trong `data/`. Muốn cập nhật tiến độ = sửa các file này rồi commit + push lên `main`.

## Quy trình bắt buộc mỗi lần cập nhật

1. `git pull --rebase origin main` **trước khi sửa** (3 người cùng sửa, tránh conflict).
2. Sửa `data/tasks.json` và/hoặc thêm dòng vào `data/log.json` theo schema bên dưới.
3. Chạy `python scripts/validate.py` → phải in `OK`.
4. Commit với message dạng `T-003: doing 40% – xong mô hình phần tử` hoặc `log: <tên> – <tóm tắt>`.
5. `git push origin main`. Nếu bị từ chối → `git pull --rebase` rồi push lại. Không dùng `--force`.

Web tự cập nhật sau ~1 phút.

## Thành viên (`data/team.json`)

`members[].id` là khoá dùng trong task/log: `ben`, `tv2`, `tv3`. Khi người dùng nói "tôi", hỏi họ là ai nếu chưa rõ, hoặc đọc `git config user.name` để đoán và xác nhận lại.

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
  "updated": "2026-12-08"      // ngày sửa gần nhất, YYYY-MM-DD
}
```

Quy tắc:
- Chỉ sửa các trường cần đổi; giữ nguyên thứ tự và các task khác.
- Luôn cập nhật `updated` = hôm nay khi sửa một task.
- Đổi sang `blocked` thì ghi lý do vào `log.json`.
- Không xoá task đã `done`; để nguyên làm lịch sử.

## Schema nhật ký (`data/log.json` – mảng, **mới nhất ở đầu**)

```json
{ "date": "2026-12-09", "member": "tv3", "task": "T-005", "text": "Đã làm gì · vướng gì · bước tiếp theo" }
```

`task` để `""` nếu là cập nhật chung. Mỗi người nên có ít nhất 1 dòng/ngày làm việc.

## Prompt mẫu cho người dùng

- "Tôi là tv2. Đánh dấu T-003 đang làm 50%, ghi log: đã ra S11 dưới -10 dB từ 3.55 đến 4.05 GHz, mai làm cách ly port."
- "Tạo task mới cho tv3: đặt mua IC phase shifter, hạn 15/12, ưu tiên cao, phụ thuộc T-005."
- "Tóm tắt hôm nay ai đang làm gì và task nào trễ hạn." (chỉ đọc, không commit)

## Không được làm

- Không sửa `index.html`, `assets/`, `scripts/` trừ khi người dùng yêu cầu rõ là sửa giao diện.
- Không commit file mô phỏng nặng (.aedt, .hfssresults…) vào repo này.
- Không đưa token/mật khẩu vào bất kỳ file nào.
