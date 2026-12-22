#!/usr/bin/env python3
"""Bổ sung cho kết quả "mảng + mạch cổng phần tử": S11/XPD từng beam có và không có mạch, kích thước mạch, layout và số sau IL Butler.

Chạy sau cascade_feed.py và import_dualpol_array.py:
    python tools/hfss/add_feed_circuit.py --dir data/antenna/real/<id> --array <thư mục A9 gốc> --eff <thư mục cascade_feed> \\
        --mod <thư mục geom_cpl_<tag>v*.json> --tag <tag> --il <thư mục có a9_v4e_beams.csv + env58.json>
Mọi số tính từ file HFSS (ghép S-parameter); không nhập tay. Cần numpy, matplotlib.
"""
import argparse
import csv
import json
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import ab_antenna as ab  # noqa: E402
import add_butler_il as il  # noqa: E402
import import_dualpol_array as imp  # noqa: E402

REAL = os.path.join(ROOT, "data", "antenna", "real")
BETAS = (0, 45, 90, 135)
ANGLES = (0, 7.5, 15, 22.5, 30, 37.5, 45, 50, 54, 58)
DX = 37.5


def fields(d, tag):
    """Far field nhúng [pol, phần tử, θ, (Eθ, Eφ)] và dấu co-pol ±45° của từng pol."""
    q = [[imp.read_ff(os.path.join(d, "ff_%s_Port%d_1.csv" % (tag, 2 * k + p + 1))) for k in range(16)] for p in (0, 1)]
    th = q[0][0][0]
    e = np.array([[x for _, x in row] for row in q])
    i0 = int(np.argmin(abs(th)))
    sg = [1 if abs(e[p, :, i0, 0] + e[p, :, i0, 1]).sum() >= abs(e[p, :, i0, 0] - e[p, :, i0, 1]).sum() else -1 for p in (0, 1)]
    return th, e, sg


def metrics_of(d):
    S = {t: imp.read_snp(os.path.join(d, "S_%s.s32p" % t), 32) for t, _ in imp.FREQS}
    F = {t: fields(d, t) for t, _ in imp.FREQS}
    rows = []
    for b in BETAS:
        for sb in sorted({b, -b}):
            a = 0.25 * np.exp(-1j * np.deg2rad(sb) * imp.COL)
            for t, f in imp.FREQS:
                _, e, sg = F[t]
                xpd = []
                for p in (0, 1):
                    v = np.einsum("k,ktc->tc", a, e[p])
                    co, cx = abs(v[:, 0] + sg[p] * v[:, 1]), abs(v[:, 0] - sg[p] * v[:, 1])
                    j = int(np.argmax(co))
                    xpd.append(float(20 * np.log10(co[j] / cx[j])))
                rows.append({"beta": sb, "f": f, "s11": imp.active_s11(S[t], sb, 1), "xpd": min(xpd)})
    ang = [[a, f, max(imp.active_s11(S[t], imp.beta_of_angle(a, DX, f), s) for s in (1, -1))] for a in ANGLES for t, f in imp.FREQS]
    return rows, ang


