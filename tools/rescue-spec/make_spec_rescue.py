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
# --- M2, M3: tham khảo
for i, why, ev in (
    ("M2", "Gain đỉnh beam trong không phải đại lượng quyết định: mô phỏng chỉ nhạy với gain hiệu dụng theo hướng robot (đường bao M11). Bộ A9 + C1 đạt 17,2 dBi, nhưng cả 7 beam có thể kém thêm 4,1 dB mà kết quả vẫn bằng số trong thuyết minh.", "Động 30 AGV × 16 giờ: thêm 0 / 2 / 4 / 6 dB tổn hao lên mọi beam → thời gian mất sóng trong dãy 37,1 / 40,8 / 48,7 / 54,5% (số thuyết minh 49,1%)."),
    ("M3", "Hai beam ngoài ±49° gần như không dùng: bỏ hẳn hai beam này, kết quả cứu sóng tĩnh không đổi.", "Tĩnh: 7 beam và 5 beam đều cứu 95/61% ô mất sóng (≥3/≥6 dB, mô hình gốc). Động: bỏ 2 beam ngoài 37,1% → 38,5% mất sóng, vẫn thấp hơn 49,1%.")):
    o = desc(cr[i]); cr[i].update(weight=0, hard=False, assumed=True)
    cr[i]["source"] = "Chỉ để tham khảo (trọng số 0). " + why
    chg(i, "trọng số 0, không bắt buộc (giữ ngưỡng %s)" % lim(old[i]), why, ev); chg_old[i] = o
# --- M11: đường bao ±40° sau IL
o = desc(cr["M11"])
cr["M11"].update(key="gain_min_40_il_dbi", name="Gain nhỏ nhất của đường bao 7 beam trong |θ| ≤ 40°, cả băng, SAU IL Butler v4e + SMA (pol xấu hơn)", dir="min", limit=8.1, unit="dBi", tol=3, weight=3, hard=True, assumed=True,
                 source="Gain hiệu dụng của mô hình đã cho ra số trong thuyết minh (đường bao ±40°, 11,4 dBi trước hao 6 dB) trừ IL Butler trung bình 3,3 dB = 8,1 dBi. Cứu sóng cần phủ ±40°, ngoài đó không đổi kết quả. Phần hao ngoài Butler (SP8T, cáp, chia) phải ≤ 2,7 dB (M16).")
chg("M11", desc(cr["M11"]) + ", đo SAU IL Butler + SMA", "Phạm vi từ ±58° về ±40°: mô phỏng cứu sóng không cần góc lớn hơn. Ngưỡng 10 → 8,1 dBi: lấy từ chính đường bao của mô hình đã cho số trong thuyết minh, cộng IL Butler thật. Gộp M13 (cũ, sau IL) vào đây.",
    "Cắt gain ngoài ±40° không đổi kết quả; ±30° thì tụt (cứu ≥6 dB 82 → 29%). Đường bao ±40° của mô hình gốc: 11,4 dBi trước hao 6 dB.")
chg_old["M11"] = o
# --- M13 gộp
o13 = desc(cr["M13"]); spec["criteria"] = [c for c in spec["criteria"] if c["id"] != "M13"]
changes.append({"id": "M13", "name": old["M13"]["name"], "old": o13, "new": "bỏ (gộp vào M11)", "why": "M11 mới đã đo sau IL; hai tiêu chí cùng một đại lượng.", "evidence": ""})
# --- M4, M5, M6, M8, M9
def rel(i, changes_kw, newtxt, why, ev, src):
    o = desc(cr[i]); cr[i].update(**changes_kw); cr[i]["source"] = src; chg(i, desc(cr[i]), why, ev); chg_old[i] = o
rel("M4", dict(limit=[10, 26], assumed=True), "", "Mô phỏng không nhạy với độ rộng beam trong khoảng thử 0,7–2,0 lần (9–30°): beam hẹp hơn cũng không hại vì sai số vị trí robot ~2–3 m chưa vượt bề rộng beam ở 15–20 m.",
    "Động: HPBW ×0,7 / ×0,85 / ×1,2 / ×1,5 / ×2,0 → mất sóng 39,4 / 39,0 / 40,9 / 38,4 / 38,2% (số thuyết minh 49,1%). Tĩnh: chỉ ×1,5 trở lên mới tụt cứu ≥6 dB (62%).",
    "Khoảng 10–26° nằm trong dải đã thử (9–30°), không ngoại suy. Tham khảo antenna.json M4 (13–16°).")
rel("M5", dict(weight=0), "", "Điểm giao beam đã nằm trong đường bao nhỏ nhất của M11; không cần chấm hai lần.", "Đường bao M11 lấy đúng chỗ giao hai beam kề nhau.", "Chỉ để tham khảo (trọng số 0): M11 đã gồm điểm giao.")
rel("M6", dict(limit=-7), "", "Sàn sidelobe phẳng cao tới −5 dB so với đỉnh vẫn cho mất sóng 44,7% (< 49,1%); −13 dB là mức thiết kế tham khảo, không phải mức cần để cứu sóng. Giữ −7 dB làm biên cho nhiễu sang cell khác (mô phỏng chỉ tính nhiễu theo cell).",
    "Động, sàn sidelobe −13 / −9 / −5 / −3 dB: 41,0 / 40,8 / 44,7 / 46,2% mất sóng.", "Giá trị −7 dB nằm giữa −9 và −5 dB đã thử. Chưa tính EMC/nhiễu ngoài mô hình.")
rel("M8", dict(limit=6), "", "Mô phỏng chịu được lệch hướng đều tới 8° ở mọi beam (kể cả khi bảng tra MCU không biết độ lệch): sai số vị trí robot ~2–3 m ở 15–20 m đã tương đương 6–8°. Lệch 2° là mức thiết kế, không cần cho cứu sóng.",
    "Động, lệch 2 / 4 / 6 / 8° (bảng tra không biết độ lệch): 37,9 / 38,5 / 37,9 / 39,0% mất sóng; xen kẽ ±8°: 42,8%.", "Giữ ≤ 6° (biên so với 8° đã thử).")
rel("M9", dict(limit=[28, 60]), "", "Mô phỏng không nhạy với độ rộng búp đứng (×0,7–×1,5); độ nghiêng xuống 25° mới nhạy (lệch ±4° tụt cứu ≥6 dB 82 → 73%).",
    "Tĩnh: búp đứng ×0,7 / ×1,2 / ×1,5 → cứu ≥6 dB 80,4 / 81,6 / 81,6%.", "Chưa có số đo HPBW đứng; khoảng 28–60° = ×0,7–×1,5 của ~40°. Nên ghi thêm dung sai độ nghiêng ±4°.")
# --- M16 thông tin
spec["criteria"].append({"id": "M16", "kind": "array", "key": "chain_other_loss_db", "name": "Tổn hao ngoài Butler (SP8T + cáp + bộ chia + đầu nối), cho 1 chuỗi beam", "dir": "max", "limit": 2.7, "unit": "dB", "tol": 2, "weight": 0, "hard": False,
    "source": "Ngân sách hao 6 dB của mô phỏng cứu sóng trừ IL Butler đo 3,3 dB. Chưa có số: chờ T-016 (SP8T + cáp). Chỉ để tham khảo (trọng số 0).", "assumed": True})
changes.append({"id": "M16", "name": "Tổn hao ngoài Butler", "old": "chưa có", "new": "≤ 2,7 dB (tham khảo, chưa có dữ liệu)", "why": "M11 chỉ đúng khi phần SP8T + cáp + chia không quá 2,7 dB; ghi lại làm ngân sách cho T-016.", "evidence": ""})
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
