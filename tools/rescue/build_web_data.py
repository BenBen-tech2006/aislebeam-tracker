#!/usr/bin/env python3
"""Đổi đầu ra mô phỏng cứu sóng (rev-wic/sim/rescue/) sang data/rescue/rescue.json cho web (assets/rescue.js).
Chạy:  python tools/rescue/build_web_data.py --grid rescue_grid.json [--summary rescue_summary.json] [--out data/rescue/rescue.json]
(bản anten chốt 23/12: --grid rescue_grid_v9g07.json --summary rescue_summary_v9g07.json [--preempt rescue_summary_preempt.json cho chính sách bật trước 4 s]; kệ, nút, cell, vùng mất sóng lấy lại từ --out hiện có)
Số đội xe hiện hành (25/12): thêm --handover dyn_handover.json.
Không tự bịa số: thứ gì không có trong file nguồn thì bỏ trống và web hiện "chờ số liệu"."""
import argparse, json, math
from pathlib import Path

# Nhãn góc danh định của 7 beam phương án B (Ben chốt 17/12): 0, ±15, ±30, ±49° tại 3,8 GHz; góc vẽ dùng đỉnh thực trên pattern
NOMINAL = [-49, -30, -15, 0, 15, 30, 49]
# Cổng Butler v4e theo thứ tự góc tăng (B7 nối tải 50 Ω)
BUTLER_PORT = ["B2", "B6", "B4", "B8", "B1", "B5", "B3"]

def flat(rows, nd=1):
    out = []
    for r in rows:
        out += [None if v is None else round(float(v), nd) for v in r]
    return out

def pct(x, nd=1): return f"{x:.{nd}f}".replace(".", ",") + "%"
def num(x, nd=1): return f"{x:.{nd}f}".replace(".", ",")

