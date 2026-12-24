# tools/cell-compare: AisleBeam so với thêm cell trần

Kết quả và cách đọc: `SO_SANH_AISLEBEAM_VS_CELL_TRAN.md`. Mô phỏng, không phải đo đạc.

Chạy lại (cần numpy; engine cứu sóng ở nhánh claude/project-thread-yiktk0, thư mục tools/rescue-spec; sửa `YK` trong common.py cho đúng đường dẫn):

```bash
export RESCUE_WORK=/tmp/rescue-spec PATTERN_ZIP=<pattern_g2_butler-v9g07.zip>
python3 tools/rescue-spec/prepare.py        # dò tia, quỹ đạo
python3 tools/cell-compare/cand.py          # dò tia 36 vị trí cell ứng viên
python3 tools/cell-compare/static_layout.py # chọn vị trí tĩnh
python3 tools/cell-compare/cmp_run.py all 6,12,18 12 out.json   # 14 phương án × 3 mức xuyên kệ × 12 seed (~45 phút, 4 nhân)
NAGV=10 python3 tools/cell-compare/cmp_run.py 3cell,3cell+3node,3cell+1node_x29,3cell+cell@15.85,4cell_deu,4cell_toi_uu 6,12,18 12 n10.json
```
`engine_cmp.py` là bản của `tools/rescue-spec/sim_core/engine.py` cho phép số cell tùy ý và chọn tập node (cfg `nodes`), có ghi `srv` để tính thông lượng theo tải.
