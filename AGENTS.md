# AGENTS.md – hướng dẫn cho AI agent (Antigravity, Claude, Copilot…)

Repo này là **bảng theo dõi tiến độ** của nhóm AisleBeam5G (REV WIC 2026).
Web tĩnh (GitHub Pages) chỉ đọc 3 file JSON trong `data/`. Muốn cập nhật tiến độ = sửa các file này rồi commit + push lên `main`.

## Quy trình bắt buộc mỗi lần cập nhật

1. `git pull --rebase origin main` **trước khi sửa** (3 người cùng sửa, tránh conflict).
2. Sửa `data/tasks.json` và/hoặc thêm dòng vào `data/log.json` theo schema bên dưới.
3. Chạy `python scripts/validate.py` (Windows có thể là `py scripts/validate.py`) → phải in `OK`. Nếu máy chưa có Python thì bỏ qua bước này, GitHub Actions sẽ kiểm tra sau khi push; khi đó tự soát kỹ JSON hợp lệ.
4. Commit với message dạng `T-003: doing 40% – xong mô hình phần tử` hoặc `log: <tên> – <tóm tắt>`.
5. `git push origin main`. Nếu bị từ chối → `git pull --rebase` rồi push lại. Không dùng `--force`.

Web tự cập nhật sau ~1 phút.

## Thành viên (`data/team.json`)

`members[].id` là khoá dùng trong task/log:

| id | Tên | Phụ trách chính |
|----|-----|-----------------|
| `ben` | Ben | trưởng nhóm, hệ thống, thuyết minh |
| `tv2` | Phúc Khang | HFSS phần tử/mảng, video |
| `tv3` | Côsin | mạch sau anten (phase shifter, MCU), ngân sách |

Khi người dùng nói "tôi", xác định họ là ai theo thứ tự: họ tự xưng tên → `git config user.name` → hỏi lại. Luôn ghi `owner`/`member` bằng **id**, không ghi tên.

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