def layout(path, geoms):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    name = {"P1": "Butler pol0", "P2": "anten pol0", "P3": "anten pol1", "P4": "Butler pol1"}
    fig, axs = plt.subplots(4, 1, figsize=(10, 9), dpi=100)
    for i, (g, ax) in enumerate(zip(geoms, axs)):
        for s in g["shells"]:
            ax.fill([q[0] for q in s["pts"]], [q[1] for q in s["pts"]], color="#c87f2f")
        for q in g["ports"]:
            ax.text(q["x"], q["y"] + 2.3, name[q["name"]], ha="center", fontsize=8)
        ax.set_title("Biến thể v%d: cột %d và %d" % (i, i + 1, 8 - i), fontsize=10)
        ax.set_aspect("equal")
        ax.set_xlim(-42, 42)
        ax.set_ylim(-9, 11)
    axs[-1].set_xlabel("mm")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("dir", "array", "eff", "mod", "tag", "il"):
        ap.add_argument("--" + k, required=True)
    args = ap.parse_args()
    d = os.path.abspath(args.dir)
    rid = os.path.basename(d)
    rel = "data/antenna/real/%s/" % rid
    keep = json.load(open(os.path.join(d, "result.json"), encoding="utf-8"))

    # --- số sau IL Butler v4e (cùng quy trình với bộ A9 gốc)
    shutil.copy(os.path.join(args.il, "a9_v4e_beams.csv"), os.path.join(d, "a9_v4e_beams.csv"))
    il.ENV_58 = json.load(open(os.path.join(args.il, "env58.json"), encoding="utf-8"))
    keep_files = [f for f in keep["files"] if os.path.basename(f["path"]).startswith("01-")]  # hình do import_dualpol_array.py sinh
    rp, res = il.build(d)

    with_c, ang_c = metrics_of(args.eff)
    no_c, ang_n = metrics_of(args.array)
    with open(os.path.join(d, "c1_beams.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["case", "kind", "beta_or_angle_deg", "f_ghz", "active_s11_db", "xpd_db"])
        for case, rows, ang in (("A9", no_c, ang_n), ("A9+C1", with_c, ang_c)):
            w.writerows([[case, "beam", r["beta"], r["f"], "%.2f" % r["s11"], "%.2f" % r["xpd"]] for r in rows])
            w.writerows([[case, "angle", a, f, "%.2f" % s, ""] for a, f, s in ang])
    geoms = [json.load(open(os.path.join(args.mod, "geom_cpl_%sv%d.json" % (args.tag, i)), encoding="utf-8")) for i in range(4)]
    layout(os.path.join(d, "03-mach-C1-layout.png"), geoms)

    def s11(rows, b):
        return max(r["s11"] for r in rows if abs(r["beta"]) == b)

    def xpd(rows, b):
        return min(r["xpd"] for r in rows if abs(r["beta"]) == b)

    f1 = lambda v: ("%.1f" % v).replace(".", ",").replace("-", "−")
    f2 = lambda v: ("%.2f" % v).replace(".", ",")
    s_all, x_all = max(r["s11"] for r in with_c), min(r["xpd"] for r in with_c)
    a_all = max(s for _, _, s in ang_c)
    worst = [(a, max(v for q, _, v in ang_c if q == a)) for a in ANGLES]
    bad = ", ".join("%s° (%s dB)" % (("%g" % a).replace(".", ","), f1(v)) for a, v in worst if v > -10)
    angle_note = ("Ngoài 7 beam: nếu quét góc bất kỳ, active S11 vượt −10 dB ở " + bad + ".") if bad else "Góc quét cố định bất kỳ trong 0–58° cũng giữ active S11 ≤ −10 dB."
    m = res["metrics"]
    res["metrics"]["xpd_min_db"] = round(x_all, 2)
    import cascade_feed as cf
    tl = []
    for i in range(4):
        fq, S4 = cf.read_snp(os.path.join(args.mod, "C_%sv%d.s4p" % (args.tag, i)), 4)
        mk = (fq >= 3.6 - 1e-6) & (fq <= 4.0 + 1e-6); tl.append(-20 * np.log10(np.abs(S4[mk][:, 1, 0])))   # hao 1 -> 2 (Butler pol0 -> anten pol0)
    tl = np.array(tl).mean(1); LOSSTXT = "%s–%s dB ở biến thể v0–v2 và %s dB ở v3 (cột 4, 5, một phần công suất được ghép sang pol kia để khử XPD)" % (f1(tl[:3].min()), f1(tl[:3].max()), f1(tl[3]))
    g0 = geoms[0]; SUBTXT = "%s dày %s mm, εr %s, tanδ %s, đồng 35 µm" % ("FR4" if g0.get("er", 4.4) >= 4 else "RO4350B", ("%g" % g0["h"]).replace(".", ","), ("%g" % g0["er"]).replace(".", ","), ("%g" % g0["tand"]).replace(".", ","))
    res["feed"] = {
        "title": "Mạch C1 ở cổng phần tử (sim)",
        "kpi": [
            {"v": f1(s_all), "u": "dB", "t": "active S11 xấu nhất ở 7 beam của Butler (ngưỡng −10)"},
            {"v": f1(a_all), "u": "dB", "t": "active S11 xấu nhất khi quét góc bất kỳ 0–58°"},
            {"v": f1(x_all), "u": "dB", "t": "XPD nhỏ nhất của 7 beam (cần > 10)"},
            {"v": f1(m["gain_min_58_dbi"]), "u": "dBi", "t": "đường bao nhỏ nhất ±58°, trước IL Butler"},
            {"v": f1(m["gain_min_58_il_dbi"]), "u": "dBi", "t": "đường bao nhỏ nhất ±58°, sau IL Butler v4e + SMA"},
        ],
        "tables": [
            {"title": "7 beam của Butler, xấu nhất trong 3,6–4,0 GHz", "head": ["", "β 0°", "±45°", "±90°", "±135°"],
             "rows": [["Active S11, A9 không mạch (dB)"] + [f1(s11(no_c, b)) for b in BETAS], ["Active S11, A9 + C1 (dB)"] + [f1(s11(with_c, b)) for b in BETAS],
                      ["XPD, A9 không mạch (dB)"] + [f1(xpd(no_c, b)) for b in BETAS], ["XPD, A9 + C1 (dB)"] + [f1(xpd(with_c, b)) for b in BETAS]],
             "hint": "XPD lấy tại đỉnh búp co-pol ±45°, lấy giá trị xấu hơn trong hai phân cực."},
            {"title": "Active S11 theo góc quét cố định (β đổi theo tần số)", "head": [""] + ["%s°" % ("%g" % a).replace(".", ",") for a in ANGLES],
             "rows": [["A9 không mạch"] + [f1(max(s for q, _, s in ang_n if q == a)) for a in ANGLES], ["A9 + C1"] + [f1(max(s for q, _, s in ang_c if q == a)) for a in ANGLES]],
             "hint": "Xấu nhất trên 5 tần số, hai chiều quét, hai phân cực (dB)."},
            {"title": "Active S11 của A9 + mạch theo góc quét và tần số (dB)", "head": ["Góc"] + ["%s GHz" % f1(f) for _, f in imp.FREQS],
             "rows": [["%s°" % ("%g" % a).replace(".", ",")] + [f1(next(v for q, g, v in ang_c if q == a and g == f)) for _, f in imp.FREQS] for a in ANGLES],
             "hint": "Hai chiều quét, hai phân cực, lấy giá trị xấu nhất."},
            {"title": "Kích thước mạch, rộng × dài (mm)", "head": ["Biến thể", "B1", "B2", "A1", "A2", "đoạn ghép (dài)"],
             "rows": [["v%d (cột %d, %d)" % (i, i + 1, 8 - i)] + ["%s × %s" % (f2(g["widths"][k]), f2(g["lengths"][k])) for k in range(4)] + [f2(g["lengths"][4])] for i, g in enumerate(geoms)],
             "hint": "%s. Thứ tự từ đầu Butler sang đầu anten: B1, B2, rẽ 45°, đoạn ghép (rộng %s, khe v0–v3: %s), rẽ 45° (rộng %s, hình chiếu 4,6), A1, A2. Kênh pol0 và pol1 đối xứng quay 180°." % (SUBTXT, f2(geoms[0]["widths"][4]), " / ".join(f2(g["widths"][5]) for g in geoms), f2(geoms[0]["widths"][4]))},
        ],
        "conditions": [
            "Đầu A2 của mạch nối THẲNG vào cổng anten. Thêm đoạn đường, via hay connector ở giữa thì phải tối ưu lại mạch.",
            "Mạch và mảng được mô phỏng HFSS riêng rồi ghép S-parameter; chưa có mô hình chung, chưa chạy dung sai.",
            ("Ở 7 beam, biên so với ngưỡng nhỏ (S11 %s dB, XPD %s dB), nên sai số chế tạo có thể làm mất." % (f1(-10 - s_all), f1(x_all - 10))) if s_all <= -10 else ("Ở 7 beam, active S11 xấu nhất %s dB, CHƯA ĐẠT −10 dB (hụt %s dB); XPD đạt %s dB, biên rất nhỏ." % (f1(s_all), f1(s_all + 10), f1(x_all))),
            angle_note,
        ],
    }
    il_loss = res["il"]["mean_loss_range_db"]
    res["il"]["base_label"] = "bộ A9 + C1"
    res["il"]["env_hint"] = "Đỏ là dưới 10 dBi. Số đã gồm tổn hao mạch C1, Butler v4e và SMA."
    res["il"]["note"] = "Butler v4e (full-wave, 16 SMA) ghép với mảng A9 + mạch C1; cáp TTD cột n dài thêm n·3,405 mm (vf 0,69), chia 1→2 lý tưởng, B7 tải 50 Ω. Gain tính cho 1 W vào cổng beam; chưa gồm suy hao cáp/chia/đầu nối ngoài Butler. FR4 tanδ 0,02: IL chủ yếu là tổn hao điện môi."
    res["caveats"] = [
        "Số liệu là MÔ PHỎNG HFSS 2018.2: mảng 2×8 giải 32 cổng, 4 biến thể mạch C1 giải full-wave riêng, rồi ghép S-parameter. Chưa đo, chưa có mô hình HFSS chung mạch + mảng.",
        res["feed"]["conditions"][0],
        res["feed"]["conditions"][2],
        res["feed"]["conditions"][3],
        "M2, M3, M11 là số TRƯỚC IL Butler/SMA (đã gồm tổn hao mạch C1). SAU IL Butler v4e + SMA, đường bao nhỏ nhất ±58° còn %s dBi, CHƯA ĐẠT 10 dBi (mất %s–%s dB ở 3,8 GHz)." % (f1(m["gain_min_58_il_dbi"]), f1(il_loss[0]), f1(il_loss[1])),
        "Tổn hao trung bình một mạch C1 (cổng Butler → cổng anten) trong 3,6–4,0 GHz: %s. Đã tính vào gain." % LOSSTXT,
        "Cách ly 2 phân cực (M12) và sidelobe (M6) vẫn chưa đạt; ghép cổng (M10) là %s dB, cao hơn bộ A9 gốc." % f1(m["coupling_max_db"]),
    ]
    res["files"] = keep_files + [
        {"path": rel + "03-mach-C1-layout.png", "kind": "image", "caption": "Layout 4 biến thể mạch C1 (%s)." % SUBTXT},
        {"path": rel + "c1_beams.csv", "kind": "data", "caption": "c1_beams.csv: active S11 và XPD theo beam / góc quét × tần số, có và không có mạch C1 (sim)"},
        {"path": rel + "a9_v4e_beams.csv", "kind": "data", "caption": "a9_v4e_beams.csv: ghép Butler v4e, từng beam × tần số × pol (không IL / Butler trần / có SMA)"},
    ]
    for i in range(4):
        shutil.copy(os.path.join(args.mod, "geom_cpl_%sv%d.json" % (args.tag, i)), os.path.join(d, "mach_C1_v%d.json" % i))
        res["files"].append({"path": rel + "mach_C1_v%d.json" % i, "kind": "data", "caption": "Hình học mạch C1 biến thể v%d (đa giác đồng, mm)" % i})
    res["notes"] = keep["notes"]
    res["member"] = keep["member"]
    res["source"] = {"tool": "HFSS 2018.2.0", "aedt": "array_1x8_a9_2x8.aedt + C_%sv0..3.aedt" % args.tag, "design": "array_1x8_a9_2x8 + mạch C1", "solution": "mảng 32 cổng 3,6–4,0 GHz ghép S-param với 4 mạch 4 cổng", "script": "cascade_feed.py + import_dualpol_array.py + add_feed_circuit.py"}

    spec = json.load(open(os.path.join(REAL, res["spec"]), encoding="utf-8"))
    sc = ab.score(res, spec)
    res["score"] = {k: v for k, v in sc.items() if k != "rows"}
    with open(rp, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    ip = os.path.join(REAL, "index.json")
    idx = json.load(open(ip, encoding="utf-8"))
    for e in idx["results"]:
        if e["id"] == res["id"]:
            e["total_pct"], e["verdict"] = sc["total_pct"], sc["verdict"]
    with open(ip, "w", encoding="utf-8") as fh:
        json.dump(idx, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("score:", sc["total_pct"], sc["verdict"], "| cover", sc["coverage_pct"], "| S11", round(max(s_all, a_all), 2), "XPD", round(x_all, 2))
    for t in res["feed"]["tables"][:2]:
        for r in t["rows"]:
            print(" ".join(r).replace("−", "-").encode("ascii", "ignore").decode())


if __name__ == "__main__":
    main()