def from_summary(s, events_path):
    gd = s["gia_dinh"]; tl = gd["tracker_va_tre"]["chuoi_tre_s"]
    r12 = s["vi_tri_cuu_duoc"]["tinh_tong"]["xuyen_ke_12dB"]; ev = s["su_kien_dong"]; rz = s["thoi_gian_roi_vung"]["vung"]
    z1 = rz[0]; nk = s["chinh_sach_beam_mac_dinh"]["so_sanh"]
    out = {}
    out["assumptions"] = {"v_agv_mps": 1.5, "tre_tong_s": tl["tong_dung_trong_mo_phong"], "xuyen_ke_db": gd["xuyen_ke_db"],
                          "mang_nen": gd["mang_nen"], "nguong": gd["nguong"], "ghi_chu": "Mô phỏng ray tracing; các giả định (mạng nền, trễ, tốc độ, ngưỡng) chưa xác nhận.",
                          "note": "Kết quả là mô phỏng ray tracing với giả định mạng nền 3 cell trần; chưa đo thực tế."}
    out["timing"] = {"detect_s": round(tl["phat_hien_mat_ket_noi"] + tl["tracker_dinh_vi_va_bao"], 3), "mcu_s": round(tl["MCU_tra_bang_va_lap_lich"] + tl["SP8T_chuyen_cong"], 3),
                     "reattach_s": 0, "chi_tiet": tl}
    out["zones"] = [{"x0": z["x_min"], "x1": z["x_max"], "y0": z["y_min"], "y1": z["y_max"], "label": f"Dải {z['dai']}: ở lại ~{z['thoi_gian_roi_vung_s']['p50']:.0f} s"}
                    for z in rz if z["vung"] == "trong_day"]
    out["kpis"] = [
        {"v": pct(r12["o_mat_song_pct"]), "l": "ô trong dãy kệ mất sóng (SINR < 3 dB), gom thành 2 dải giữa các cell"},
        {"v": pct(r12["cuu_duoc_3dB_pct_cua_o_mat_song"]), "l": f"ô mất sóng lên ≥ 3 dB sau khi beam (≥ 6 dB: {pct(r12['cuu_duoc_6dB_pct_cua_o_mat_song'])})"},
        {"v": f"{pct(s['do_nhay_so_robot']['30_AGV | khong_cuu']['trong_day_mat_song_pct'])} → {pct(s['do_nhay_so_robot']['30_AGV | co_cuu']['trong_day_mat_song_pct'])}", "l": "thời gian SINR < 3 dB trong dãy kệ (30 AGV), không cứu → có cứu"},
        {"v": f"{num(z1['thoi_gian_roi_vung_s']['p50'], 0)} s", "l": f"robot ở lại vùng mất sóng trong dãy (trung vị; p95 {num(z1['thoi_gian_roi_vung_s']['p95'], 0)} s)"},
    ]
    t = []
    t.append({"title": "Sai số vị trí (tracker cũ 0–1 s, robot 1,5 m/s)", "note": "Tỉ lệ ô mất sóng được cứu, xuyên kệ 12 dB.", "head": ["Sai số", "≥ 3 dB", "≥ 6 dB", "≥ 10 dB"],
              "rows": [[f"{k} m", pct(v["ti_le_ge3"]), pct(v["ti_le_ge6"]), pct(v["ti_le_ge10"])] for k, v in s["vi_tri_cuu_duoc"]["do_nhay_sai_so_vi_tri"]["xuyen_ke_12dB"].items()]})
    pw = s["vi_tri_cuu_duoc"]["do_nhay_cong_suat_va_giam_nhieu_xuyen_ke_12dB"]
    rows = []
    for k, v in pw.items():
        p_ = k.split("_")[3]; n_ = k.split("_")[-1]
        rows.append([f"{p_.replace('dB','')} dB", n_.replace("dB", "") + " dB", num(v["sinr_median"]), pct(v["ge3"], 0), pct(v["ge6"], 0), pct(v["ge10"], 0)])
    t.append({"title": "Công suất nút và giảm nhiễu giữa cell", "note": "Hai hướng nâng cấp có thể đưa tỉ lệ cứu lên 100%.", "head": ["Công suất nút", "Giảm nhiễu", "SINR trung vị (dB)", "≥ 3 dB", "≥ 6 dB", "≥ 10 dB"], "rows": rows})
    q = s["hang_doi_nhieu_robot"]
    nat = q["tinh_trang_tu_nhien"]["so_robot_mat_song_dong_thoi"]
    kq = q["ket_qua"]; names = {"co_ban (1 beam/nút, FIFO)": "1 beam/nút, xếp hàng", "dual_pol (2 beam/nút)": "dual-pol (2 beam/nút)", "ket_hop (dual-pol+gộp+dự phòng)": "dual-pol + gộp ≤ 4 robot/beam + dự phòng"}
    rows = [[names[c]] + [num(kq[c][n]["cho_tb_s"]) + " s" for n in ("2", "4", "10")] for c in names]
    t.append({"title": "Nhiều robot mất sóng cùng lúc: thời gian chờ beam trung bình", "note": f"Thử nghiệm N robot cùng mất sóng một lúc. Với 30 AGV thật: trung bình {num(nat['30_AGV']['trung_binh'])} robot mất sóng đồng thời (p95 {nat['30_AGV']['p95']}).",
              "head": ["Cách xử lý", "2 robot", "4 robot", "10 robot"], "rows": rows})
    pol = [("khong_beam_mac_dinh_K2", "Không phát beam mặc định"), ("gan_nhat_K2", "Về robot gần nhất"), ("xa_nhat_K2", "Về robot xa nhất"), ("huong_nhieu_robot_nhat_K2", "Về hướng nhiều robot nhất"), ("theo_vung_hay_mat_song_K2", "Về vùng hay mất sóng")]
    t.append({"title": "Chính sách beam mặc định (khi chưa ai mất sóng)", "note": "Không phát beam mặc định cho kết quả tốt nhất và không phải đổi SP8T.", "head": ["Chính sách", "Mất sóng trong dãy", "Nhiễu ngoài vùng", "Đổi SP8T mỗi giờ"],
              "rows": [[n, pct(nk[k]["trong_day_mat_song_pct"]), pct(nk[k]["ngoai_vung_mat_song_pct"]), f"{nk[k]['doi_beam_mac_dinh_moi_gio']:.0f}"] for k, n in pol]})
    out["tables"] = t
    out["su_kien"] = {"n": ev["n"], "beamed_pct": ev["beamed_pct"], "rec_pct": ev["rec_pct"], "phuc_hoi_s": ev["phuc_hoi_s"], "thong_luong_mbps": ev["thong_luong_mbps"], "sinr_truoc": ev["sinr_truoc"], "sinr_sau": ev["sinr_sau"]}
    if events_path:
        evs = json.load(open(events_path, encoding="utf-8")); out["events"] = []
        for e in evs:
            t0 = e["t_bat_dau_s"]
            out["events"].append({"loai": e["loai"].replace("tot","tốt").replace("trung binh","trung bình").replace("kem","kém").replace("phan vi","phân vị"), "robot": e["robot"], "dt": e["dt_s"], "t_mat_song": round(e["t_mat_song_s"] - t0, 2), "t_canh_bao": round(e["t_canh_bao_s"] - t0, 2),
                                  "t_beam": round(e["t_beam_s"] - t0, 2), "t_het": round(e["t_het_mat_song_s"] - t0, 2), "node": int(e["nut"][1:]) - 1, "beam": e["beam_idx"],
                                  "x": e["x"], "y": e["y"], "sinr_cuu": e["sinr_co_cuu"], "sinr_khong": e["sinr_khong_cuu"]})
    return out

