#!/usr/bin/env python3
"""Gộp các file kết quả (static_basis, sens_static, sens_vertical, dyn_sens, dyn_pointing_uncal trong RESCUE_WORK) thành data/antenna/real/spec-rescue-basis.json."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
WORK = os.environ.get("RESCUE_WORK", "/tmp/rescue-spec")
ld = lambda n: json.load(open(os.path.join(WORK, n), encoding="utf-8"))
out = {
    "schema": "aislebeam-spec-basis/1", "date": "2026-12-21",
    "muc_dich": "Căn cứ mô phỏng cho spec-rescue.json: anten chỉ cần đủ để cứu robot mất sóng, nên mỗi thông số anten được thử độ nhạy của kết quả cứu sóng.",
    "mo_hinh": "rev-wic/sim/rescue (ray tracing ảnh gương, 3 cell trần omni, 3 nút AisleBeam trên tường, 7 beam B, 30 AGV, cấu hình mặc định K=2, gộp ≤4 robot/beam, dự phòng nút/beam). Chạy lại bằng tools/rescue-spec/ (README).",
    "moc_doi_chieu": {"dong_30AGV_thoi_gian_mat_song_trong_day_pct": {"nen": 96.9, "mo_hinh_goc_hao6dB": 49.1}, "tinh_o_mat_song_cuu_duoc_ge3_pct": 95.2, "tinh_o_mat_song_cuu_duoc_ge6_pct": 61.2,
                      "ghi_chu": "Số thuyết minh: 96,4% → 49,4% (8 seed); chạy lại 16 seed ở đây: 96,9% → 49,1%. Tĩnh 0,5 m: ≥3 dB 95%, ≥6 dB 61% (thuyết minh 92%/58% ở lưới 1 m). Một thông số 'đạt' khi kết quả không tệ hơn mốc này."},
    "gia_dinh_moi_them": {"hao_ngoai_Butler_dB": 2.5, "ghi_chu": "SP8T + cáp + bộ chia, chưa có số đo (T-016). Dùng 2,5 dB khi dựng mô hình A9 + C1; ngân sách 6 dB của mô hình gốc trừ IL Butler 3,3 dB cho 2,7 dB (dùng trong M17/M11). Pattern A9 + C1 lấy cắt φ = 0° ở 3,8 GHz trước IL, thêm hệ số đứng của mô hình gốc; IL từng beam lấy từ result.json."},
    "tinh": ld("static_basis.json"), "tinh_do_nhay": ld("sens_static.json"), "tinh_do_nhay_dung_tilt": ld("sens_vertical.json"),
    "dong_30AGV_16seed": ld("dyn_sens.json"), "dong_lech_huong_bang_tra_khong_biet": ld("dyn_pointing_uncal.json"),
    "kiem_dau_cuoi_spec_12seed": ld("dyn_spec_check.json"), "kiem_buc_xa_ngoai_bup_nhieu_robot_khong_cuu": ld("dyn_sidelobe_fleet.json"), "chinh_sach_mcu_chon_beam_12seed_A9C1_9.5dBi": ld("dyn_mcu_policy.json"), "mang_FR4_g2_muc_M11_thap_nhat_12seed": ld("dyn_g2.json"), "kiem_hpbw_lech_huong_nhieu_robot_khong_cuu": ld("dyn_shape_fleet.json"),
    "ghi_chu_pattern": "Các phép thử tĩnh, độ nhạy, kiểm đầu-cuối và bức xạ ngoài búp chạy với pattern A9 + C1 bản trước PR #36 (đường bao ±40° 9,51 dBi, SLL −11,0 dB). Chính sách MCU (chinh_sach_mcu_chon_beam) chạy lại 22/12 với pattern mới (9,29 dBi f0, SLL −10,1 dB, đưa về 9,5 dBi f0); phần ideal giữ nguyên vì không phụ thuộc pattern.", "kiem_dau_cuoi_chu_giai": "ideal = mốc cùng điều kiện; A9C1_f0 = A9 + C1 tại 3,8 GHz; A9C1_mep_bang = trừ 1,2 dB (3,6 GHz); sat_spec+k = thiết kế sát spec ở mép băng (đường bao cả băng đúng 8,1 dBi) thêm k dB hao; beam_phang = beam phẳng đúng 8,1 dBi (ca xấu nhất hình dạng). Tất cả hao ngoài Butler 2,7 dB. mat_song: % thời gian SINR<3 dB ở vùng mất sóng nền; tp_p5: thông lượng 5% xấu nhất của MỌI robot (Mbps, ~10 robot/cell); duoi5mbps_pct: % thời gian robot dưới 5 Mbps (nen = không cứu). Điều kiện: xuyen_ke_<dB>dB, nhieu_x<hệ số nhiễu cell kề>, giamnhieu_<dB>.",
    "dong_chu_giai": {"nen": "% thời gian SINR<3 dB của robot ở vùng mất sóng nền, không cứu", "mat_song": "% thời gian SINR<3 dB sau khi cứu (càng thấp càng tốt)", "duoi6": "% thời gian SINR<6 dB sau khi cứu",
                      "khoa": "ideal = mô hình gốc (AF lý tưởng, hao 6 dB); mặc định = pattern A9 + C1, hao IL Butler từng beam + 2,5 dB; drop = tắt beam; stretch = co/giãn HPBW bảo toàn năng lượng; point = lệch hướng (độ), alt = xen kẽ dấu; sll = sàn sidelobe so với đỉnh (dB); outer = thêm hao beam ±49° (dB); extra = thêm hao mọi beam (dB)"},
    "gioi_han": ["Mô phỏng ray tracing giản lược, chưa đo; kết quả phụ thuộc giả định mạng nền 3 cell trần omni và ngưỡng 3/6 dB.", "Chưa mô hình phân cực (nên M12 cách ly 2 pol, XPD không có căn cứ từ mô phỏng).", "Nhiễu của sidelobe chỉ tính theo cell; chưa tính EMC với nhà mạng.", "Hai lần chạy cùng cấu hình lệch nhau ~1–3 điểm % ở số động (xem cột seed lẻ/chẵn), nên chỉ kết luận khi chênh > 3 điểm."],
}
json.dump(out, open(os.path.join(ROOT, "data", "antenna", "real", "spec-rescue-basis.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ok")
