#!/usr/bin/env python3
"""Sinh data/antenna/real/spec-rescue.json từ spec-b7.json: giảm spec mảng 2×8 cho vừa đủ bài toán cứu sóng.
Căn cứ từng thay đổi: data/antenna/real/spec-rescue-basis.json (số mô phỏng, do static_sweeps.py / sens.py / dyn_sens.py sinh ra)."""
import copy, json, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REAL = os.path.join(ROOT, "data", "antenna", "real")
spec = json.load(open(os.path.join(REAL, "spec-b7.json"), encoding="utf-8"))
old = {c["id"]: copy.deepcopy(c) for c in spec["criteria"]}
cr = {c["id"]: c for c in spec["criteria"]}

def lim(c):
    return "%s–%s" % tuple(c["limit"]) if c["dir"] == "range" else ("≤ " if c["dir"] == "max" else "≥ ") + str(c["limit"])

changes = []
def chg(i, new_desc, why, ev):
    changes.append({"id": i, "name": cr[i]["name"], "old": None, "new": new_desc, "why": why, "evidence": ev})

def desc(c):
    t = lim(c) + " " + c["unit"] if c.get("unit") else lim(c)
    return t + (", bắt buộc" if c["hard"] else "") + (", trọng số %g" % c["weight"])

# --- M1: chỉ 7 beam
o = desc(cr["M1"])
cr["M1"].update(key="active_s11_butler_db", name="Active S11 xấu nhất của 7 beam Butler trong băng 3,6–4,0 GHz",
                source="Chỉ 7 beam cố định được phát; góc quét tùy ý 0–58° không dùng. Mô phỏng cứu sóng: cắt mọi góc ngoài ±40° không đổi kết quả (spec-rescue-basis.json). Ngưỡng −10 dB giữ nguyên.")
chg("M1", desc(cr["M1"]) + " (đo ở 7 beam, bỏ góc quét tùy ý)", "Hệ thống chỉ dùng 7 beam cố định; góc 54° và 58° (−9,3 và −8,1 dB) không bao giờ được phát. Ngưỡng −10 dB giữ nguyên.", "Cắt toàn bộ gain ngoài ±40°: tỷ lệ ô mất sóng cứu được ≥3/≥6 dB không đổi (100/82%).")
chg_old = {"M1": o}
# --- M2: gain đỉnh 5 beam trong, sau IL, cả băng (giữ hình dạng beam: đường bao một mình không đủ)
o = desc(cr["M2"])
cr["M2"].update(key="gain_peak_inner_il_dbi", name="Gain đỉnh nhỏ nhất của 5 beam trong (0, ±15, ±30°), SAU IL Butler + SMA, cả băng 3,6–4,0 GHz", limit=12.6, unit="dBi", tol=3, weight=2, hard=False, assumed=True,
                source="Đường bao một mình không đủ: beam phẳng, không có đỉnh trên đường bao (đúng 8,1 dBi, sát mức tính từ mô hình gốc), trượt mốc cứu sóng ở 7/9 ca. A9 + C1 ở mép spec có đỉnh 12,6 dBi sau IL và còn biên 2–3 dB ở xuyên kệ 6–12 dB. Chỉ kiểm với hình dạng beam của A9.")
chg("M2", desc(cr["M2"]) + ", đo SAU IL, 5 beam trong", "Đổi từ gain đỉnh beam trong TRƯỚC IL (16,9, bắt buộc) sang SAU IL, cả băng, nới còn 12,6 dBi, không còn bắt buộc. Cần giữ một tiêu chí về đỉnh vì đường bao một mình không bảo đảm hình dạng beam.",
    "Kiểm đầu-cuối: beam phẳng đúng 8,1 dBi trượt mốc +1,4…+9,6 điểm ở 7/9 ca; A9 + C1 ở mép spec đạt mốc ở 8/9 ca.")
