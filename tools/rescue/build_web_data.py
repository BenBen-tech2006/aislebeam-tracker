#!/usr/bin/env python3
"""Đổi đầu ra mô phỏng cứu sóng (rev-wic/sim/rescue/) sang data/rescue/rescue.json cho web (assets/rescue.js).
Chạy:  python tools/rescue/build_web_data.py --grid rescue_grid.json [--summary rescue_summary.json] [--out data/rescue/rescue.json]
Không tự bịa số: thứ gì không có trong file nguồn thì bỏ trống và web hiện "chờ số liệu"."""
import argparse, json, math
from pathlib import Path

# Nhãn góc danh định của 7 beam phương án B (Ben chốt 17/12): 0, ±15, ±30, ±49° tại 3,8 GHz; góc vẽ dùng đỉnh thực trên pattern
NOMINAL = [-49, -30, -15, 0, 15, 30, 49]
# Cổng Butler v4e theo thứ tự góc tăng (B7 nối tải 50 Ω)
BUTLER_PORT = ["B6", "B2", "B4", "B8", "B1", "B5", "B3"]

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

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grid", required=True); ap.add_argument("--summary"); ap.add_argument("--events")
    ap.add_argument("--out", default="data/rescue/rescue.json")
    a = ap.parse_args()
    g = json.load(open(a.grid, encoding="utf-8"))
    gi = g["grid"]; th = g["thresholds"]
    before = flat(g["sinr_truoc"]); after = flat(g["sinr_sau"])
    node = [(-1 if b is None else n) for row_b, row_n in zip(g["sinr_truoc"], g["best_node"]) for b, n in zip(row_b, row_n)]
    beam = [(-1 if b is None else n) for row_b, row_n in zip(g["sinr_truoc"], g["best_beam"]) for b, n in zip(row_b, row_n)]
    beams = [{"idx": b["beam_idx"], "angle_deg": b["dinh_thuc_deg"], "geom_deg": b["huong_hinh_hoc_deg"], "hpbw_deg": b["hpbw_deg"], "gain_dbi": b.get("gain_ngang_dbi_xap_xi"),
              "label_deg": NOMINAL[b["beam_idx"]], "butler": BUTLER_PORT[b["beam_idx"]]} for b in g["beams"]]
    out = {
        "status": g.get("status", ""), "source": "rev-wic/sim/rescue (" + Path(a.grid).name + ")",
        "note": g.get("note", ""), "threshold_db": th["mat_song_db"], "thresholds": th,
        "geometry": {"W": gi["W"], "D": gi["D"], "racks": [[r["x0"], r["y0"], r["x1"], r["y1"]] for r in g["racks"]],
                     "racks_y": [min(r["y0"] for r in g["racks"]), max(r["y1"] for r in g["racks"])],
                     "nodes": [{"id": n["id"], "name": n["id"], "x": n["x"], "y": n["y"], "z": n["z"]} for n in g["nodes"]],
                     "cells": [{"id": c["id"], "x": c["x"], "y": c["y"]} for c in g["cells_nen"]], "beams": beams},
        "grid": {"nx": gi["nx"], "ny": gi["ny"], "step": gi["dx"], "x0": 0.0, "y0": 0.0, "before": before, "after": after, "node": node, "beam": beam},
        "sensitivity": {k: {"before": flat(v["sinr_truoc"]), "after": flat(v["sinr_sau"])} for k, v in g.get("sensitivity", {}).items()},
    }
    if a.summary:
        out.update(from_summary(json.load(open(a.summary, encoding="utf-8")), a.events))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    n_lost = sum(1 for b in before if b is not None and b < th["mat_song_db"]); n_all = sum(1 for b in before if b is not None)
    print(f"ô lối đi {n_all}, ô mất sóng (<{th['mat_song_db']} dB) {n_lost} ({100*n_lost/n_all:.1f}%) -> {a.out}")

if __name__ == "__main__":
    main()
