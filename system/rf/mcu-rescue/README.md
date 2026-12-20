# MCU + SP8T cứu sóng (T-016 · AisleBeam5G)

Lõi C99 không phụ thuộc phần cứng cho thuật toán **cứu sóng theo yêu cầu** (mặc định **KHÔNG** phát beam, chỉ bật SP8T khi tracker báo robot mất sóng, nhả khi hồi phục `≥ 6 dB` giữ `1 s` hoặc hết `60 s`, mất tracker `> 5 s` nhả toàn bộ về nghỉ).

## 1. Cấu trúc thư mục
| File | Vai trò |
|---|---|
| `mcu_rescue_flowchart.mmd` / `.svg` / `.png` | Lưu đồ giải thuật đầy đủ 8 nhánh (bảng màu `design/tokens.json`) |
| `gen_rescue_table.py` | Script Python sinh `rescue_table.h` từ `data/rescue/rescue.json` và tự kiểm tra 2.400 ô |
| `rescue_table.h` | Bảng tra `const uint8_t RESCUE_LUT[40][60]` (2,4 KB Flash, `0xFF` = ô trong kệ) |
| `rescue_hal.h` | Lớp HAL (`sp8t_set`, `now_ms`, `log_fn`) + bảng hằng cổng Butler → mã 3 bit SP8T |
| `rescue_core.h` / `rescue_core.c` | Lõi máy trạng thái (`IDLE` ↔ `RESCUING`), lọc `< 3 s`/vị trí cũ, hàng đợi `K=2` dual-pol, `≤ 4 robot/beam`, FIFO, beam hạng 2, timeout `60 s`, watchdog tracker `> 5 s` |
| `test_rescue.c` / `Makefile` | Bộ test C99 chạy trên máy tính (3 sự kiện mẫu, 10 robot đồng thời, mất tracker, lỗi SP8T, ô kệ) |

## 2. Cách build & chạy test trên máy tính
```bash
# 1) Sinh lại bảng tra từ data/rescue/rescue.json (nếu lưới đổi)
python gen_rescue_table.py

# 2) Biên dịch và chạy bộ test C99 (GCC / Clang / MinGW / WSL)
gcc -std=c99 -Wall -Wextra -Werror -O2 rescue_core.c test_rescue.c -lm -o test_rescue
./test_rescue
```

## 3. Cách nối vào firmware STM32 (cho Ben)
1. Copy 4 file `rescue_table.h`, `rescue_hal.h`, `rescue_core.h`, `rescue_core.c` vào project STM32CubeIDE.
2. Cài đặt 2 hàm HAL rồi truyền vào `rescue_core_init(&core, &hal)`:
   - `sp8t_set(ctx, node, pol, code_3bit)`: xuất 3 chân GPIO (`A0, A1, A2`) tới IC SP8T tương ứng; trả `0` nếu OK, `< 0` nếu phát hiện lỗi.
   - `now_ms(ctx)`: trả `HAL_GetTick()`.
3. Khi nhận bản tin `{site}/rescue/alert` (schema đề xuất `system/contracts/schemas/rescue-alert.schema.json`), gọi `rescue_core_on_alert()`; khi có cập nhật SINR gọi `rescue_core_on_sinr()`; gọi `rescue_core_tick()` mỗi `50–100 ms`.

## 4. Bảng ánh xạ 7 beam B → cổng Butler → mã 3 bit SP8T
> **Lưu ý:** Cột **Mã 3 bit SP8T** bên dưới là giá trị tạm theo thứ tự cổng — **chờ Ben chốt khi đo VNA** (sửa duy nhất bảng `RESCUE_BEAM_HW_MAP` và `RESCUE_SP8T_CODE_OFF` trong `rescue_hal.h`).

| `beam_idx` | Góc thực (°) | Cổng Butler v4e | Mã 3 bit SP8T *(tạm, chờ VNA)* |
| :---: | :---: | :---: | :---: |
| `0` | −47,5° | `B6` | `5` (`101`) |
| `1` | −30,0° | `B2` | `1` (`001`) |
| `2` | −14,6° | `B4` | `3` (`011`) |
| `3` | 0,0° | `B8` | `7` (`111`) |
| `4` | +14,6° | `B1` | `0` (`000`) |
| `5` | +30,0° | `B5` | `4` (`100`) |
| `6` | +47,5° | `B3` | `2` (`010`) |
| `OFF` (`0xFF`) | Không phát | `B7` (tải 50 Ω) | `6` (`110`) |

## 5. Ngưỡng cấu hình (bám sát T-016 & `data/rescue/rescue.json`)
- `K = 2` beam đồng thời/nút (dual-pol), `≤ 4` robot/beam, hết chỗ → nút dự phòng → hàng đợi FIFO.
- Bỏ qua robot nếu `eta_exit_s < 3 s` hoặc `pos_age_ms > 3000 ms` *(chờ Ben xác nhận)*.
- Không cải thiện (`SINR < 3 dB`) → thử beam hạng 2.
- Nhả beam khi `SINR ≥ 6 dB` giữ liên tục `1 s`, nhận `RECOVERED`, hoặc hết timeout `60 s`.
- Mất tracker `> 5 s` → nhả hết beam, SP8T về `B7` (tải 50 Ω), quay về `IDLE`.