chg_old["M2"] = o
# --- M3: tham khảo
o = desc(cr["M3"]); cr["M3"].update(weight=0, hard=False, assumed=True)
cr["M3"]["source"] = "Chỉ để tham khảo (trọng số 0). Hai beam ngoài ±49° gần như không dùng: bỏ hẳn thì kết quả cứu sóng tĩnh không đổi."
chg("M3", "trọng số 0, không bắt buộc (giữ ngưỡng %s)" % lim(old["M3"]), "Hai beam ngoài ±49° gần như không dùng: bỏ hẳn hai beam này, kết quả cứu sóng tĩnh không đổi.", "Tĩnh: 7 beam và 5 beam đều cứu 95/61% ô mất sóng (≥3/≥6 dB, mô hình gốc). Động: bỏ 2 beam ngoài 37,1% → 38,5% mất sóng, vẫn thấp hơn 49,1%.")
chg_old["M3"] = o
# --- M11: đường bao ±40° sau IL
o = desc(cr["M11"])
cr["M11"].update(key="gain_min_40_il_dbi", name="Gain nhỏ nhất của đường bao 7 beam trong |θ| ≤ 40°, cả băng, SAU IL Butler v4e + SMA (pol xấu hơn)", dir="min", limit=6.5, unit="dBi", tol=3, weight=3, hard=True, assumed=True,
                 source="Ben chọn 6,5 dBi (22/12), ở mép băng, ±40°, sau IL Butler + SMA. Căn cứ dyn_g2 (mảng FR4 g2, 12 seed × 30 AGV, hao ngoài Butler 2,7 dB): hạ đều đường bao thì mất sóng trong vùng cắt mốc tại ≈5,8 dBi (xuyên kệ 6 dB) và ≈5,4 dBi (12 dB); 6,5 = điểm cắt xấu nhất + khoảng 0,7 dB cho nhiễu mô phỏng. Thông lượng 5% xấu nhất ở 6 và 12 dB không phụ thuộc M11 (vẫn 4,4–4,6 Mbps ở 3,6 dBi). Chỉ đúng khi phần SP8T + cáp + chia ≤ 2,7 dB (M17, chưa đo); hao thật cao hơn thì biên giảm đúng bấy nhiêu dB. Cứu sóng cần phủ ±40°, ngoài đó không đổi kết quả.")
chg("M11", desc(cr["M11"]) + ", đo SAU IL Butler + SMA", "Phạm vi từ ±58° về ±40°: mô phỏng cứu sóng không cần góc lớn hơn. Ngưỡng 10 → 8,1 (Ben chọn 21/12) → 9,5 (21/12) → 6,5 dBi (Ben chọn 22/12, sau khi mảng chuyển sang FR4): mức thấp nhất còn cứu sóng tốt hơn mốc là ≈5,8 dBi ở mép băng, cộng 0,7 dB biên nhiễu mô phỏng. Gộp M13 (cũ, sau IL) vào đây.",
    "Cắt gain ngoài ±40° không đổi kết quả; ±30° thì tụt (cứu ≥6 dB 82 → 29%). Đường bao ±40° của mô hình gốc: 11,4 dBi trước hao 6 dB.")
chg_old["M11"] = o
# --- M13 gộp
o13 = desc(cr["M13"]); spec["criteria"] = [c for c in spec["criteria"] if c["id"] != "M13"]
changes.append({"id": "M13", "name": old["M13"]["name"], "old": o13, "new": "bỏ (gộp vào M11)", "why": "M11 mới đã đo sau IL; hai tiêu chí cùng một đại lượng.", "evidence": ""})
# --- M4, M5, M6, M8, M9
def rel(i, changes_kw, newtxt, why, ev, src):
    o = desc(cr[i]); cr[i].update(**changes_kw); cr[i]["source"] = src; chg(i, desc(cr[i]), why, ev); chg_old[i] = o
rel("M4", dict(limit=[10, 20], assumed=True), "", "Beam hẹp hơn không hại (thử tới ×0,7) vì sai số vị trí robot ~2–3 m chưa vượt bề rộng beam ở 15–20 m. Beam rộng hơn ×1,5 (~21°) bắt đầu làm tệ robot không được cứu (dưới 5 Mbps: 10,4 → 12,5% thời gian ở xuyên kệ 12 dB), nên chặn trên 20°.",
    "Động: HPBW ×0,7 / ×0,85 / ×1,2 / ×1,5 / ×2,0 → mất sóng 39,4 / 39,0 / 40,9 / 38,4 / 38,2% (số thuyết minh 49,1%). Tĩnh: chỉ ×1,5 trở lên mới tụt cứu ≥6 dB (62%).",
    "Khoảng 10–20° nằm trong dải đã thử (9–30°). Tham khảo antenna.json M4 (13–16°).")
rel("M8", dict(limit=6), "", "Mô phỏng chịu được lệch hướng đều tới 8° ở mọi beam (kể cả khi bảng tra MCU không biết độ lệch): sai số vị trí robot ~2–3 m ở 15–20 m đã tương đương 6–8°. Lệch 2° là mức thiết kế, không cần cho cứu sóng.",
    "Động, lệch 2 / 4 / 6 / 8° (bảng tra không biết độ lệch): 37,9 / 38,5 / 37,9 / 39,0% mất sóng; xen kẽ ±8°: 42,8%.", "Giữ ≤ 6° (biên so với 8° đã thử).")
rel("M9", dict(limit=[28, 60]), "", "Mô phỏng không nhạy với độ rộng búp đứng (×0,7–×1,5); độ nghiêng xuống 25° mới nhạy (lệch ±4° tụt cứu ≥6 dB 82 → 73%).",
    "Tĩnh: búp đứng ×0,7 / ×1,2 / ×1,5 → cứu ≥6 dB 80,4 / 81,6 / 81,6%.", "Chưa có số đo HPBW đứng; khoảng 28–60° = ×0,7–×1,5 của ~40°. Nên ghi thêm dung sai độ nghiêng ±4°.")
