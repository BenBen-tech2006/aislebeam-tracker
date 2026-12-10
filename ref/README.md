# Tài liệu tham chiếu (bản v7, 09/12/2026)

Đọc, không sửa khi cập nhật tiến độ. Nguồn gốc nằm ở thư mục dự án của Ben; bản ở đây để cả nhóm (và app mô phỏng T-015) dùng chung.

- **Báo cáo v7:** [`report-v7/report7.html`](report-v7/report7.html) – xem online: https://benben-tech2006.github.io/aislebeam-tracker/ref/report-v7/report7.html
  Thông số kho, kệ, vị trí 3 nút, 8 beam Butler, ngân sách suy hao, kết quả so sánh.
- **Code ray tracing + Monte Carlo:** [`sim/`](sim/) (Python 3, numpy, matplotlib)

## Chạy lại mô phỏng

```bash
cd ref/sim
python rt.py        # dò tia kho 60×40×10 m -> rt.pkl (vài phút)
python ana.py       # nạp rt.pkl, hàm suy hao/gain dùng chung
python sim7.py      # kết quả v7: 3 cell trần vs 3 AisleBeam vs 4 cell trần, xuyên kệ 8/12/18 dB -> sim7.pkl
python sim6.py      # Monte Carlo 10/20/30 AGV: 3 cell trần vs 3 AisleBeam đồng bộ
python figs7a.py && python figs7b.py   # vẽ lại hình vào ../report-v7/
```

Các file `sim2–5.py`, `figs2.py`, `sll_options.py` là bước trung gian/so sánh phương án (v5–v6, MQTT, phase shifter, taper SLL).
`*.pkl` sinh ra khi chạy, không commit.

**Lưu ý:** code hiện tính mảng **biên độ đều** và suy hao mạch 4.5 dB. Phương án B (π-pad taper, ~5.4 dB) sẽ được cập nhật trong T-014.

## Gợi ý cho app mô phỏng (T-015)

- Toạ độ: kệ `x0 = 4, 8.5, …` (bước 4.5 m), rộng 1.2 m, `y = 5…33 m`, cao 8 m (`rt.py`). Nút AisleBeam `x = 11.35 / 29.35 / 47.35 m`, `y = 0.3 m`, cao 9.5 m, chúc 25° (`sim7.py`).
- Pattern mảng: hàm `g_arr()` trong `sim7.py`; 8 hướng beam: `BT_SIN`.
- SINR theo lưới 0.5 m: chạy `sim7.py` rồi xuất `OUT['W3maps']` / `OUT[('W3',12)]` ra JSON để app tra cứu, thay vì tính lại trong trình duyệt.