def from_summary_v9g07(s, prev, pre=None):
    """Định dạng rescue_summary_v9g07.json (anten chốt 23/12, chính sách MCU chọn lọc, xuyên kệ 12 dB).
    Vùng mất sóng (zones) không có trong file này nên lấy lại từ bản rescue.json trước đó."""
    f = s["fleet_30AGV_12seed"]["xuyen_ke_12dB"]; st = s["tang_dB_tai_o_mat_song_tinh"]["xuyen_ke_12dB"]
    nen, fin = f["nen"], f["final"]
    lead = None
    if pre:   # chính sách bật trước 4 s, chọn lọc (lợi ròng), chỉ khi dự đoán ở trong vùng ≥ 10 s (rescue_summary_preempt.json, khoá pn_L4_dw10)
        p = pre["xuyen_ke_12dB/pn_L4_dw10"]; pn = pre["xuyen_ke_12dB/nen"]
        fin = {"mat_song_trong_day_pct": p["mat_song_trong_day_pct"], "tp_p5_mbps": p["tp_p5"]}
        nen = {"mat_song_trong_day_pct": pn["mat_song_trong_day_pct"], "tp_p5_mbps": pn["tp_p5"]}
        lead = 4.0
    out = {}
    out["assumptions"] = {"v_agv_mps": 1.5, "tre_tong_s": 1.0, "xuyen_ke_db": 12, "hao_ngoai_butler_db": 2.7,
                          "mang_nen": "3 cell trần omni, tái dùng tần số 1, đủ tải (giả định, nhóm chốt giữ)",
                          "nguong": {"mat_song_db": 3.0, "cuu_duoc_db": 6.0},
                          "note": "Kết quả là mô phỏng ray tracing với anten đã chốt (Butler vòng 8 + mảng g2), mạng nền 3 cell trần và xuyên kệ 12 dB; hao ngoài Butler 2,7 dB và việc tracker báo vị trí liên tục là giả định, chưa đo."}
    if lead:
        out["timing"] = {"lead_s": lead, "delay_s": 1.0, "chi_tiet": {"vi_tri_cu_s": 0.5, "tre_bat_beam_s": 0.5, "bat_truoc_s": lead, "chi_bat_khi_o_trong_vung_s": 10}}
    else:
        out["timing"] = {"detect_s": 0.8, "mcu_s": 0.151, "reattach_s": 0, "chi_tiet": {"phat_hien_mat_ket_noi": 0.5, "tracker_dinh_vi_va_bao": 0.3, "MCU_tra_bang_va_lap_lich": 0.15, "SP8T_chuyen_cong": 0.001, "tong_dung_trong_mo_phong": 1.0}}
    if prev.get("zones"): out["zones"] = prev["zones"]
    out["kpis"] = [
        {"v": pct(st["o_mat_song_pct"]), "l": "ô trong dãy kệ mất sóng (SINR < 3 dB), gom thành 2 dải giữa các cell"},
        {"v": pct(st["cuu_ge3_pct"], 0), "l": f"ô mất sóng lên ≥ 3 dB sau khi beam (≥ 6 dB: {pct(st['cuu_ge6_pct'], 0)}; SINR tăng trung vị {num(st['tang_sinr_db']['median'])} dB)"},
        {"v": f"{pct(nen['mat_song_trong_day_pct'])} → {pct(fin['mat_song_trong_day_pct'])}", "l": "thời gian SINR < 3 dB trong dãy kệ (30 AGV), không có AisleBeam → bật trước, chọn lọc"},
        {"v": f"{num(fin['tp_p5_mbps'], 2)} Mbps", "l": f"thông lượng của 5% xấu nhất cả đội 30 AGV (mục tiêu 4 Mbps; không có AisleBeam: {num(nen['tp_p5_mbps'], 2)})"},
    ]
    out["chinh_sach"] = {"bat_truoc_s": lead, "chi_bat_khi": "lợi ròng dương và dự đoán ở trong vùng ≥ 10 s"} if lead else {"cho_s": 5.0, "chi_bat_khi": "lợi ròng dương", "cho_tb_s": fin["cho_tb_s"], "su_kien_duoc_beam": fin["su_kien_duoc_beam"]}
    return out

