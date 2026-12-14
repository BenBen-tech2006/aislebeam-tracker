---
description: Đưa kết quả anten HFSS (.aedt) lên mục "Anten thiết kế thực tế" của web, tự chấm % so với spec
---

Dùng khi người dùng gõ `/upanten` hoặc nhờ "up kết quả anten / đưa anten lên web". Thường là Côsin (tv2).

1. `git pull --rebase origin main`.
2. Hỏi (nếu chưa có): đường dẫn file `.aedt`; tên design trong HFSS; đây là **đơn phần tử** (`element`) hay **mảng 2×8** (`array`);
   tên ngắn hiện trên web (vd "Patch v2 khe 6 mm"); có ảnh nào kèm theo không (png/jpg < 1.5 MB, vd trường E, pattern 3D).
   Mảng: hỏi thứ tự cổng nếu không phải 1–8 hàng trên, 9–16 hàng dưới (→ `--columns`).
3. Nhắc người dùng **đóng project đó trong HFSS** (tránh file .lock), rồi chạy thử, chưa ghi gì:
   ```
   py tools/hfss/upload_aedt.py --aedt "<file.aedt>" --design "<design>" --kind <element|array> --title "<tên>" --dry-run
   ```
   Lần đầu có thể mất vài phút (mở AEDT nền, xuất far field 8 beam với mảng).
4. Đọc bảng in ra và tóm tắt cho người dùng: tổng %, kết luận, các tiêu chí chưa đạt (kèm số), tiêu chí "giả định".
   Nếu một đại lượng là `—` (thiếu), xem "Nhật ký bước xuất" để biết lý do:
   - Không tìm thấy ansysedt.exe → hỏi đường dẫn, thêm `--ansysedt "<...>\ansysedt.exe"`.
   - Far field lỗi ở `LastAdaptive` → tần số giải không phải 3.8 GHz; đề nghị thêm `--setup "Setup1 : <sweep>"` với sweep đã bật Save Fields, hoặc đổi Solution Frequency về 3.8 GHz rồi `--solve`.
   - `EditSources` lỗi → thử `--gui`; vẫn lỗi thì `--emit-runner` và hướng dẫn chạy tay (HFSS → Tools → Run Script).
   - Batch không chạy được → xuất tay CSV/Touchstone vào một thư mục rồi dùng `--from-dir` (xem tools/hfss/README.md).
   Không tự sửa số liệu, không bịa giá trị cho chỗ thiếu.
5. Hỏi "Đưa kết quả này lên web không?". Đồng ý thì chạy lại từ thư mục đã xuất (không mở HFSS lần nữa):
   ```
   py tools/hfss/upload_aedt.py --from-dir "<thư mục ab_export_... in ở bước 3>" --kind <element|array> --title "<tên>" [--image "<ảnh>=<chú thích>"]
   ```
   Script tự `git pull --rebase`, commit `data/antenna/real/...` và push lên `main`.
6. Báo link: https://benben-tech2006.github.io/aislebeam-tracker/#antenna?real (web cập nhật sau ~1 phút).
7. Hỏi có muốn ghi nhật ký và cập nhật % T-003 (phần tử) / T-004 (mảng) không; nếu có thì làm theo AGENTS.md (log.json, tasks.json).

Không sửa `data/antenna/real/spec.json` (spec, trọng số, ngưỡng) nếu người dùng không yêu cầu rõ. Không commit file .aedt/.aedtresults.
