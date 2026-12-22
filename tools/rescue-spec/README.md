# tools/rescue-spec: căn cứ mô phỏng cho spec anten "vừa đủ"

Bài toán: anten chỉ cứu robot mất sóng, nên mỗi thông số của mảng 2×8 chỉ cần đủ để kết quả cứu sóng trong thuyết minh (30 AGV: thời gian mất sóng trong dãy 96,4% → 49,4%) không tệ đi.
Thư mục này thử độ nhạy của kết quả đó theo từng thông số (gain, góc quét, beam ngoài, HPBW, lệch hướng, sidelobe, búp đứng, tilt) rồi sinh `data/antenna/real/spec-rescue.json` (spec rút gọn) và `spec-rescue-basis.json` (số mô phỏng).

Chạy lại (cần numpy; ~10 phút trên 4 nhân; kết quả ở `$RESCUE_WORK`, mặc định `/tmp/rescue-spec`):

```bash
export RESCUE_WORK=/tmp/rescue-spec
python3 tools/rescue-spec/prepare.py          # dò tia 3 nút + 3 cell, bản đồ beam lý tưởng, 16 quỹ đạo 30 AGV (~30 s)
python3 tools/rescue-spec/static_sweeps.py    # tĩnh: hao chuỗi, tập beam con, cắt góc, gain phẳng, đường bao
python3 tools/rescue-spec/sens.py             # tĩnh: HPBW, lệch hướng, sidelobe, beam ngoài, hao chung (pattern A9 + C1)
python3 tools/rescue-spec/sens_vertical.py    # tĩnh: búp đứng, tilt
python3 tools/rescue-spec/dyn_sens.py         # động 30 AGV × 16 giờ × 27 biến thể (~6 phút)
python3 tools/rescue-spec/dyn_pointing_uncal.py   # động: lệch hướng khi bảng tra MCU không biết
python3 tools/rescue-spec/make_basis.py       # → data/antenna/real/spec-rescue-basis.json
python3 tools/rescue-spec/make_spec_rescue.py # → data/antenna/real/spec-rescue.json
python3 tools/hfss/add_rescue_metrics.py      # thêm gain_min_40_il_dbi vào result.json, chấm lại, cập nhật index
```

- `sim_core/` là bản sao động cơ cứu sóng (engine.py, rc.py, exp2.py, patch7.py, gen_traj.py) từ `rev-wic/sim/rescue/code`, chỉ đổi đường dẫn. Kênh lấy từ `system/sim-agv` và `ref/sim/rt.py`.
- Pattern 7 beam lấy từ `data/antenna/real/mang-20261221-a9-c1-2x8-7beam/result.json` (cắt φ = 0°, 3,8 GHz, trước IL) cộng hệ số đứng của mô hình gốc; hao chuỗi = IL Butler từng beam + 2,5 dB (SP8T, cáp, chia: GIẢ ĐỊNH, chưa đo).
- Mốc đối chiếu: mô hình gốc (AF lý tưởng, hao 6 dB) cho 49,1% thời gian mất sóng; một thông số "đạt" khi kết quả không tệ hơn mốc này. Hai lần chạy cùng cấu hình lệch ~1–3 điểm %, nên chỉ kết luận khi chênh > 3 điểm.

Kiểm đầu-cuối spec (thêm 21/12 chiều):
```bash
python3 tools/rescue-spec/dyn_spec_check.py       # 10 ca anten × xuyên kệ 6/12/18 × nhiễu cell kề ×2 × giảm nhiễu 10 dB × 12 seed (~8 phút)
python3 tools/rescue-spec/dyn_sidelobe_fleet.py   # bức xạ ngoài búp chính → robot không được cứu
python3 tools/rescue-spec/dyn_shape_fleet.py      # HPBW, lệch hướng → robot không được cứu
python3 tools/rescue-spec/dyn_mcu_policy.py       # chính sách MCU chọn beam (base/power/netben/final/oracle), A9 + C1 ở 9,5 dBi (+ biên hao 1–3 dB), thông lượng 5% xấu nhất cả đội xe (~35 phút, 4 nhân)
RESCUE_RESULT=<result.json> python3 tools/rescue-spec/dyn_g2.py   # M11 thấp nhất vẫn giải được bài toán với một pattern cụ thể (5 mức đường bao mép băng × base/final × 6/12/18 dB, ~25 phút)
```