def mk_beam(b):
    if "dinh_thuc_deg" in b:   # định dạng 18/12 (AF + taper B lý tưởng)
        return {"idx": b["beam_idx"], "angle_deg": b["dinh_thuc_deg"], "geom_deg": b["huong_hinh_hoc_deg"], "hpbw_deg": b["hpbw_deg"], "gain_dbi": b.get("gain_ngang_dbi_xap_xi"),
                "label_deg": NOMINAL[b["beam_idx"]], "butler": BUTLER_PORT[b["beam_idx"]]}
    # định dạng 23/12 (pattern sau Butler vòng 8 + SMA): file nguồn không có HPBW nên bỏ trống
    return {"idx": b["beam_idx"], "angle_deg": b["dinh_deg"], "geom_deg": None, "hpbw_deg": None, "gain_dbi": b.get("gain_dbi_sau_butler"),
            "label_deg": NOMINAL[b["beam_idx"]], "butler": b.get("cong_butler", BUTLER_PORT[b["beam_idx"]])}

def monopole_note(m):
    """Một câu dưới các ô KPI: cùng cấu hình thuyết minh (12 dB, pn_L4_dw10) nhưng robot dùng monopole đỉnh 2 dBi (rescue_summary_monopole.json)."""
    n, p = m["xuyen_ke_12dB/nen|m2"], m["xuyen_ke_12dB/pn_L4_dw10|m2"]
    f = lambda x, d: f"{x:.{d}f}".replace(".", ",")
    return (f"Các số trên tính với anten robot đẳng hướng 0 dBi. Nếu robot dùng anten monopole (giả định gain đỉnh 2 dBi): "
            f"mất sóng trong dãy {f(n['mat_song_trong_day_pct'], 1)}% → {f(p['mat_song_trong_day_pct'], 1)}%, thông lượng 5% xấu nhất {f(p['tp_p5'], 2)} Mbps (không có AisleBeam: {f(n['tp_p5'], 2)}).")