# --- M17 thông tin
spec["criteria"].append({"id": "M17", "kind": "array", "key": "chain_other_loss_db", "name": "Tổn hao ngoài Butler (SP8T + cáp + bộ chia + đầu nối), cho 1 chuỗi beam", "dir": "max", "limit": 2.7, "unit": "dB", "tol": 2, "weight": 0, "hard": False,
    "source": "Ngân sách hao 6 dB của mô phỏng cứu sóng trừ IL Butler đo 3,3 dB. Chưa có số: chờ T-016 (SP8T + cáp). Chỉ để tham khảo (trọng số 0).", "assumed": True})
changes.append({"id": "M17", "name": "Tổn hao ngoài Butler", "old": "chưa có", "new": "≤ 2,7 dB (tham khảo, chưa có dữ liệu)", "why": "M11 chỉ đúng khi phần SP8T + cáp + chia không quá 2,7 dB; ghi lại làm ngân sách cho T-016.", "evidence": ""})
# --- M18 mục tiêu hệ thống: thông lượng 5% xấu nhất của cả đội xe
spec["criteria"].append({"id": "M18", "kind": "array", "key": "fleet_tp_p5_mbps", "name": "Thông lượng 5% xấu nhất của cả đội 30 AGV, xuyên kệ 12 dB, kèm chính sách MCU chọn beam (mô phỏng)", "dir": "min", "limit": 4.0, "unit": "Mbps", "tol": 2, "weight": 2, "hard": False,
    "source": "Mục tiêu hệ thống: Ben đổi 21/12 từ 5 xuống 4 Mbps (video 1080p ≈ 4 Mbps, vẫn ổn cho 5G). Số đo là mô phỏng 12 seed × 30 AGV với A9 + C1 ở 9,5 dBi và chính sách MCU 'final' (chờ 5 s, chỉ bật khi lợi ròng > 0, giảm công suất vừa đủ). Không có mảng, đội xe đạt 4,67 Mbps; chính sách cứu mặc định chỉ đạt 1,6.", "assumed": True})
spec["system_target"] = {"fleet_tp_p5_mbps": 4.0, "old": 5.0, "set_by": "Ben 21/12", "why": "Video 1080p khoảng 4 Mbps; mô hình gốc không đạt 5 Mbps (4,0 ở 12 dB) và ngay cả khi không có mảng đội xe chỉ đạt ≈4,5–4,7 Mbps ở 5% xấu nhất."}
changes.append({"id": "M18", "name": "Thông lượng 5% xấu nhất của cả đội xe", "old": "≥ 5 Mbps (yêu cầu hệ thống S3, chưa có trong spec mảng)", "new": "≥ 4 Mbps, xuyên kệ 12 dB, cần chính sách MCU 'final' (tham khảo, trọng số 2, không bắt buộc)",
    "why": "Ben chốt 4 Mbps (21/12). Với 5 Mbps không chính sách nào thực hiện được đạt (tốt nhất 3,2 Mbps ở 12 dB; không có mảng 4,7). Với 4 Mbps, A9 + C1 ở 9,5 dBi đạt 4,5 / 4,45 / 3,85 Mbps ở xuyên kệ 6 / 12 / 18 dB.",
    "evidence": "Chính sách cứu mặc định chỉ 3,1 / 1,6 / 0,5 Mbps; 'final' thêm hao đều 1–3 dB vẫn 4,4–4,5 Mbps ở 6 và 12 dB. Cận trên không nhiễu robot khác: 4,9 / 5,4 / 6,2. Chi tiết: spec-rescue-basis.json (chinh_sach_mcu_chon_beam)."})
for c in changes:
    if c["old"] is None: c["old"] = chg_old.get(c["id"], "")
spec["version"] = 2
spec["updated"] = "2026-12-21"
spec["parent"] = "spec-b7.json"
spec["note"] = ("Spec mảng 2×8 7 beam B GIẢM cho vừa đủ bài toán cứu sóng (21/12). Phần tử đơn và ngưỡng kết luận giữ như spec-b7.json. "
                "Mỗi thay đổi so với spec-b7.json nằm ở danh sách changes, có lý do và số mô phỏng; số mô phỏng đầy đủ ở spec-rescue-basis.json. "
                "Mức đối chiếu: số trong thuyết minh (30 AGV, thời gian mất sóng trong dãy 96,4% → 49,4%; ô mất sóng cứu được ≥3 dB 92%, ≥6 dB 58%). Tiêu chí 'assumed' là giả định chưa chốt.")
spec["changes"] = changes
json.dump(spec, open(os.path.join(REAL, "spec-rescue.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
open(os.path.join(REAL, "spec-rescue.json"), "a").write("\n")
print(len(changes), "thay đổi")
