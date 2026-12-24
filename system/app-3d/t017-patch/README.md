# T-017: bản vá app 3D (24/12/2026)

Khang hết token nên phần T-017 được làm tiếp trên bản sao của repo `tk5309078-lgtm/aislebeam-3d-sim` (main = `e7b3295`, commit "Merge feat/t017-pattern-that"). Không có quyền ghi vào repo đó nên bản vá ở đây, **chưa vào app của Khang**.

Nội dung: 2 commit.
1. `0001-pattern-chot-g2-butler-v9g07.patch`: thay pattern tạm `TAM-g2-v4e` bằng pattern chốt g2 + Butler v9-g07 (sau-IL/trước-IL), `rescue.json` mới, đổi tên định danh/chữ "tạm" thành "chốt (mô phỏng)", đỉnh 7 beam −48…+49°, `lossBeforeButlerDb` 5,8 dB.
2. `0002-preempt-engine-harness.patch`: chính sách `preempt` mặc định (bật trước ~4 s, chỉ khi lợi ròng > 0 và ở trong vùng ≥ 10 s), engine khớp Python, UI chọn chính sách và robot "SẴN SÀNG" màu tím, `scripts/engine_harness.mjs`, `scripts/check_pattern.mjs` (thay `t017_benchmark.mjs` cũ), `docs/T-017-ket-qua.md` viết lại.

`aislebeam-3d-sim-t017.bundle` là cùng 2 commit dạng git bundle. Ảnh `app-kho-cuu-song-preempt.png` là app sau khi áp bản vá (kịch bản Kho cứu sóng, chính sách mặc định). Hai file `doi-chieu-python-*.json` là số Python 4 seed không fading dùng ở bảng đối chiếu.

## Khang (hoặc người có quyền ghi repo app) áp bản vá
```
git clone https://github.com/tk5309078-lgtm/aislebeam-3d-sim && cd aislebeam-3d-sim
git checkout -b feat/t017-final
# lấy 2 file .patch từ thư mục này (raw.githubusercontent.com/BenBen-tech2006/aislebeam-tracker/main/system/app-3d/t017-patch/...)
git am 0001-pattern-chot-g2-butler-v9g07.patch 0002-preempt-engine-harness.patch
npm ci && npm run build
git push -u origin feat/t017-final     # rồi merge vào main: workflow deploy.yml tự đưa lên GitHub Pages
```
Nếu `main` của Khang đã có commit mới sau `e7b3295` và `git am` báo xung đột: `git am --3way`, hoặc `git fetch aislebeam-3d-sim-t017.bundle feat/t017-final` rồi cherry-pick 2 commit.
Bản exe: sau khi merge, chạy workflow "Build Windows Portable EXE & Publish Release" (Actions, nút Run workflow) hoặc `git tag v0.t017 && git push --tags`.

## Việc còn lại sau khi áp (người, không phải code)
1. Mở web Pages, chọn *Kho cứu sóng*, để chạy ~30 s, quay clip 30–60 s (chính sách mặc định "Bật trước 4 s", robot tím SẴN SÀNG rồi chuyển sang cứu).
2. Tick T-017 trên web tracker và ghi nhật ký theo `AGENTS.md` (đính link commit + clip).

## Kiểm lại số
`python3 tools/app-pattern/export_channel_for_harness.py <pattern_zip> <thu_muc>` (cần `RESCUE_WORK` đã chạy `tools/rescue-spec/prepare.py`) rồi ở repo app: `node scripts/engine_harness.mjs <thu_muc> 12 preempt 1,2,3,4`. Số đối chiếu và giới hạn nằm trong `docs/T-017-ket-qua.md` của app. Lưu ý: engine Python có chính sách bật trước (`engine_preempt.py`, `dyn_preempt.py`) hiện ở `rev-wic/sim/rescue/code/`, chưa vào `tools/rescue-spec/` của repo này.