def apply_handover(out, h):
    """Số hiện hành (Ben duyệt 25/12): mô phỏng có handover (dyn_handover.json), thay hai ô KPI đội xe và câu ghi chú. Mô hình cũ giữ robot ở cell trần cũ khi có beam nên thấp hơn thực tế."""
    n, p, mn, mp, cn, cp = (h["12/" + k] for k in ("nen", "ab", "nen_m2", "ab_m2", "nen_ch", "ab_ch"))
    s = lambda x: f"{x['z3_moi_xe_gio']:.0f}"
    cut = lambda a, b: f"{100 * (1 - b['z3_moi_xe_gio'] / a['z3_moi_xe_gio']):.0f}%"
    out["kpis"][2:4] = [
        {"v": f"{s(n)} → {s(p)} s", "l": f"thời gian mất sóng (SINR < 3 dB) của mỗi robot mỗi giờ trong hai vùng yếu, 30 AGV: không có → có AisleBeam (giảm {cut(n, p)})"},
        {"v": f"{num(p['p5'], 2)} Mbps", "l": f"thông lượng của 5% thấp nhất cả đội (mục tiêu 4 Mbps; không có AisleBeam: {num(n['p5'], 2)}). Đổi lại, trung bình giảm {num(n['mean'])} → {num(p['mean'])} Mbps"},
    ]
    out["kpi_note"] = (f"Mô phỏng giả định robot chuyển sang cell mạnh hơn (handover) trong 0,5 s và chưa tính gián đoạn lúc chuyển; nếu chậm thêm 0,5 s thì mất sóng giảm {cut(cn, cp)}. "
                       f"Anten robot là đẳng hướng 0 dBi; với monopole (giả định gain đỉnh 2 dBi): mất sóng {s(mn)} → {s(mp)} s, thông lượng 5% thấp nhất {num(mn['p5'], 2)} → {num(mp['p5'], 2)} Mbps.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grid"); ap.add_argument("--handover", help="dyn_handover.json; dùng một mình để chỉ cập nhật KPI của file --out"); ap.add_argument("--summary"); ap.add_argument("--events"); ap.add_argument("--preempt"); ap.add_argument("--monopole")
    ap.add_argument("--out", default="data/rescue/rescue.json")
    a = ap.parse_args()
    if not a.grid:
        if not a.handover: ap.error("cần --grid hoặc --handover")
        out = json.load(open(a.out, encoding="utf-8")); apply_handover(out, json.load(open(a.handover, encoding="utf-8")))
        json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); print("cập nhật KPI ->", a.out); return
    g = json.load(open(a.grid, encoding="utf-8"))
    gi = g["grid"]; th = g["thresholds"]
    before = flat(g["sinr_truoc"]); after = flat(g["sinr_sau"])
    node = [(-1 if b is None else n) for row_b, row_n in zip(g["sinr_truoc"], g["best_node"]) for b, n in zip(row_b, row_n)]
    beam = [(-1 if b is None else n) for row_b, row_n in zip(g["sinr_truoc"], g["best_beam"]) for b, n in zip(row_b, row_n)]
    beams = [mk_beam(b) for b in g["beams"]]
    prev = json.load(open(a.out, encoding="utf-8")) if Path(a.out).exists() else {}
    if "racks" in g:
        geometry = {"W": gi["W"], "D": gi["D"], "racks": [[r["x0"], r["y0"], r["x1"], r["y1"]] for r in g["racks"]],
                    "racks_y": [min(r["y0"] for r in g["racks"]), max(r["y1"] for r in g["racks"])],
                    "nodes": [{"id": n["id"], "name": n["id"], "x": n["x"], "y": n["y"], "z": n["z"]} for n in g["nodes"]],
                    "cells": [{"id": c["id"], "x": c["x"], "y": c["y"]} for c in g["cells_nen"]], "beams": beams}
    else:   # grid v9g07 không kèm hình học kho: giữ kệ, nút, cell từ bản trước, chỉ thay 7 beam
        geometry = dict(prev["geometry"]); geometry["beams"] = beams
    out = {
        "status": g.get("status", ""), "source": "rev-wic/sim/rescue (" + Path(a.grid).name + ")",
        "note": g.get("note", ""), "threshold_db": th["mat_song_db"], "thresholds": th,
        "geometry": geometry,
        "grid": {"nx": gi["nx"], "ny": gi["ny"], "step": gi["dx"], "x0": 0.0, "y0": 0.0, "before": before, "after": after, "node": node, "beam": beam},
        "sensitivity": {k: {"before": flat(v["sinr_truoc"]), "after": flat(v["sinr_sau"])} for k, v in g.get("sensitivity", {}).items()},
    }
    if a.summary:
        sm = json.load(open(a.summary, encoding="utf-8"))
        out.update(from_summary_v9g07(sm, prev, json.load(open(a.preempt, encoding="utf-8")) if a.preempt else None) if "fleet_30AGV_12seed" in sm else from_summary(sm, a.events))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    if a.monopole: out["kpi_note"] = monopole_note(json.load(open(a.monopole, encoding="utf-8")))
    elif prev.get("kpi_note"): out["kpi_note"] = prev["kpi_note"]
    if a.handover: apply_handover(out, json.load(open(a.handover, encoding="utf-8")))
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    n_lost = sum(1 for b in before if b is not None and b < th["mat_song_db"]); n_all = sum(1 for b in before if b is not None)
    print(f"ô lối đi {n_all}, ô mất sóng (<{th['mat_song_db']} dB) {n_lost} ({100*n_lost/n_all:.1f}%) -> {a.out}")

if __name__ == "__main__":
    main()
