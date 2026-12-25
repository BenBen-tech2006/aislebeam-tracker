# Video nguyên lý cứu sóng (`assets/video/aislebeam-cuu-song.mp4`)

Từ 25/12/2026 tab Tổng quan dùng clip thuyết minh `assets/video/aislebeam-thuyet-minh.mp4` (nén 720p từ clip bản 3.1); video nguyên lý này không còn hiện trên web, giữ lại để tham khảo.

Dựng bằng PIL → ffmpeg, lồng tiếng bằng piper (vi_VN-vais1000, length_scale 0,87). Số liệu lấy từ `data/rescue/rescue.json` (mô phỏng cứu sóng); `numbers.json` giữ các số hiển thị trong cảnh.

Chạy trong một thư mục có `vo/` (chứa `tts.py`, `narr.json`) và `rescue.json`, `numbers.json`:

```
pip install piper-tts pillow numpy
python3 make_rescue_clip.py narr                 # ghi vo/narr.json từ kịch bản
python3 vo/tts.py vo/narr.json 0.87              # giọng đọc, ghi vo/dur.json
python3 make_rescue_clip.py still /tmp 12 45 58  # xem thử vài khung
python3 make_rescue_clip.py video out.mp4        # dựng (~1 phút)
```

Cần ffmpeg và model piper `vits-piper-vi_VN-vais1000-medium` (đường dẫn trong `tts.py`). Video 105 s, 1280×720; mọi số liệu là mô phỏng, mạng nền là giả định chưa xác nhận.
